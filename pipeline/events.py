import json
import sqlite3
import time
from dataclasses import dataclass, asdict
from typing import Optional
from pathlib import Path

@dataclass
class StoreEvent:
    event_type: str          # person_entered, person_exited, zone_visited, dwell_complete
    global_id: str
    track_id: int
    camera_id: int
    timestamp: float
    timestamp_iso: str
    zone: Optional[str]
    is_reentry: bool
    is_staff: bool
    dwell_seconds: Optional[float] = None
    frame_num: Optional[int] = None

class EventStore:
    def __init__(self, db_path: str):
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self._create_table()

    def _create_table(self):
        self.conn.execute("""
            CREATE TABLE IF NOT EXISTS events (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                event_type  TEXT NOT NULL,
                global_id   TEXT NOT NULL,
                track_id    INTEGER,
                camera_id   INTEGER,
                timestamp   REAL,
                timestamp_iso TEXT,
                zone        TEXT,
                is_reentry  INTEGER,
                is_staff    INTEGER,
                dwell_seconds REAL,
                frame_num   INTEGER
            )
        """)
        self.conn.execute("CREATE INDEX IF NOT EXISTS idx_event_type ON events(event_type)")
        self.conn.execute("CREATE INDEX IF NOT EXISTS idx_global_id  ON events(global_id)")
        self.conn.commit()

    def save(self, event: StoreEvent):
        d = asdict(event)
        self.conn.execute("""
            INSERT INTO events
            (event_type, global_id, track_id, camera_id, timestamp,
             timestamp_iso, zone, is_reentry, is_staff, dwell_seconds, frame_num)
            VALUES
            (:event_type, :global_id, :track_id, :camera_id, :timestamp,
             :timestamp_iso, :zone, :is_reentry, :is_staff, :dwell_seconds, :frame_num)
        """, d)
        self.conn.commit()

    def all_events(self):
        cur = self.conn.execute("SELECT * FROM events ORDER BY timestamp")
        cols = [d[0] for d in cur.description]
        return [dict(zip(cols, row)) for row in cur.fetchall()]