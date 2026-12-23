"""Everything that reads or changes the database. Each function takes an open connection, so check.py can
test it without Flask.

One rule for every query: values go in as ? placeholders, never pasted into the SQL text. Then a title such
as  Mum's card  is stored exactly as typed, and nothing typed into the form can change the SQL itself.
"""
from __future__ import annotations

import sqlite3
from pathlib import Path

SCHEMA = Path(__file__).with_name('schema.sql')


def connect(path: str) -> sqlite3.Connection:
    """Open the database file, making it if needed. Rows come back as sqlite3.Row, so row['title'] works.
    (Done for you.)"""
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(path)
    conn.row_factory = sqlite3.Row
    return conn


def create_tables(conn: sqlite3.Connection):
    """Make the tasks table from schema.sql if it is not there yet. (Done for you.)"""
    conn.executescript(SCHEMA.read_text(encoding='utf-8'))


def as_dict(row: sqlite3.Row) -> dict:
    """One row as a plain dict, with done as True or False instead of 1 or 0. (Done for you.)"""
    return {'id': row['id'], 'title': row['title'], 'due': row['due'], 'done': bool(row['done']),
            'created': row['created']}


def add_task(conn: sqlite3.Connection, title: str, due: str | None) -> int:
    """TODO 1: store a new open task and return its id.
    conn.execute('INSERT ... VALUES (?, ?)', (title, due)) returns a cursor, and cursor.lastrowid is the
    new id. Call conn.commit() afterwards, or the task is lost when the connection closes."""
    cursor = conn.execute('INSERT INTO tasks (title, due) VALUES (?, ?)', (title, due))
    conn.commit()
    return cursor.lastrowid


def all_tasks(conn: sqlite3.Connection) -> list[dict]:
    """TODO 1: every task as a list of dicts (use as_dict). Open tasks come first, then done ones. Within
    each group the earliest due date comes first, tasks without a due date come after those, and tasks
    that are still level stay in the order they were added. Sort in the SQL with ORDER BY."""
    rows = conn.execute(
        'SELECT * FROM tasks ORDER BY done, (due IS NULL), due, id'
    ).fetchall()
    return [as_dict(row) for row in rows]


def set_done(conn: sqlite3.Connection, task_id: int, done: bool) -> bool:
    """TODO 4: mark one task done (done=True) or open again (done=False), and commit.
    Return True if the task was there and False if no task has that id: cursor.rowcount says how many rows
    the UPDATE changed."""
    cursor = conn.execute('UPDATE tasks SET done = ? WHERE id = ?', (int(done), task_id))
    conn.commit()
    return cursor.rowcount > 0


def delete_task(conn: sqlite3.Connection, task_id: int) -> bool:
    """TODO 4: delete one task and commit. Return True if it was there and False if not."""
    cursor = conn.execute('DELETE FROM tasks WHERE id = ?', (task_id,))
    conn.commit()
    return cursor.rowcount > 0
