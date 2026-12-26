# Test books

| File | Contents |
|---|---|
| `timing-auto.epub` | 400 chapters and 800 placeholder images. The first two chapters hold real text |
| `timing-small.epub` | 40 chapters and 60 placeholder images |
| `timing-text.epub` | Three chapters for layout and drawing: no bold or italic, constantly mixed, and ordinary text with a few italic words |
| `timing-size.epub` | 30 chapters of ordinary text, all of it styled as small. It is for changes that look at a book's own text size |

Keep the names: the test looks for them. Use these files rather than making your own, so that results stay comparable.

`text.txt` is taken from CrossInk's documentation, which is under the MIT License. `make_books.py` builds all four books from it, and can make books of other sizes.
