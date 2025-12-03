from __future__ import annotations

import csv
import sqlite3
from datetime import datetime, date
from pathlib import Path
from typing import Dict, Iterable, List, Tuple

from .settings import DATA_DIR


DB_PATH = DATA_DIR / "events.db"


class Storage:
    def __init__(self, db_path: Path = DB_PATH):
        self.db_path = db_path
        self._ensure_schema()

    def _ensure_schema(self) -> None:
        conn = sqlite3.connect(self.db_path)
        try:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ts TEXT NOT NULL,
                    qr INTEGER NOT NULL,
                    worker TEXT NOT NULL
                );
                """
            )
            conn.commit()
        finally:
            conn.close()

    def add_event(self, qr: int, worker: str) -> None:
        conn = sqlite3.connect(self.db_path)
        try:
            conn.execute(
                "INSERT INTO events (ts, qr, worker) VALUES (?, ?, ?)",
                (datetime.utcnow().isoformat(), qr, worker),
            )
            conn.commit()
        finally:
            conn.close()

    def counts_for_date(self, target: date) -> Dict[str, int]:
        start = datetime.combine(target, datetime.min.time()).isoformat()
        end = datetime.combine(target, datetime.max.time()).isoformat()
        conn = sqlite3.connect(self.db_path)
        try:
            cursor = conn.execute(
                "SELECT worker, COUNT(*) FROM events WHERE ts BETWEEN ? AND ? GROUP BY worker",
                (start, end),
            )
            return {row[0]: row[1] for row in cursor.fetchall()}
        finally:
            conn.close()

    def events_for_date(self, target: date) -> List[Tuple[str, int, str]]:
        start = datetime.combine(target, datetime.min.time()).isoformat()
        end = datetime.combine(target, datetime.max.time()).isoformat()
        conn = sqlite3.connect(self.db_path)
        try:
            cursor = conn.execute(
                "SELECT ts, qr, worker FROM events WHERE ts BETWEEN ? AND ? ORDER BY ts",
                (start, end),
            )
            return cursor.fetchall()
        finally:
            conn.close()

    def available_dates(self) -> List[str]:
        conn = sqlite3.connect(self.db_path)
        try:
            cursor = conn.execute("SELECT substr(ts, 1, 10) as day FROM events GROUP BY day ORDER BY day DESC")
            return [row[0] for row in cursor.fetchall()]
        finally:
            conn.close()

    def export_csv(self, target: date, destination: Path) -> Path:
        rows = self.events_for_date(target)
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open("w", newline="", encoding="utf-8") as fp:
            writer = csv.writer(fp)
            writer.writerow(["Fecha", "Hora", "QR", "Empacador"])
            for ts, qr, worker in rows:
                dt = datetime.fromisoformat(ts)
                writer.writerow([dt.date().isoformat(), dt.time().isoformat(timespec="seconds"), qr, worker])
        return destination
