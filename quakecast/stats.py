"""Sequence statistics: size bands, Båth's law gap, Gutenberg-Richter b-value, Omori-style decay."""
import math
from collections import Counter


def max_curvature_mc(mags, bin_width=0.1):
    """Magnitude of completeness by maximum curvature, plus the usual +0.2 correction."""
    bins = Counter(round(math.floor(m / bin_width) * bin_width, 1) for m in mags)
    return round(max(bins, key=bins.get) + 0.2, 1)


def b_value(mags, mc, bin_width=0.01):
    """Aki (1965) maximum-likelihood b-value with Utsu's binning correction."""
    m = [x for x in mags if x >= mc]
    if len(m) < 30:
        return None, len(m)
    return math.log10(math.e) / (sum(m) / len(m) - (mc - bin_width / 2)), len(m)


def summarize(cluster, main, t_end):
    after = [q for q in cluster if q.t > main.t]
    out = {"n": len(cluster), "n_after": len(after), "main_mag": main.mag, "main_dep": main.depth}
    if after:
        big = max(after, key=lambda q: q.mag)
        out.update(big_mag=big.mag, big_t=big.t, bath=round(main.mag - big.mag, 2))
    bands = [("M6+", 6, 99), ("M5–5.9", 5, 6), ("M4–4.9", 4, 5), ("M3–3.9", 3, 4), ("M2–2.9", 2, 3), ("under M2", -9, 2)]
    out["bands"] = [[name, sum(lo <= q.mag < hi for q in cluster)] for name, lo, hi in bands]
    while out["bands"] and out["bands"][0][1] == 0:          # drop empty top bands
        out["bands"].pop(0)
    mags = [q.mag for q in after]
    if len(mags) >= 30:
        mc = max_curvature_mc(mags)
        b, n = b_value(mags, mc)
        if b:
            out.update(b=round(b, 2), mc=mc, b_n=n)
    # aftershock counts per hour (or per day for longer replays)
    span = max(t_end, after[-1].t if after else main.t) - main.t
    unit, label = (3600, "Hour") if span <= 36 * 3600 else (86400, "Day")
    counts = [0] * max(1, math.ceil(span / unit))
    for q in after:
        counts[min(len(counts) - 1, int((q.t - main.t) // unit))] += 1
    out.update(rate=counts, rate_unit=label)
    return out
