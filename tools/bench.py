#!/usr/bin/env python3
"""Add the timing test to a CrossInk or CrossPoint checkout, or take it out again.

  bench.py check CHECKOUT [--experiment FOLDER]     only say whether it fits
  bench.py install CHECKOUT [--experiment FOLDER]
  bench.py remove CHECKOUT [--experiment FOLDER]

An experiment folder may hold change.patch and BenchVariants.h.
Nothing is written unless every step can be done.
"""
import argparse
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
READER = "src/activities/reader/"

# Each edit: file, text that occurs exactly once, and what to put in its place.
SECTION = (
    "lib/Epub/Epub/Section.h",
    "  bool clearCache() const;\n",
    "  bool clearCache() const;\n  const std::string& benchPath() const { return filePath; }\n",
)
AWAKE = (
    READER + "EpubReaderActivity.h",
    "return automaticPageTurnActive; }",
    "return automaticPageTurnActive || bench::running; }",
)
INCLUDES = [
    (READER + "EpubReaderActivity.h", "#pragma once\n", '#pragma once\n#include "bench/BenchTest.h"\n'),
    (READER + "ReaderActivity.cpp", '#include "ReaderActivity.h"\n', '#include "ReaderActivity.h"\n\n#include "bench/BenchTest.h"\n'),
]
# Only CrossInk's start-up and built-in font loading are timed.
START_UP = [
    ("src/main.cpp", "#include <HalStorage.h>\n", '#include <HalStorage.h>\n#include "bench/BenchTest.h"\n'),
    (
        "src/main.cpp",
        "  if (!cablePreparation && !Storage.begin()) {\n",
        "  bench::cardStartUs = bench::now();\n  if (!cablePreparation && !Storage.begin()) {\n",
    ),
    (
        "src/main.cpp",
        '  if (!Storage.ensureDirectoryExists("/.crosspoint")) {\n',
        '  bench::cardReadyUs = bench::now();\n  if (!Storage.ensureDirectoryExists("/.crosspoint")) {\n',
    ),
    (
        "lib/ScalableFont/ScalableBuiltins.cpp",
        "#include <optional>\n",
        "#include <chrono>\n#include <optional>\n",
    ),
    (
        "lib/ScalableFont/ScalableBuiltins.cpp",
        "void ensureScalableBuiltinFamily(GfxRenderer& renderer, unsigned family) {\n  ScalableFontAccess access;\n"
        "  if (family >= 2 || ready[family]) return;\n",
        "uint32_t benchFontLoadUs = 0;\n"
        "bool benchReloadFont(GfxRenderer& renderer, unsigned family) {\n"
        "  ScalableFontAccess access;\n"
        "  if (family >= 2 || !ready[family]) return false;\n"
        "  for (uint8_t points = ScalableContentMinPointSize; points <= ScalableContentMaxPointSize; ++points)\n"
        "    renderer.removeFont(scalableBuiltinReaderFontId(family, points));\n"
        "  for (const int id : ids[family]) renderer.removeFont(id);\n"
        "  for (unsigned style = 0; style < 4; ++style) faces[family * 4 + style].reset();\n"
        "  ready[family] = false;\n"
        "  ensureScalableBuiltinFamily(renderer, family);\n"
        "  return ready[family];\n"
        "}\n"
        "void ensureScalableBuiltinFamily(GfxRenderer& renderer, unsigned family) {\n  ScalableFontAccess access;\n"
        "  if (family >= 2 || ready[family]) return;\n"
        "  struct FontTimer {\n"
        "    std::chrono::steady_clock::time_point begun = std::chrono::steady_clock::now();\n"
        "    ~FontTimer() {\n"
        "      benchFontLoadUs = static_cast<uint32_t>(std::chrono::duration_cast<std::chrono::microseconds>(\n"
        "                                                  std::chrono::steady_clock::now() - begun).count());\n"
        "    }\n"
        "  } fontTimer;\n",
    ),
]
EDITS = {
    "crossink": [
        SECTION,
        *START_UP,
        AWAKE,
        *INCLUDES,
        (
            READER + "ReaderActivity.cpp",
            "    // Prefer one opening notice: Loading for slow cached work, Indexing for rebuilds.\n",
            "    if (bench::wanted(initialBookPath)) bench::runOpening(renderer, initialBookPath);\n"
            "    // Prefer one opening notice: Loading for slow cached work, Indexing for rebuilds.\n",
        ),
        (
            READER + "EpubReaderActivity.cpp",
            "    lastPresentedFittedSpacing = fittedSpacing;\n",
            "    lastPresentedFittedSpacing = fittedSpacing;\n"
            "    if (bench::pagesPending())\n"
            "      bench::runPages(renderer, epub,\n"
            "                      readerRenderSpecForProfile(\n"
            "                          renderFontId, buildViewportWidth, buildViewportHeight,\n"
            "                          buildProfileForRenderMode(normalizeRenderMode(SETTINGS.epubRenderMode))),\n"
            "                      layout.marginTop, layout.marginLeft);\n",
        ),
        (
            "lib/ScalableFont/HalScalableFont.cpp",
            "HalScalableFont::~HalScalableFont() {\n",
            "void benchClearFontCaches() {\n"
            "  ScalableFontAccess access;\n"
            "  runtime().clearCaches();\n"
            "}\n"
            "HalScalableFont::~HalScalableFont() {\n",
        ),
    ],
    "crosspoint": [
        SECTION,
        AWAKE,
        *INCLUDES,
        (
            READER + "ReaderActivity.cpp",
            "  applyInitialOrientation();\n\n  if (!loadBook()) {\n",
            "  applyInitialOrientation();\n"
            "  if (bench::wanted(bookPath)) bench::runOpening(renderer, bookPath);\n\n"
            "  if (!loadBook()) {\n",
        ),
        (
            READER + "EpubReaderActivity.cpp",
            "    lastRenderCompleteMs = millis();\n    markPageRendered();\n",
            "    lastRenderCompleteMs = millis();\n    markPageRendered();\n"
            "    if (bench::pagesPending())\n"
            "      bench::runPages(renderer, epub, renderSpec, orientedMarginTop, orientedMarginLeft);\n",
        ),
    ],
}
BUILD = {
    "crossink": {"X4 Pro": "x4-pro", "X3 or X4": "default", "Sticky": "sticky"},
    "crosspoint": {"X4 Pro": "x4pro", "X3 or X4": "default", "Sticky": "sticky"},
}


def fail(message):
    sys.exit(f"Nothing was changed: {message}")


def git(checkout, *args, **kwargs):
    return subprocess.run(["git", "-C", str(checkout), *args], capture_output=True, text=True, **kwargs)


def detect(checkout):
    ini = checkout / "platformio.ini"
    if not ini.is_file():
        fail(f"{checkout} is not a CrossInk or CrossPoint checkout")
    return "crossink" if "CROSSINK_" in ini.read_text(encoding="utf-8") else "crosspoint"


def new_files(checkout, project, experiment):
    """Where each added file goes, and its contents."""
    commit = git(checkout, "rev-parse", "--short=10", "HEAD").stdout.strip() or "unknown"
    variants = ROOT / "firmware/common/BenchVariants.h"
    if experiment and (experiment / "BenchVariants.h").is_file():
        variants = experiment / "BenchVariants.h"
    files = {
        "lib/Memory/BenchSwitch.h": ROOT / "firmware/common/BenchSwitch.h",
        "lib/Memory/BenchVariants.h": variants,
        "src/bench/BenchTest.h": ROOT / "firmware/common/BenchTest.h",
        "src/bench/BenchHardware.h": ROOT / "firmware/common/BenchHardware.h",
        "src/bench/BenchTest.cpp": ROOT / "firmware/common/BenchTest.cpp",
        "src/bench/BenchProject.h": ROOT / f"firmware/{project}/BenchProject.h",
    }
    result = {name: path.read_text(encoding="utf-8") for name, path in files.items()}
    result["src/bench/BenchBuild.h"] = (
        "#pragma once\n// Written by bench.py.\n"
        f'#define BENCH_PROJECT "{project}"\n#define BENCH_COMMIT "{commit}"\n'
    )
    return result


def edited(checkout, edits, undo):
    """Apply the edits in memory, so a failure leaves every file alone."""
    texts = {}
    for name, before, after in edits:
        path = checkout / name
        if name not in texts:
            if not path.is_file():
                fail(f"{name} is missing. This kit does not fit this version of the firmware")
            texts[name] = path.read_text(encoding="utf-8")
        old, new = (after, before) if undo else (before, after)
        found = texts[name].count(old)
        if found != 1:
            fail(f"{name} has {found} places that match, not 1:\n{old}")
        texts[name] = texts[name].replace(old, new)
    return texts


def patch(checkout, experiment, *options):
    if not experiment or not (experiment / "change.patch").is_file():
        return
    done = git(checkout, "apply", *options, str((experiment / "change.patch").resolve()))
    if done.returncode:
        fail(f"change.patch does not apply\n{done.stderr.strip()}")


def check(checkout, project, experiment):
    edited(checkout, EDITS[project], False)
    patch(checkout, experiment, "--check")
    print(f"The timing test fits this {project} checkout.")


def install(checkout, project, experiment):
    files = new_files(checkout, project, experiment)
    present = [name for name in files if (checkout / name).exists()]
    if present:
        fail(f"{present[0]} already exists. Run 'remove' first")
    edited(checkout, EDITS[project], False)
    patch(checkout, experiment, "--check")
    patch(checkout, experiment)
    try:
        texts = edited(checkout, EDITS[project], False)
    except SystemExit:
        patch(checkout, experiment, "-R")
        raise
    for name, text in texts.items():
        (checkout / name).write_text(text, encoding="utf-8")
    for name, text in files.items():
        (checkout / name).parent.mkdir(exist_ok=True)
        (checkout / name).write_text(text, encoding="utf-8")
    print(f"Added the timing test to this {project} checkout. Do not commit it.\n\nBuild it with one of:")
    for reader, env in BUILD[project].items():
        print(f"  pio run -e {env:<8}  # {reader}")


def remove(checkout, project, experiment):
    texts = edited(checkout, EDITS[project], True)
    files = new_files(checkout, project, experiment)
    for name, text in texts.items():
        (checkout / name).write_text(text, encoding="utf-8")
    done = None
    if experiment and (experiment / "change.patch").is_file():
        done = git(checkout, "apply", "-R", str((experiment / "change.patch").resolve()))
    kept = []
    for name, text in files.items():
        path = checkout / name
        if not path.exists():
            continue
        if name.endswith("BenchVariants.h") and path.read_text(encoding="utf-8") != text:
            kept.append(name)
            continue
        path.unlink()
    folder = checkout / "src/bench"
    if folder.is_dir() and not any(folder.iterdir()):
        folder.rmdir()
    print("Removed the timing test.")
    for name in kept:
        print(f"Kept {name}, because it was edited. Delete it yourself if you no longer need it.")
    if done and done.returncode:
        sys.exit(f"The experiment's change is still there, because it was edited:\n{done.stderr.strip()}")
    uses = git(checkout, "grep", "-l", "-E", "BenchSwitch|bench::on").stdout.split()
    if uses:
        print("These files still use bench::on: " + ", ".join(uses))


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=("check", "install", "remove"))
    parser.add_argument("checkout", type=pathlib.Path)
    parser.add_argument("--experiment", type=pathlib.Path)
    options = parser.parse_args()
    checkout = options.checkout.expanduser().resolve()
    if options.experiment and not options.experiment.is_dir():
        fail(f"{options.experiment} is not a folder")
    {"check": check, "install": install, "remove": remove}[options.action](checkout, detect(checkout), options.experiment)


if __name__ == "__main__":
    main()
