"""Base-map layers drawn by the page itself: coastline, roads and place names.

Nothing here needs a tile server or API key. Sources:
  coastline  GSHHG full resolution via basemap-data-hires (falls back to Natural Earth 10m land)
  highways   Natural Earth 10m roads (public domain)
  streets    OpenStreetMap via the Overpass API (optional, --streets; ODbL, credited on the map)
  places     GeoNames cities of 15,000+ people via geonamescache (CC BY 4.0), plus your own CSV
"""
import csv
import json
import os
import urllib.parse
import urllib.request
from pathlib import Path

CACHE = Path(os.environ.get("QUAKECAST_CACHE", Path.home() / ".cache" / "quakecast"))
NE = "https://raw.githubusercontent.com/nvkelso/natural-earth-vector/master/geojson/"
OVERPASS = "https://overpass-api.de/api/interpreter"
UA = {"User-Agent": "quakecast (https://github.com/stuartcooley/quakecast)"}
OSM_RANK = {"motorway": 1, "trunk": 2, "primary": 3, "secondary": 3, "tertiary": 4,
            "residential": 5, "unclassified": 5}


def _cached(url: str, name: str) -> Path:
    CACHE.mkdir(parents=True, exist_ok=True)
    p = CACHE / name
    if not p.exists():
        with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=300) as r:
            p.write_bytes(r.read())
    return p


def _r(v):
    return round(v, 4)


def _thin(ring, bbox):
    """Drop points closer together than ~1/1500 of the map width (keeps big-area pages small)."""
    tol = max(bbox[2] - bbox[0], bbox[3] - bbox[1]) / 1500
    if tol < 0.0005:
        return ring
    out = [ring[0]]
    for p in ring[1:]:
        if abs(p[0] - out[-1][0]) + abs(p[1] - out[-1][1]) >= tol:
            out.append(p)
    return out if len(out) >= 3 else ring


def _in_box(bbox, x, y, pad=0.0):
    return bbox[0] - pad <= x <= bbox[2] + pad and bbox[1] - pad <= y <= bbox[3] + pad


def coastline(bbox):
    """Land polygons as [[lon, lat], ...] rings, plus the name of the source used."""
    try:
        from mpl_toolkits.basemap import Basemap
        span = max(bbox[2] - bbox[0], bbox[3] - bbox[1])     # full detail for local maps, lighter for big areas
        res = "f" if span <= 2 else "h" if span <= 5 else "i"
        m = Basemap(projection="cyl", llcrnrlon=bbox[0], llcrnrlat=bbox[1], urcrnrlon=bbox[2],
                    urcrnrlat=bbox[3], resolution=res)
        rings = [_thin([[_r(x), _r(y)] for x, y in zip(*p)], bbox) for p, typ in
                 zip(m.coastpolygons, m.coastpolygontypes) if typ in (1, 3)]
        return rings, "GSHHG"
    except Exception:                                # basemap missing or no coastline in box
        pass
    rings = []
    for f in json.loads(_cached(NE + "ne_10m_land.geojson", "ne_10m_land.geojson").read_text(encoding="utf-8"))["features"]:
        g = f["geometry"]
        polys = g["coordinates"] if g["type"] == "MultiPolygon" else [g["coordinates"]]
        for poly in polys:
            ring = poly[0]
            if any(_in_box(bbox, x, y, 0.5) for x, y in ring):
                rings.append([[_r(x), _r(y)] for x, y in ring])
    return rings, "Natural Earth"


def _lines_from_geojson(features, bbox, rank_of):
    out = []
    for f in features:
        g, pr = f.get("geometry") or {}, f.get("properties") or {}
        rank = rank_of(pr)
        if rank is None or g.get("type") not in ("LineString", "MultiLineString"):
            continue
        for line in (g["coordinates"] if g["type"] == "MultiLineString" else [g["coordinates"]]):
            if any(_in_box(bbox, x, y, 0.05) for x, y, *_ in line):
                out.append([rank, str(pr.get("ref") or pr.get("name") or ""), [[_r(x), _r(y)] for x, y, *_ in line]])
    return out


def highways(bbox):
    data = json.loads(_cached(NE + "ne_10m_roads.geojson", "ne_10m_roads.geojson").read_text(encoding="utf-8"))
    return _lines_from_geojson(data["features"], bbox,
                               lambda p: {"Major Highway": 1, "Secondary Highway": 2}.get(p.get("type")))


def streets(bbox, local=False):
    """Main roads (and with local=True, residential streets) from OpenStreetMap via Overpass."""
    kinds = "motorway|trunk|primary|secondary|tertiary" + ("|residential|unclassified" if local else "")
    s, w, n, e = bbox[1], bbox[0], bbox[3], bbox[2]
    q = f'[out:json][timeout:180];way[highway~"^({kinds})$"]({s},{w},{n},{e});out geom;'
    req = urllib.request.Request(OVERPASS, data=urllib.parse.urlencode({"data": q}).encode(), headers=UA)
    with urllib.request.urlopen(req, timeout=240) as r:
        ways = json.loads(r.read())["elements"]
    feats = [{"geometry": {"type": "LineString", "coordinates": [[p["lon"], p["lat"]] for p in w["geometry"]]},
              "properties": w.get("tags", {})} for w in ways if w.get("geometry")]
    return _lines_from_geojson(feats, bbox, lambda p: OSM_RANK.get(p.get("highway")))


def streets_from_file(path, bbox):
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    return _lines_from_geojson(data["features"], bbox, lambda p: OSM_RANK.get(p.get("highway")))


def places(bbox, extra_csv=None, focus=None):
    """[name, lat, lon, priority]; lower priority labels are placed first and win collisions.

    extra_csv rows (name,lat,lon[,priority]) come first, then the town named in the mainshock's
    USGS description (focus), then GeoNames cities by population.
    """
    out, seen = [], set()
    if extra_csv:
        with open(extra_csv, encoding="utf-8") as f:
            for i, r in enumerate(csv.DictReader(f)):
                out.append([r["name"], float(r["lat"]), float(r["lon"]), float(r.get("priority") or i)])
                seen.add(r["name"].lower())
    try:
        import geonamescache
        cities = [c for c in geonamescache.GeonamesCache().get_cities().values()
                  if _in_box(bbox, c["longitude"], c["latitude"])]
    except ImportError:
        cities = []
    cities.sort(key=lambda c: -c["population"])
    for i, c in enumerate(cities):
        if c["name"].lower() in seen:
            continue
        pri = 50 if focus and c["name"].lower() == focus.lower() else 100 + i
        out.append([c["name"], _r(c["latitude"]), _r(c["longitude"]), pri])
    return sorted(out, key=lambda p: p[3])


CORE = [-128.0, 32.0, -111.0, 49.5]                # full detail here: the coast and the presets
WEST_COAST = [-142.0, 29.0, -100.0, 52.0]          # wider than the coast so padded views never show an edge


def west_coast():
    """A lighter base map for the whole West Coast, so a page can switch areas without being rebuilt."""
    from mpl_toolkits.basemap import Basemap
    m = Basemap(projection="cyl", llcrnrlon=WEST_COAST[0], llcrnrlat=WEST_COAST[1], urcrnrlon=WEST_COAST[2],
                urcrnrlat=WEST_COAST[3], resolution="h")
    land = []
    for p, typ in zip(m.coastpolygons, m.coastpolygontypes):
        if typ in (1, 3):
            ring = _thin_tol([[round(x, 3), round(y, 3)] for x, y in zip(*p)], 0.004, CORE, 0.03)
            if len(ring) >= 4:
                land.append(ring)
    roads = [[r, n, _thin_tol([[round(x, 3), round(y, 3)] for x, y in l], 0.01)] for r, n, l in highways(CORE)]
    places_ = [[n, round(la, 3), round(lo, 3), pr] for n, la, lo, pr in places(WEST_COAST)]
    return dict(land=land, roads=roads, places=places_)


def _thin_tol(ring, tol, core=None, far_tol=None):
    out = [ring[0]]
    for p in ring[1:-1]:
        t = tol if core is None or _in_box(core, p[0], p[1]) else far_tol
        if abs(p[0] - out[-1][0]) + abs(p[1] - out[-1][1]) >= t:
            out.append(p)
    out.append(ring[-1])
    return out
