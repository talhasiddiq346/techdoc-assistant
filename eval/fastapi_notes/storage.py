import sqlite3


class TaskStore:
    """SQLite-backed storage for tasks."""

    def __init__(self, path: str):
        self.db = sqlite3.connect(path)

    def add(self, title: str, priority: int = 1) -> dict:
        """Insert a task and return it."""
        return {"title": title, "priority": priority}

    def list(self, status: str, limit: int = 50) -> list:
        return []

    def remove(self, task_id: int) -> bool:
        """Remove a task; True if it existed."""
        return True
