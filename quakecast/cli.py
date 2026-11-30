"""Command line:  quakecast build ...   |   quakecast gif ...   |   quakecast areas"""
import argparse
import json
import sys

from . import __version__


def _view(s):
    name, rest = s.split(":", 1)
    lon, lat, span = (float(x) for x in rest.split(","))
    return [name, lon, lat, span]


def main(argv=None):
    ap = argparse.ArgumentParser(prog="quakecast", description="Replay an earthquake sequence as a time-compressed animated map.")
    ap.add_argument("--version", action="version", version=f"quakecast {__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True)

    b = sub.add_parser("build", help="build the self-contained HTML page")
    src = b.add_argument_group("events")
    src.add_argument("--event", help="USGS/ComCat event id of the mainshock, e.g. ci41581136")
    src.add_argument("--where", help="area instead of (or as well as) --event: a preset name (see 'quakecast areas'), "
                     "LAT,LON (box half-width from --area-km) or WEST,SOUTH,EAST,NORTH")
    src.add_argument("--min-mag", type=float, help="leave out quakes smaller than this (useful for big areas or long windows)")
    src.add_argument("--csv", help="use a saved USGS-format CSV instead of downloading")
    src.add_argument("--save-csv", help="also save the downloaded catalog to this CSV")
    src.add_argument("--start", help="replay start, ISO date or time (local to the area unless it has an offset); default with --event: local midnight of the mainshock day")
    src.add_argument("--end", help="replay end, ISO time or 'now'; default: now (or the last event in --csv)")
    src.add_argument("--tz", help="IANA time zone for the clock; default: looked up from the epicenter")
    m = b.add_argument_group("map")
    m.add_argument("--area-km", type=float, default=60, help="half-width of the map area in km (default 60)")
    m.add_argument("--cluster-km", type=float, default=15, help="events this close to the mainshock count as the sequence (default 15)")
    m.add_argument("--places", help="CSV of extra place labels: name,lat,lon[,priority]; listed first, they win collisions")
    m.add_argument("--view", action="append", type=_view, metavar="NAME:LON,LAT,SPAN",
                   help="preset view button (repeatable; the first is the opening view). SPAN is degrees of longitude across")
    m.add_argument("--no-roads", action="store_true", help="skip the Natural Earth highway layer")
    m.add_argument("--streets", nargs="?", const="main", choices=["main", "all"],
                   help="add OpenStreetMap roads via Overpass: main roads, or all including residential streets")
    m.add_argument("--streets-file", help="OpenStreetMap roads as GeoJSON (e.g. an overpass-turbo export) instead of --streets")
    m.add_argument("--no-loader", action="store_true",
                   help="leave out the West Coast map and live loading panel (smaller page; it can still reload this map's area)")
    t = b.add_argument_group("text")
    t.add_argument("--title", help="headline; default 'An M5.0 near <town> and the N aftershocks that followed'")
    t.add_argument("--region", help="replaces 'near <town>' in the default headline, e.g. 'under Santa Monica Bay'")
    t.add_argument("--label", help="small line above the clock on the map")
    t.add_argument("--credit", help="your link or name for the map credit (default github.com/stuartcooley/quakecast)")
    t.add_argument("--site-url", help="where the page will be hosted; adds social preview tags pointing at poster.png there")
    b.add_argument("-o", "--out", default="index.html")

    sub.add_parser("areas", help="list the preset --where areas")

    g = sub.add_parser("gif", help="render a built page to an animated GIF (+ poster PNG)")
    g.add_argument("page")
    g.add_argument("-o", "--out", default="replay.gif")
    g.add_argument("--poster", default="poster.png")
    g.add_argument("--width", type=int, default=640)
    g.add_argument("--seconds", type=float, default=14)
    g.add_argument("--fps", type=int, default=12)
    g.add_argument("--view", type=int, help="preset view number to film (0 = first)")
    g.add_argument("--theme", choices=["light", "dark"], default="light")

    a = ap.parse_args(argv)
    if a.cmd == "areas":
        from .areas import AREAS, size_km
        for k, (name, box) in AREAS.items():
            w, h = size_km(box)
            print(f"{k:14} {name}  ({w:,.0f} × {h:,.0f} km)  --where {','.join(f'{v:g}' for v in box)}")
        return
    if a.cmd == "build":
        if not (a.event or a.csv or a.where):
            ap.error("give --event (a USGS event id), --where (an area, with --start/--end) or --csv (saved catalog)")
        from .build import build
        print(json.dumps(build(a), indent=1, ensure_ascii=False))
    else:
        from .gif import render
        print(json.dumps(render(a.page, a.out, a.poster, a.width, a.seconds, a.fps, a.view, a.theme)))


if __name__ == "__main__":
    sys.exit(main())
