"""SQLite storage using the standard library (default fallback when SQLAlchemy is not installed)."""
import json
import sqlite3
import threading


class SqliteRepo:
    backend = "sqlite3"

    def __init__(self, path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self.lock = threading.Lock()
        self.db = sqlite3.connect(path, check_same_thread=False)
        self.reset()

    def reset(self):
        with self.lock, self.db:
            for t in ("metrics", "decisions"):
                self.db.execute(f"DROP TABLE IF EXISTS {t}")
                self.db.execute(f"CREATE TABLE {t} (id INTEGER PRIMARY KEY AUTOINCREMENT, payload TEXT NOT NULL)")

    def _add(self, table, row):
        with self.lock, self.db:
            self.db.execute(f"INSERT INTO {table} (payload) VALUES (?)", (json.dumps(row),))

    def _last(self, table, limit):
        with self.lock:
            rows = self.db.execute(f"SELECT payload FROM {table} ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
        return [json.loads(r[0]) for r in rows][::-1]

    def add_metric(self, row):
        self._add("metrics", row)

    def add_decision(self, row):
        self._add("decisions", row)

    def metrics(self, limit=120):
        return self._last("metrics", limit)

    def decisions(self, limit=40):
        return self._last("decisions", limit)
