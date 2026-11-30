"""Named map areas along the West Coast of the continental U.S., plus parsing for --where.

Boxes are [west, south, east, north] in degrees. Any other box or center point works too:
  --where bay-area                    a preset below
  --where 37.80,-122.27               a center point (lat,lon); the box half-width comes from --area-km
  --where -123.0,37.1,-121.5,38.4     a box: west,south,east,north
"""
import math

AREAS = {
    "puget-sound":   ("Puget Sound and Seattle",          [-123.4, 46.8, -121.7, 48.4]),
    "portland":      ("Portland and the Willamette Valley", [-123.6, 44.5, -122.1, 45.9]),
    "cascadia":      ("the Cascadia coast, WA to northern CA", [-127.5, 40.0, -122.0, 49.0]),
    "mendocino":     ("Cape Mendocino and Humboldt County", [-125.6, 39.7, -123.3, 41.4]),
    "bay-area":      ("the San Francisco Bay Area",        [-123.0, 37.1, -121.5, 38.4]),
    "parkfield":     ("Monterey, Hollister and Parkfield", [-122.0, 35.6, -120.2, 37.0]),
    "santa-barbara": ("Santa Barbara and Ventura",          [-120.7, 34.0, -118.8, 34.9]),
    "los-angeles":   ("the Los Angeles area",               [-119.1, 33.5, -117.6, 34.5]),
    "inland-empire": ("the Inland Empire",                  [-117.8, 33.6, -116.6, 34.4]),
    "san-diego":     ("San Diego County",                   [-117.6, 32.5, -116.1, 33.5]),
    "salton-sea":    ("the Salton Sea and Imperial Valley", [-116.4, 32.5, -115.1, 33.6]),
    "ridgecrest":    ("Ridgecrest and Searles Valley",      [-118.1, 35.4, -117.2, 36.1]),
    "long-valley":   ("Mammoth Lakes and Long Valley",      [-119.3, 37.3, -118.5, 37.9]),
    "california":    ("California",                         [-125.0, 32.4, -114.0, 42.1]),
    "west-coast":    ("the West Coast",                     [-127.5, 32.4, -114.0, 49.1]),
}


def box_from_center(lat, lon, half_km):
    dlat = half_km / 111.32
    dlon = half_km / (111.32 * math.cos(math.radians(lat)))
    return [round(lon - dlon, 4), round(lat - dlat, 4), round(lon + dlon, 4), round(lat + dlat, 4)]


def parse_where(s: str, half_km: float):
    """Returns (bbox, wording for headlines or None)."""
    key = s.strip().lower()
    if key in AREAS:
        name, box = AREAS[key]
        return list(box), name
    try:
        nums = [float(x) for x in s.split(",")]
    except ValueError:
        raise SystemExit(f"--where: unknown area '{s}'. Run 'quakecast areas' for the list, "
                         "or give LAT,LON or WEST,SOUTH,EAST,NORTH.")
    if len(nums) == 2:
        return box_from_center(nums[0], nums[1], half_km), None
    if len(nums) == 4 and nums[0] < nums[2] and nums[1] < nums[3]:
        return nums, None
    raise SystemExit("--where: give a preset name, LAT,LON, or WEST,SOUTH,EAST,NORTH (west < east, south < north).")


def size_km(bbox):
    lat = (bbox[1] + bbox[3]) / 2
    return (bbox[2] - bbox[0]) * 111.32 * math.cos(math.radians(lat)), (bbox[3] - bbox[1]) * 111.32
