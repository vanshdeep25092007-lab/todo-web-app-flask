-- The tasks table. create_tables() in db.py runs this every time the app starts:
-- IF NOT EXISTS means it is made once, and your tasks are kept after that.
CREATE TABLE IF NOT EXISTS tasks (
    id      INTEGER PRIMARY KEY AUTOINCREMENT,      -- 1, 2, 3 ... never reused after a delete
    title   TEXT    NOT NULL CHECK (trim(title) <> ''),
    due     TEXT,                                   -- YYYY-MM-DD, or NULL when there is no due date
    done    INTEGER NOT NULL DEFAULT 0 CHECK (done IN (0, 1)),
    created TEXT    NOT NULL DEFAULT (datetime('now'))  -- when it was added, in UTC
);
