"""Render a replay page to an animated GIF and a still poster image with a headless browser.

Needs:  pip install "quakecast[gif]"  and once:  playwright install chromium
"""
import io
from pathlib import Path


def render(page: str, gif_out: str, poster_out: str | None = None, width: int = 640, seconds: float = 14,
           fps: int = 12, view: int | None = None, theme: str = "light", hold: float = 2.5) -> dict:
    from PIL import Image
    from playwright.sync_api import sync_playwright

    frames = []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        pg = browser.new_page(viewport={"width": 1100, "height": 1400}, device_scale_factor=1,
                              color_scheme=theme)
        pg.goto(Path(page).resolve().as_uri())
        pg.wait_for_function("window.QuakeReplay !== undefined")
        pg.evaluate(f"document.getElementById('map').style.width='{width}px'")
        if view is not None:
            pg.click(f'#views button[data-v="{view}"]')
        pg.evaluate("QuakeReplay.capture(true)")
        pg.wait_for_timeout(600)                          # let web fonts settle
        dur = pg.evaluate("QuakeReplay.duration()")
        n = int(seconds * fps)
        pg.evaluate(f"QuakeReplay.setSpeed({dur / seconds})")  # rings age in replay-seconds
        el = pg.locator("#map")
        for k in range(n + 1):
            pg.evaluate(f"QuakeReplay.render({dur * k / n})")
            frames.append(Image.open(io.BytesIO(el.screenshot())).convert("RGB"))
        pg.evaluate("QuakeReplay.capture(false); document.body.classList.add('capture')")
        pg.evaluate(f"QuakeReplay.render({dur})")
        poster = Image.open(io.BytesIO(el.screenshot())).convert("RGB")
        browser.close()

    # one shared palette keeps colours steady from frame to frame
    pal = frames[-1].quantize(colors=128, method=Image.Quantize.MEDIANCUT)
    q = [f.quantize(palette=pal, dither=Image.Dither.NONE) for f in frames]
    durs = [int(1000 / fps)] * len(q)
    durs[-1] = int(hold * 1000)
    q[0].save(gif_out, save_all=True, append_images=q[1:], duration=durs, loop=0, optimize=True, disposal=1)
    if poster_out:
        poster.save(poster_out)
    return dict(frames=len(q), size_kb=round(Path(gif_out).stat().st_size / 1024), px=frames[0].size)
