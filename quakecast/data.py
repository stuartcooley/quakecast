"""Earthquake catalog access: USGS FDSN web service or a local CSV in the same format."""
import csv
import io
import json
import math
import urllib.parse
import urllib.request
from dataclasses import dataclass
from datetime import datetime, timezone

USGS = "https://earthquake.usgs.gov/fdsnws/event/1/query"
UA = {"User-Agent": "quakecast (https://github.com/stuartcooley/quakecast)"}


@dataclass
class Quake:
    t: float          # Unix seconds, UTC
    lat: float
    lon: float
    depth: float      # km
    mag: float
    place: str
    id: str


def _get(url: str) -> bytes:
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
        return r.read()


def _parse_time(s: str) -> float:
    return datetime.fromisoformat(s.strip().replace("Z", "+00:00")).timestamp()


def parse_csv(text: str) -> list[Quake]:
    out = []
    for r in csv.DictReader(io.StringIO(text)):
        if not r.get("mag"):
            continue
        out.append(Quake(_parse_time(r["time"]), float(r["latitude"]), float(r["longitude"]),
                         float(r["depth"] or 0), float(r["mag"]), r.get("place", ""), r["id"]))
    return sorted(out, key=lambda q: q.t)


def load_csv(path: str) -> list[Quake]:
    with open(path, encoding="utf-8") as f:
        return parse_csv(f.read())


def fetch_event(event_id: str) -> Quake:
    """Look up one event (the mainshock) by its USGS/ComCat id, e.g. ci41581136."""
    d = json.loads(_get(f"{USGS}?{urllib.parse.urlencode({'eventid': event_id, 'format': 'geojson'})}"))
    p, (lon, lat, depth) = d["properties"], d["geometry"]["coordinates"][:3]
    return Quake(p["time"] / 1000, lat, lon, depth, p["mag"], p.get("place") or "", event_id)


def fetch_catalog(lat: float, lon: float, radius_km: float, start: float, end: float) -> tuple[list[Quake], str]:
    """All cataloged events within radius_km of (lat, lon) between start and end (Unix seconds)."""
    iso = lambda t: datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
    q = {"format": "csv", "latitude": lat, "longitude": lon, "maxradiuskm": radius_km,
         "starttime": iso(start), "endtime": iso(end), "orderby": "time-asc"}
    text = _get(f"{USGS}?{urllib.parse.urlencode(q)}").decode()
    return parse_csv(text), text


def fetch_box(bbox, start: float, end: float, min_mag: float | None = None) -> tuple[list[Quake], str]:
    """All cataloged events inside bbox [west, south, east, north] between start and end (Unix seconds)."""
    iso = lambda t: datetime.fromtimestamp(t, timezone.utc).strftime("%Y-%m-%dT%H:%M:%S")
    q = {"format": "csv", "minlongitude": bbox[0], "minlatitude": bbox[1], "maxlongitude": bbox[2],
         "maxlatitude": bbox[3], "starttime": iso(start), "endtime": iso(end), "orderby": "time-asc"}
    if min_mag is not None:
        q["minmagnitude"] = min_mag
    text = _get(f"{USGS}?{urllib.parse.urlencode(q)}").decode()
    return parse_csv(text), text


def km_between(lat1, lon1, lat2, lon2) -> float:
    dlat, dlon = math.radians(lat2 - lat1), math.radians(lon2 - lon1)
    h = math.sin(dlat / 2) ** 2 + math.cos(math.radians(lat1)) * math.cos(math.radians(lat2)) * math.sin(dlon / 2) ** 2
    return 12742 * math.asin(math.sqrt(h))
