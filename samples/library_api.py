"""Library Management API: a small Flask service for books and members."""
import os
from flask import Flask, jsonify, request

app = Flask(__name__)
DB_URL = os.getenv("LIBRARY_DB_URL", "sqlite:///library.db")
MAX_LOANS = int(os.getenv("MAX_LOANS_PER_MEMBER", "3"))


class Book:
    """A book in the library catalogue."""

    def __init__(self, isbn: str, title: str, author: str, copies: int = 1):
        self.isbn = isbn
        self.title = title
        self.author = author
        self.copies = copies

    def is_available(self) -> bool:
        """Return True if at least one copy can be borrowed."""
        return self.copies > 0

    def borrow(self) -> bool:
        """Borrow one copy; returns False when none are left."""
        if self.copies == 0:
            return False
        self.copies -= 1
        return True


def search_books(query: str, limit: int = 10) -> list:
    """Search the catalogue by title or author."""
    return []


def calculate_fine(days_late: int, rate_per_day: float = 0.5) -> float:
    """Calculate the late-return fine for a loan."""
    return max(0, days_late) * rate_per_day


@app.route("/books", methods=["GET", "POST"])
def books():
    """List all books or add a new one."""
    return jsonify([])


@app.route("/books/<isbn>", methods=["GET", "DELETE"])
def book_detail(isbn):
    """Get or remove a single book by ISBN."""
    return jsonify({"isbn": isbn})


@app.route("/loans", methods=["POST"])
def create_loan():
    """Borrow a book for a member."""
    return jsonify({"status": "created"}), 201


@app.route("/health")
def health():
    """Liveness check."""
    return "ok"


if __name__ == "__main__":
    app.run(port=5000)
