from __future__ import annotations

import sqlite3
from pathlib import Path

from .migrations import apply_migrations, seed_defaults


class Database:
    def __init__(self, db_path: str | Path) -> None:
        self._shared_connection: sqlite3.Connection | None = None
        self._use_uri = isinstance(db_path, str) and db_path.startswith("file:")
        self._memory_mode = db_path == ":memory:" or (
            self._use_uri and "mode=memory" in db_path
        )

        if self._memory_mode or self._use_uri:
            self.db_path = db_path
        else:
            self.db_path = Path(db_path)
            self.db_path.parent.mkdir(parents=True, exist_ok=True)

    def connect(self) -> sqlite3.Connection:
        if self._memory_mode:
            if self._shared_connection is None:
                self._shared_connection = self._create_connection()
            return self._shared_connection
        return self._create_connection()

    def _create_connection(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self.db_path, uri=self._use_uri)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        connection.execute("PRAGMA journal_mode = WAL")
        connection.execute("PRAGMA synchronous = NORMAL")
        return connection

    def initialize(self) -> None:
        with self.connect() as connection:
            apply_migrations(connection)
            seed_defaults(connection)

    def backup_to(self, destination: str | Path) -> Path:
        target = Path(destination)
        target.parent.mkdir(parents=True, exist_ok=True)

        if self._memory_mode:
            with sqlite3.connect(target) as destination_connection:
                self.connect().backup(destination_connection)
            return target

        with self.connect() as source_connection:
            source_connection.execute("PRAGMA wal_checkpoint(FULL)")
            with sqlite3.connect(target) as destination_connection:
                source_connection.backup(destination_connection)
        return target

    def restore_from(self, source: str | Path) -> Path:
        source_path = Path(source)
        if not source_path.exists():
            raise FileNotFoundError(source_path)

        with sqlite3.connect(source_path) as source_connection:
            with self.connect() as destination_connection:
                source_connection.backup(destination_connection)
        return source_path

    def close(self) -> None:
        if self._shared_connection is not None:
            self._shared_connection.close()
            self._shared_connection = None
