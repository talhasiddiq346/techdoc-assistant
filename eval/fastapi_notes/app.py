"""Task Tracker API."""
import os
from fastapi import FastAPI, HTTPException
from storage import TaskStore

app = FastAPI()
DB_PATH = os.getenv("TASKS_DB", "tasks.db")
store = TaskStore(DB_PATH)


@app.get("/tasks")
def list_tasks(status: str = "open", limit: int = 50):
    """Return tasks filtered by status."""
    return store.list(status, limit)


@app.post("/tasks")
async def create_task(title: str, priority: int = 1):
    """Create a new task."""
    return store.add(title, priority)


@app.delete("/tasks/{task_id}")
def delete_task(task_id: int):
    """Delete a task by id."""
    if not store.remove(task_id):
        raise HTTPException(404, "not found")
    return {"deleted": task_id}
