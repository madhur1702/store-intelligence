import time
import numpy as np
from dataclasses import dataclass, field
from typing import Dict, Optional, List, Tuple
from uuid import uuid4

REENTRY_TIMEOUT_SECONDS = 300   # 5 minutes — if seen again within this, it's a re-entry
STAFF_BBOX_HEIGHT_RATIO = 0.6   # staff often fill more of the frame near fixed positions

@dataclass
class PersonSession:
    global_id: str                 # our stable UUID across re-entries
    track_ids: List[int]           # all ByteTrack IDs this person had
    camera_id: int
    first_seen: float              # unix timestamp
    last_seen: float
    last_centroid: Tuple[float, float]
    is_staff: bool = False
    is_reentry: bool = False
    zone_history: List[str] = field(default_factory=list)

class GlobalTracker:
    """
    Maintains a stable identity for each person across:
    - track ID changes (occlusion / brief disappearance)
    - re-entries (left store, came back)
    """

    def __init__(self, fps: float = 25.0):
        self.fps = fps
        self.active: Dict[int, PersonSession] = {}       # track_id → session
        self.lost: List[PersonSession] = []              # sessions that exited
        self.global_sessions: Dict[str, PersonSession] = {}

    def update(self, track_id: int, centroid: Tuple[float, float],
               camera_id: int, timestamp: float) -> PersonSession:

        # Already tracking this track_id
        if track_id in self.active:
            session = self.active[track_id]
            session.last_seen = timestamp
            session.last_centroid = centroid
            return session

        # New track_id — check if it matches a recently lost person (re-entry)
        matched = self._match_lost(centroid, camera_id, timestamp)

        if matched:
            matched.track_ids.append(track_id)
            matched.last_seen = timestamp
            matched.last_centroid = centroid
            matched.is_reentry = True
            self.active[track_id] = matched
            self.lost.remove(matched)
            return matched

        # Brand new person
        session = PersonSession(
            global_id=str(uuid4()),
            track_ids=[track_id],
            camera_id=camera_id,
            first_seen=timestamp,
            last_seen=timestamp,
            last_centroid=centroid,
        )
        self.active[track_id] = session
        self.global_sessions[session.global_id] = session
        return session

    def mark_lost(self, track_id: int):
        if track_id in self.active:
            session = self.active.pop(track_id)
            session.last_seen = time.time()
            self.lost.append(session)

    def _match_lost(self, centroid, camera_id, timestamp) -> Optional[PersonSession]:
        best: Optional[PersonSession] = None
        best_dist = float("inf")

        for session in self.lost:
            # Must be same camera and within re-entry window
            if session.camera_id != camera_id:
                continue
            if (timestamp - session.last_seen) > REENTRY_TIMEOUT_SECONDS:
                continue

            dist = np.hypot(
                centroid[0] - session.last_centroid[0],
                centroid[1] - session.last_centroid[1]
            )
            if dist < 150 and dist < best_dist:   # 150px proximity threshold
                best_dist = dist
                best = session

        return best

    def get_active_track_ids(self) -> List[int]:
        return list(self.active.keys())

    def cleanup_expired_lost(self, current_timestamp: float):
        self.lost = [
            s for s in self.lost
            if (current_timestamp - s.last_seen) <= REENTRY_TIMEOUT_SECONDS
        ]