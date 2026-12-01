# quakecast

<img src="quakecast-icon.png" width="90" align="right" alt="quakecast icon: a blue eight-point star over a cluster of aftershocks">

**Replay earthquake sequences as time-compressed animated maps: one self-contained HTML page, plus a GIF for social media.**

**Live example:** [stuartcooley.github.io/quake-replay](https://stuartcooley.github.io/quake-replay/), the M5.0 under Santa Monica Bay on Nov. 28, 2026, and its aftershocks. It was built with quakecast ([its own repo](https://github.com/stuartcooley/quake-replay)).

There are two ways to use it:

- **One quake and its aftershocks.** Give it a USGS event ID and it centers the map on that quake.
- **Any area, any dates.** Pick an area anywhere along the West Coast, by preset name, center point or box. Then give a start and end date, and it replays every cataloged quake there in that window.

Either way it downloads the catalog from USGS and draws its own base map (coastline, freeways, town names). It writes a single HTML file that replays the quakes: each one bursts as a ring at its true location and time, with a running clock and date, a magnitude-versus-time strip, and the standard aftershock statistics.

- **One file, no keys, no tile server.** The page carries its own data and map. Open it from disk, email it, or host it anywhere, including on a phone.
- **Pick the area and dates in the page.** A panel under the headline reloads any West Coast area and time window live from USGS.
- **Time compression that works for aftershocks.** Choose 20× to 6,000× real time, and optionally skip quiet gaps: any stretch over four minutes without a quake plays as four minutes, so a quiet night doesn't mean staring at an empty map.
- **Zoom from the cluster to the region.** Preset view buttons, + and −, scroll or pinch, and drag to pan. Town names and highway numbers are placed so they never overlap.
- **Sequence statistics:** counts by magnitude, Båth's law gap, Gutenberg–Richter b-value with an estimated completeness magnitude, and aftershocks per hour (or quakes per day for an area replay).
- **Ready to share.** Every frame carries a credit line, `quakecast gif` renders an animated GIF and a poster image, and `--site-url` adds social-preview tags.

## Run it on GitHub (no install)

1. Open this repo's **Actions** tab, choose **Build replay**, then **Run workflow**.
2. Fill in **either** a USGS event ID **or** an area (a preset such as `bay-area`, a point `LAT,LON`, or a box `WEST,SOUTH,EAST,NORTH`) with a start date. End date, minimum magnitude, headline wording and a GIF are optional.
3. Press the green **Run workflow** button. About 3 minutes later, the page is live at **[stuartcooley.github.io/quakecast](https://stuartcooley.github.io/quakecast/)**. Each run replaces the previous page.

In a fork, first set **Settings → Pages → Source** to **GitHub Actions**.

## Install

You need Python 3.10 or newer.

```bash
pip install "quakecast @ git+https://github.com/stuartcooley/quakecast"
```

Optional extras:

```bash
pip install "quakecast[hires] @ git+https://github.com/stuartcooley/quakecast"   # full-detail coastline + in-page West Coast area picker
pip install "quakecast[gif] @ git+https://github.com/stuartcooley/quakecast"     # GIF and poster rendering
playwright install chromium                                                       # once, after installing [gif]
```

Without `[hires]`, coastlines come from Natural Earth (coarser), and the page's area picker can only reload the page's own area.

## Quick start

```bash
# 1a. one quake and its aftershocks (downloads the catalog from USGS)
quakecast build --event ci41581136 --region "under Santa Monica Bay" -o index.html

# 1b. or: any area and any dates
quakecast build --where bay-area --start 2026-11-01 --end 2026-11-29 -o index.html
quakecast build --where california --min-mag 2.5 --start 2026-11-22 -o index.html   # --end defaults to now

# 2. optional: animated GIF + still poster for social media
quakecast gif index.html -o replay.gif --poster poster.png
```

Open `index.html` in any browser and press **Play**. `python -m quakecast ...` works the same as `quakecast ...`.

**Finding an event ID:** open the quake on [earthquake.usgs.gov](https://earthquake.usgs.gov/earthquakes/map/). The ID is the last part of the event page URL, e.g. `.../eventpage/ci41581136`.

## Change the area and dates right in the page

Every page has a panel under the headline: **Area**, **Start**, **End** (or **Up to now**), **Min. magnitude** and **Load**. Press Load and the page fetches the quakes from USGS and replays them, with the same speed menu and controls. **Original replay** brings back the one the page was built with.

- **Area** offers this page's own map, the map as you've zoomed it now, any of the West Coast presets, or a custom point (`47.61,-122.33`) or box (`WEST,SOUTH,EAST,NORTH`).
- Dates and times are Pacific time. Big areas fill in a minimum magnitude of 2.5 if the box is empty, which you can change.
- The page carries its own West Coast base map (about 420 KB) when built with `[hires]`, so switching areas needs no rebuild. `--no-loader` leaves it out.
- Loading needs a live connection to USGS. That works when the page is opened from your computer or from your own website (for example GitHub Pages). Some previews block outside connections, including the claude.ai viewer; there the page shows a message and keeps the replay it was built with.

## Choosing an area (command line)

`--where` takes one of three things:

| Form | Example | Map area |
|---|---|---|
| Preset name | `--where bay-area` | One of the named areas below |
| Center point `LAT,LON` | `--where 34.42,-119.70` | A square `--area-km` (default 60) each way from the point |
| Box `WEST,SOUTH,EAST,NORTH` | `--where=-121.0,35.5,-120.0,36.3` | Exactly that box. Write `--where=` with an equals sign when the value starts with a minus sign |

Run `quakecast areas` to list the presets with their boxes:

`puget-sound`, `portland`, `cascadia`, `mendocino`, `bay-area`, `parkfield`, `santa-barbara`, `los-angeles`, `inland-empire`, `san-diego`, `salton-sea`, `ridgecrest`, `long-valley`, `california`, `west-coast`

In an area replay, the largest quake in the window anchors the statistics. It and the quakes within `--cluster-km` of it are drawn in red, and everything else in blue. For big areas or long windows, use `--min-mag` (for example 2.5) to keep the page light and the map readable.

## Useful options

| Option | What it does |
|---|---|
| `--event ID` | Mainshock to center on (downloads from USGS) |
| `--where AREA` | Area to replay instead: a preset, `LAT,LON` or `WEST,SOUTH,EAST,NORTH` (see above) |
| `--start`, `--end` | Replay window, as a date (`2026-11-22`) or date and time (`2026-11-29T10:42`), local to the area. With `--event`, defaults to local midnight of the mainshock day until now. With `--where`, `--start` is required and `--end` defaults to now |
| `--min-mag 2.5` | Leave out quakes smaller than this |
| `--csv FILE` | Use a saved USGS-format CSV instead (`--save-csv` keeps a copy of a download) |
| `--area-km 60` | Half-width of the map area around the mainshock or `--where LAT,LON` |
| `--cluster-km 15` | Quakes this close to the mainshock count as the sequence (red); others are blue |
| `--view "Name:LON,LAT,SPAN"` | Preset view buttons, repeatable; the first one opens. SPAN = degrees of longitude across |
| `--places FILE` | Extra labels (`name,lat,lon,priority`), e.g. neighborhoods. They win label collisions |
| `--streets` / `--streets all` | Add OpenStreetMap main roads (or every street) via the Overpass API |
| `--streets-file FILE` | Same, from a GeoJSON export (e.g. [overpass-turbo](https://overpass-turbo.eu/)) |
| `--region "under Santa Monica Bay"` | Wording for the headline. `--title` replaces the whole headline |
| `--credit TEXT` | Your name or link for the map credit |
| `--site-url URL` | Where you'll host it; adds Open Graph / Twitter preview tags using `poster.png` |
| `--no-loader` | Leave out the West Coast base map and the live area picker (smaller page) |

`quakecast gif` takes `--width`, `--seconds`, `--fps`, `--view N` and `--theme dark`.

## Publish a replay with GitHub Pages

1. Make a repo and upload your `index.html` (plus `replay.gif`, and an `apple-touch-icon.png` if you want a home-screen icon).
2. Under **Settings → Pages**, choose *Deploy from a branch*, `main`, folder `/ (root)`, and **Save**.
3. A minute or two later it's live at `https://<your-username>.github.io/<repo-name>/`.

## Roadmap: the "cast" in quakecast

No one can predict a specific earthquake. But after a sizable quake, the odds of aftershocks in the coming days can be estimated, and USGS publishes such [aftershock forecasts](https://earthquake.usgs.gov/data/oaf/) after quakes like the Santa Monica Bay M5.0. The plan:

- **Forecast mode:** give an end date in the future, and quakecast estimates how many aftershocks to expect by then, and how likely an M3, M4 or larger is. The estimate comes from the sequence's own decay rate (Omori–Utsu) and b-value (Reasenberg–Jones), which the page already computes.
- **On the map:** expected future aftershocks as blue markers, with a blue star for any expected at M2.0 or larger, placed where the sequence has been active. They'd be hollow or dashed blue, since solid blue already marks other quakes in the area.
- **Honest labels:** each forecast shown as odds with a range, next to USGS's official forecast when one exists.

## How it works

- **Catalog:** the [USGS FDSN event web service](https://earthquake.usgs.gov/fdsnws/event/1/) (ANSS ComCat), queried for a square around the mainshock or for the box you chose.
- **Coastline:** GSHHG through `basemap-data-hires`, at full resolution for local maps and lighter resolutions for state- or coast-sized areas (Natural Earth 10m land without `[hires]`).
- **Roads:** freeways and highways from Natural Earth 10m roads. OpenStreetMap streets are optional.
- **Places:** GeoNames cities of 15,000+ people via `geonamescache`, plus your own CSV. The time zone comes from the epicenter (or the area's center) via `timezonefinder`.
- **Statistics:**
  - Completeness magnitude *Mc*: maximum curvature + 0.2.
  - b-value: Aki (1965) maximum likelihood, reported only with at least 30 events above *Mc*.
  - Båth's law: the largest aftershock is typically about 1.2 magnitude units smaller than the mainshock.
- **Playback:** a piecewise-linear "virtual clock" maps replay time to real time, so skipping gaps never reorders or drops events. The GIF renderer drives the same page in headless Chromium through `window.QuakeReplay` and captures exact frames, so the GIF matches the page.

## Credits and licenses

Code: MIT, © 2026 Stuart Cooley ([LICENSE](LICENSE)).

Data in the generated pages:
- Earthquakes: [USGS / ANSS ComCat](https://earthquake.usgs.gov/data/comcat/) (public domain)
- Coastline: [GSHHG](https://www.soest.hawaii.edu/pwessel/gshhg/) (LGPL)
- Roads and land: [Natural Earth](https://www.naturalearthdata.com/) (public domain)
- Places: [GeoNames](https://www.geonames.org/) (CC BY 4.0)
- Optional streets: © [OpenStreetMap](https://www.openstreetmap.org/copyright) contributors (ODbL)

The credit line drawn on every map and GIF frame covers these attributions. Keep it when you share.
