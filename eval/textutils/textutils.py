"""Small text helpers."""
import re
from collections import Counter


def tokenize(text: str, lower: bool = True) -> list[str]:
    """Split text into word tokens."""
    t = text.lower() if lower else text
    return re.findall(r"\w+", t)


def word_freq(text: str, top: int = 10) -> list[tuple[str, int]]:
    """Return the most frequent words."""
    return Counter(tokenize(text)).most_common(top)


def slugify(title: str, sep: str = "-") -> str:
    """Make a URL-friendly slug."""
    return sep.join(tokenize(title))


class Summarizer:
    """Naive extractive summarizer."""

    def __init__(self, ratio: float = 0.2):
        self.ratio = ratio

    def summarize(self, text: str) -> str:
        """Return the first sentences of the text."""
        s = text.split(". ")
        return ". ".join(s[: max(1, int(len(s) * self.ratio))])
