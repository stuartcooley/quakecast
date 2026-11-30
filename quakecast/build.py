"""Assemble the self-contained replay page."""
import html
import json
import math
import re
import time
from datetime import datetime, timedelta
from importlib import resources
from zoneinfo import ZoneInfo

from . import geo
from .areas import AREAS, parse_where
from .data import Quake, fetch_box, fetch_catalog, fetch_event, km_between, load_csv
from .stats import summarize

REPO = "github.com/stuartcooley/quakecast"


def strf(d, fmt: str) -> str:
    """strftime with %-d (day) and %-I (12-hour) without leading zeros, on Windows as well as Mac and Linux."""
    fmt = fmt.replace("%-d", str(d.day))
    if hasattr(d, "hour"):
        fmt = fmt.replace("%-I", str(d.hour % 12 or 12))
    return d.strftime(fmt)


def _local_tz(lat: float, lon: float, tz: str | None) -> str:
    if tz:
        return tz
    try:
        from timezonefinder import TimezoneFinder
        tf = TimezoneFinder()
        return tf.timezone_at(lng=lon, lat=lat) or tf.closest_timezone_at(lng=lon, lat=lat) or "UTC"
    except Exception:
        return "UTC"


def _parse_when(s: str | None, tz: ZoneInfo) -> float | None:
    if not s:
        return None
    if s == "now":
        return time.time()
    d = datetime.fromisoformat(s.replace("Z", "+00:00"))
    return (d if d.tzinfo else d.replace(tzinfo=tz)).timestamp()


def _box(lat, lon, half_km):
    dlat = half_km / 111.32
    dlon = half_km / (111.32 * math.cos(math.radians(lat)))
    return [round(lon - dlon, 4), round(lat - dlat, 4), round(lon + dlon, 4), round(lat + dlat, 4)]


MAP_ASPECT = 1.15                                          # width / height of the map frame in template.html


def _fit_aspect(b):
    """Pad a [w, s, e, n] box (in km terms) to the map frame's shape so 'Whole area' shows all of it."""
    h0 = b[3] - b[1]                                       # room for the clock panel on top, the caption below
    b = [b[0], b[1] - 0.10 * h0, b[2], b[3] + 0.24 * h0]
    k = math.cos(math.radians((b[1] + b[3]) / 2))
    w, h = (b[2] - b[0]) * k, b[3] - b[1]
    if w < h * MAP_ASPECT:
        pad = (h * MAP_ASPECT - w) / k / 2
        return [round(b[0] - pad, 4), b[1], round(b[2] + pad, 4), b[3]]
    pad = (w / MAP_ASPECT - h) / 2
    return [b[0], round(b[1] - pad, 4), b[2], round(b[3] + pad, 4)]


def _daily(rows, start, end, tz):
    """Quakes per local calendar day across the window, with short date labels."""
    d, last = datetime.fromtimestamp(start, tz).date(), datetime.fromtimestamp(end, tz).date()
    days = []
    while d <= last:
        days.append(d); d += timedelta(days=1)
    counts = [0] * len(days)
    for q in rows:
        counts[days.index(datetime.fromtimestamp(q.t, tz).date())] += 1
    return counts, [strf(x, "%a %b %-d") for x in days]


def _town(place: str) -> str:
    """'5 km SW of Manhattan Beach, CA' -> 'Manhattan Beach, CA'."""
    return re.sub(r"^\s*[\d.]+\s*km\s+[NSEW]{1,3}\s+of\s+", "", place).strip()


def _auto_views(cluster, bbox):
    lons, lats = [q.lon for q in cluster], [q.lat for q in cluster]
    cx, cy = (min(lons) + max(lons)) / 2, (min(lats) + max(lats)) / 2
    kx = math.cos(math.radians(cy))
    ext = max(max(lons) - min(lons), (max(lats) - min(lats)) / kx * 1.15)
    tight = max(0.06, ext * 1.8)
    full = bbox[2] - bbox[0]
    mid = min(full * 0.6, max(tight * 2.8, 0.25))
    return [["Sequence", cx, cy, round(tight, 3)], ["Nearby", cx, cy, round(mid, 3)],
            ["Region", (bbox[0] + bbox[2]) / 2, (bbox[1] + bbox[3]) / 2, round(full, 3)]]


def build(args) -> dict:
    # ---- events ------------------------------------------------------------------------
    # Two ways in: --event (center on one mainshock) or --where (any area, with --start/--end).
    where_box, area_name = parse_where(args.where, args.area_km) if args.where else (None, None)
    main = None
    if args.csv:
        rows = load_csv(args.csv)
        main = next((q for q in rows if q.id == args.event), None) if args.event else None
        if not (main or where_box):
            main = max(rows, key=lambda q: q.mag)
    elif args.event:
        main = fetch_event(args.event)
    if main:
        tz_lat, tz_lon = main.lat, main.lon
    else:
        tz_lat, tz_lon = (where_box[1] + where_box[3]) / 2, (where_box[0] + where_box[2]) / 2
    tzname = _local_tz(tz_lat, tz_lon, args.tz)
    tz = ZoneInfo(tzname)
    if main:
        day0 = datetime.fromtimestamp(main.t, tz).replace(hour=0, minute=0, second=0, microsecond=0)
        start = _parse_when(args.start, tz) or day0.timestamp()
    elif args.start:
        start = _parse_when(args.start, tz)
    else:
        raise SystemExit("With --where and no --event, give --start (and optionally --end), e.g. --start 2026-11-22")
    if args.csv:
        end = _parse_when(args.end, tz) or rows[-1].t + 600
    else:
        end = _parse_when(args.end, tz) or (min(time.time(), start + 7 * 86400) if main else time.time())
        if where_box:
            rows, raw = fetch_box(where_box, start, end, args.min_mag)
        else:
            rows, raw = fetch_catalog(main.lat, main.lon, args.area_km * 1.42, start, end)
        if args.save_csv:
            open(args.save_csv, "w", encoding="utf-8").write(raw)
    if end <= start:
        raise SystemExit("--end must be after --start")
    sel = where_box or _box(main.lat, main.lon, args.area_km)
    rows = [q for q in rows if start <= q.t <= end and geo._in_box(sel, q.lon, q.lat)
            and (args.min_mag is None or q.mag >= args.min_mag)]
    bbox = _fit_aspect(sel) if where_box else sel           # widen the map so the whole area fits the frame
    if not rows:
        raise SystemExit("No cataloged quakes in that area and time window. Try a wider area, longer window or lower --min-mag.")
    area_mode = main is None
    if area_mode:                                          # the largest quake in the window anchors the statistics
        main = max(rows, key=lambda q: q.mag)
    cl = {q.id for q in rows if km_between(q.lat, q.lon, main.lat, main.lon) <= args.cluster_km}
    cluster = [q for q in rows if q.id in cl]
    end = max(end, rows[-1].t + 60)

    # ---- base map ----------------------------------------------------------------------
    land, coast_src = geo.coastline(bbox)
    roads, road_src = [], []
    if not args.no_roads:
        try:
            roads += geo.highways(bbox); road_src.append("Natural Earth")
        except Exception as e:
            print(f"  highways skipped: {e}")
    if args.streets_file:
        roads += geo.streets_from_file(args.streets_file, bbox); road_src.append("© OpenStreetMap contributors")
    elif args.streets:
        try:
            roads += geo.streets(bbox, local=args.streets == "all"); road_src.append("© OpenStreetMap contributors")
        except Exception as e:
            print(f"  streets skipped: {e}")
    roads.sort(key=lambda r: -r[0])                       # minor roads first, freeways on top
    town = _town(main.place)
    places = geo.places(bbox, args.places, focus=town.split(",")[0])

    # ---- text --------------------------------------------------------------------------
    stats = summarize(cluster, main, end)
    fmt_day = lambda t: strf(datetime.fromtimestamp(t, tz), "%a., %b. %-d, %Y")
    fmt_when = lambda t: strf(datetime.fromtimestamp(t, tz), "%-I:%M %p") + " " + fmt_day(t)
    live = end >= time.time() - 2 * 86400
    if area_mode:
        where = args.region or area_name or "the selected area"
        d0, d1 = (datetime.fromtimestamp(x, tz) for x in (start, end))
        span = (strf(d0, "%b. %-d") + (f"–{strf(d1, '%-d')}" if (d0.month, d0.year) == (d1.month, d1.year)
                else f" – {strf(d1, '%b. %-d')}") if d0.date() != d1.date() else strf(d0, "%b. %-d")) + d1.strftime(", %Y")
        minm = f" of M{args.min_mag:g} or larger" if args.min_mag is not None else ""
        title = args.title or f"{len(rows)} earthquakes in {where}, {span}"
        dek = (f"Every cataloged quake{minm} in {where} from {fmt_when(start)} to {fmt_when(end)}, replayed at its "
               f"true location and time. The largest (M{main.mag:.1f}, {main.place}) and the quakes "
               f"within {args.cluster_km:g} km of it are in red.")
        stats["rate"], stats["rate_labels"] = _daily(rows, start, end, tz)
        stats["rate_unit"], stats["rate_title"] = "Day", "Quakes per day (whole area)"
    else:
        region = args.region or (f"near {town}" if town else "")
        title = args.title or f"An M{main.mag:.1f} {region}{',' if ',' in region else ''} and the {stats['n_after']} aftershocks that followed"
        dek = (f"Every cataloged quake within {args.area_km:g} km of the epicenter from "
               f"{fmt_when(start)}, replayed at its true location and time.")
    if live:
        dek += " Still developing: magnitudes are preliminary and small events are still being added."
    credit_parts = ["Data: USGS ANSS ComCat", f"Coastline: {coast_src}"]
    if road_src:
        credit_parts.append("Roads: " + ", ".join(road_src))
    credit_parts += ["Places: GeoNames", args.credit or REPO]
    views = [[v[0], float(v[1]), float(v[2]), float(v[3])] for v in (args.view or [])] or _auto_views(cluster, bbox)
    if area_mode and not args.view:
        views = [["Whole area"] + views[2][1:], ["Largest quake"] + views[1][1:], ["Close-up"] + views[0][1:]]

    data = dict(
        bbox=bbox, land=land, roads=roads, places=places, tz=tzname, views=views,
        default_view=min(1, len(views) - 1) if not (args.view or area_mode) else 0,
        t_start=start, t_end=end, main_id=main.id, main_t=main.t,
        ev=[[round(q.t, 2), q.lat, q.lon, q.depth, q.mag, q.place, q.id, int(q.id in cl)] for q in rows],
        stats=stats, cluster_km=args.cluster_km, n_other=len(rows) - len(cluster),
        label=args.label or (f"{where[0].upper() + where[1:] if where.startswith('the ') else where} · {span}" if area_mode
                             else f"M{main.mag:.1f} · {town or 'epicenter'} · {fmt_day(main.t)}"),
        main_label="Largest quake" if area_mode else "Mainshock",
        credit=" · ".join(credit_parts),
        credit_mid=f"Data: USGS · Map: {', '.join([coast_src] + [r.replace('© OpenStreetMap contributors', '© OSM') for r in road_src] + ['GeoNames'])} · {args.credit or REPO}",
        credit_short=f"Data: USGS · {args.credit or REPO}",
        asof=strf(datetime.fromtimestamp(end, tz), "%-I:%M %p %Z, %b %-d"),
        event_url=f"https://earthquake.usgs.gov/earthquakes/eventpage/{main.id}",
        title=title, dek=dek, page_title=f"M{main.mag:.1f} quake replay · {town}" if not area_mode else f"Quake replay · {where}",
        sel=sel, area_name=(where if area_mode else f"the {town.split(',')[0]} area" if town else None),
        areas=[[k, name, box] for k, (name, box) in AREAS.items()],
    )
    if not args.no_loader:
        try:
            data["wc"] = geo.west_coast()
        except Exception as e:
            print(f"  West Coast base map skipped: {e}")
    page = resources.files("quakecast").joinpath("template.html").read_text(encoding="utf-8")
    og = ""
    if args.site_url:
        u = args.site_url.rstrip("/") + "/"
        og = (f'<meta property="og:url" content="{html.escape(u)}">'
              f'<meta property="og:image" content="{html.escape(u)}poster.png">'
              f'<meta name="twitter:card" content="summary_large_image">')
    page = (page.replace("{{TITLE}}", html.escape(title)).replace("{{DEK}}", html.escape(dek))
                .replace("{{PAGE_TITLE}}", html.escape(data["page_title"]))
                .replace("{{OG}}", og)
                .replace("/*__DATA__*/null", json.dumps(data, separators=(",", ":"), ensure_ascii=False)
                         .replace("</", "<\\/")))
    with open(args.out, "w", encoding="utf-8") as f:
        f.write(page)
    return dict(title=title, events=len(rows), cluster=len(cluster), roads=len(roads), places=len(places),
                tz=tzname, size_kb=round(len(page.encode()) / 1024), **{k: v for k, v in stats.items()
                                                                        if k in ("bath", "b", "mc")})
