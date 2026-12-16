```python
from textutils import tokenize, word_freq, slugify, Summarizer

tokenize("Hello World")            # tokens, lower-cased by default
word_freq("a b a", top=5)          # most frequent words
slugify("My First Post", sep="-")  # URL-friendly slug
Summarizer(ratio=0.2).summarize(text)
```
