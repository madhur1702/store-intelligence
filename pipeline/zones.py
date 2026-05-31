from dataclasses import dataclass
from typing import List, Tuple, Optional, Dict
import numpy as np
import cv2

@dataclass
class Zone:
    name: str
    polygon: List[Tuple[float, float]]  # fractions of frame (0.0 to 1.0)
    zone_type: str  # entry_exit, browse, checkout, staff_area

# ── Per-camera zone definitions ──────────────────────────────────────────────
# Coordinates are (x, y) as fractions of frame width/height (0.0 → 1.0)
# Adjust these after looking at your sample frames in data/zone_setup/

# Based on actual Brigade Road store floor plan:
# - Entrance: LEFT side (existing glass door)
# - Back wall: Korean/skincare brands (EB Korean, Face Shop, Good Vibes etc.)
# - Front wall: Makeup brands (Maybelline, Faces Canada, Lakme etc.)
# - Center: F.O.H with Makeup Unit (circular display) + Fragrance/Nail
# - Right: Cash Counter (checkout) + PMU station

CAMERA_ZONES: Dict[int, List[Zone]] = {

    1: [  # Skincare shelves (back wall — EB Korean, Face Shop, Good Vibes, DermDoc)
        Zone("skincare_back_wall",  [(0.0,0.0), (1.0,0.0), (1.0,0.45),(0.0,0.45)],  "browse"),
        Zone("foh_center",          [(0.0,0.45),(0.65,0.45),(0.65,0.75),(0.0,0.75)], "browse"),
        Zone("makeup_counter",      [(0.65,0.45),(1.0,0.45),(1.0,0.75),(0.65,0.75)], "browse"),
        Zone("display_table",       [(0.2,0.75),(0.8,0.75),(0.8,1.0),(0.2,1.0)],     "browse"),
        Zone("store_floor",         [(0.0,0.0), (1.0,0.0),(1.0,1.0),(0.0,1.0)],      "browse"),
    ],

    2: [  # Wide angle — sees F.O.H + makeup front wall (Maybelline, Faces Canada, Lakme)
        Zone("makeup_front_wall",   [(0.0,0.17),(0.5,0.17),(0.5,0.77),(0.0,0.77)],   "browse"),
        Zone("skincare_back_wall",  [(0.5,0.17),(0.88,0.17),(0.88,0.77),(0.5,0.77)], "browse"),
        Zone("cash_counter",        [(0.88,0.0),(1.0,0.0),(1.0,0.5),(0.88,0.5)],     "checkout"),
        Zone("entrance_zone",       [(0.0,0.77),(1.0,0.77),(1.0,1.0),(0.0,1.0)],     "entry_exit"),
        Zone("store_floor",         [(0.0,0.0),(1.0,0.0),(1.0,1.0),(0.0,1.0)],       "browse"),
    ],

    3: [  # Entrance glass door (left side of store per floor plan)
        Zone("entrance_door",       [(0.2,0.3),(0.85,0.3),(0.85,0.78),(0.2,0.78)],   "entry_exit"),
        Zone("outside_threshold",   [(0.2,0.78),(0.85,0.78),(0.85,1.0),(0.2,1.0)],   "entry_exit"),
        Zone("inside_store",        [(0.0,0.0),(1.0,0.0),(1.0,0.3),(0.0,0.3)],       "browse"),
        Zone("store_floor",         [(0.0,0.0),(1.0,0.0),(1.0,1.0),(0.0,1.0)],       "browse"),
    ],

    4: [  # Stockroom / back office — staff only
        Zone("staff_area",          [(0.0,0.0),(1.0,0.0),(1.0,1.0),(0.0,1.0)],       "staff_area"),
    ],

    5: [  # Cash Counter / POS (right side of store per floor plan)
        Zone("cash_counter",        [(0.0,0.15),(0.45,0.15),(0.45,0.62),(0.0,0.62)],  "checkout"),
        Zone("checkout_queue",      [(0.45,0.15),(0.75,0.15),(0.75,0.62),(0.45,0.62)],"checkout"),
        Zone("pmu_station",         [(0.75,0.0),(1.0,0.0),(1.0,0.5),(0.75,0.5)],      "browse"),
        Zone("browse_near_checkout",[(0.0,0.62),(1.0,0.62),(1.0,1.0),(0.0,1.0)],      "browse"),
        Zone("store_floor",         [(0.0,0.0),(1.0,0.0),(1.0,1.0),(0.0,1.0)],        "browse"),
    ],
}

# Fallback zones for any camera not in CAMERA_ZONES
DEFAULT_ZONES = CAMERA_ZONES[2]


class ZoneMapper:
    def __init__(self, frame_width: int, frame_height: int, camera_id: int = 1):
        self.w = frame_width
        self.h = frame_height
        self.camera_id = camera_id
        self.zones = CAMERA_ZONES.get(camera_id, DEFAULT_ZONES)

        # Pre-scale polygons to pixel coords
        self.pixel_zones = []
        for zone in self.zones:
            px_poly = [
                (int(x * self.w), int(y * self.h))
                for x, y in zone.polygon
            ]
            self.pixel_zones.append((zone, np.array(px_poly, dtype=np.float32)))

    def get_zone(self, centroid: Tuple[float, float]) -> Optional[str]:
        cx, cy = centroid
        point = (float(cx), float(cy))

        # Priority order: entry_exit first, then checkout, then browse
        for priority_type in ["entry_exit", "checkout", "browse"]:
            for zone, poly in self.pixel_zones:
                if zone.zone_type != priority_type:
                    continue
                result = cv2.pointPolygonTest(poly, point, False)
                if result >= 0:
                    return zone.name
        return "store_floor"

    def is_entry_exit(self, zone_name: Optional[str]) -> bool:
        if not zone_name:
            return False
        for zone in self.zones:
            if zone.name == zone_name and zone.zone_type == "entry_exit":
                return True
        return False

    def is_staff_area(self, zone_name: Optional[str]) -> bool:
        if not zone_name:
            return False
        for zone in self.zones:
            if zone.name == zone_name and zone.zone_type == "staff_area":
                return True
        return False