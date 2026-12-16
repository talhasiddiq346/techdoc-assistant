import os
from flask import Flask, jsonify, request

app = Flask(__name__)
SECRET = os.environ["TODO_SECRET"]


@app.route("/todos", methods=["GET", "POST"])
def todos():
    """List todos or create one."""
    return jsonify([])


@app.route("/todos/<int:todo_id>", methods=["PUT", "DELETE"])
def todo_item(todo_id):
    """Update or delete a todo."""
    return jsonify({"id": todo_id})


@app.route("/health")
def health():
    """Liveness probe."""
    return "ok"
