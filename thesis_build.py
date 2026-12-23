#!/usr/bin/env python3
"""Build the thesis visualiser, at /thesis/: an interactive guide to "Can geoengineering be optimised?",
Thomas Hornigold's doctoral thesis (University of Oxford, 2023), chapter by chapter.

    python thesis_build.py --out site/thesis
    python thesis_build.py --check          # validate only, write nothing

It is a personal page, not one of the committee's, so it is UNLISTED: only the career page, itself unlisted,
links to it, and it asks search engines not to index it. Its address is public and so is this repository.

  thesis_template.html   the words, the design and the script. Page numbers are those printed in the thesis
  thesis/data.json       the numbers behind the pictures (below)
  thesis/og.png          the picture shown when someone shares the link

The typefaces come from /recommendations/fonts/ (written by recs_build.py).

WHERE THE NUMBERS COME FROM. The thesis's own data are not published, so thesis/data.json was read off its
figures by tracing curves and matching colours to their scales. Values are approximate, and the page says so.
"Bands" are HadCM3's 73 latitudes, South Pole to North Pole, 2.5 degrees apart.

    maps     world maps on HadCM3's grid, 73 rows of 96, as one character a cell: 64 steps from -v to v.
             T_uni, T_opt, T_land: warming left (°C) under an even haze, the best mix by latitude and the best
             for land (Figures 4.1 and 4.9). P_4x, P_uni, P_opt: change in rain (mm a day) with no haze, an
             even haze and the best mix for rain (4.14 and 4.15). E1 to E4: the four patterns (4.17, 4.18)
    z        the same by band. t4, tu, to: no haze, even, best mix (4.8). p4, pu, po, pp: no haze, even, best
             mix for rain as run and as forecast (4.10, 4.13). pn, ps: haze over the north, the south (3.16)
    ua, ut   for each of six injection sites: haze by band in ten-thousandths (4.4 and 4.16), and what a full
             helping of it does to temperature (4.5). The 30S response is not in any figure, so it is estimated
             from its neighbours
    aod      six other patterns of haze, by band, in ten-thousandths: four models' and Pinatubo's (3.3), and one
             that thickens towards the poles (1 + the square of the sine of latitude, p. 76)
    st, ls0  the seven stripes: change in temperature (t) and rain (p) from each, and from an even haze (tu,
             pu), every 2.5 degrees from ls0 (3.22, 3.23)
    volc     haze from volcanoes by quarter since y0, in 24 rows north to south, as one digit a quarter: the
             class of thickness in cls (1.2)
    fig23    [year, low and high if cuts start in 2020, low and high if they start in 2040] (2.3)
    base     CO2 emissions, 1765 to 2060, in billion tonnes a year: the high path followed until cuts start.
             RCP8.5 to 2015, then SSP5-8.5's fossil and industrial emissions, joined smoothly by 2023, both as
             supplied with FaIR. Of the versions tried, this came closest to the results in chapter 2
    reg      22 regions: id, name n, box b (west, south, east, north), change in rain r in per cent with no
             haze, an even one, and haze over the north and the south (3.10, 3.18), best even haze and lowest
             error o (4.30), the mixes it prefers counted double c2 and as much as the rest of the world cw
             (4.34 to 4.36), and [rest of world, region] errors under each, t2 and tw (4.28)
    world    the same mix and errors when no region counts for more
    runs     [name, completed simulations, haze] (Tables 3.1 and 4.1, and p. 76)
    coast    coastlines from Natural Earth (public domain), [longitude, latitude] pairs run together

The climate model that runs in the page is a short JavaScript version, for CO2 only, of FaIR 1.6.4 by Chris
Smith, Richard Millar, Zebedee Nicholls and Myles Allen (Apache License 2.0). It was checked against theirs:
over 14 scenarios, start and end years agree and peaks are within 0.001 °C.

Standard library only.
"""
import argparse
import json
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATE = os.path.join(HERE, "thesis_template.html")
DATA = os.path.join(HERE, "thesis", "data.json")
PREVIEW = os.path.join(HERE, "thesis", "og.png")
PAGE_URL = "https://lords-inquiries.github.io/thesis/"
FONTS = "../recommendations/fonts/"  # from the page to the site's shared typefaces
BANDS, LONGITUDES, LAST_PAGE = 73, 96, 221
SITES = ["50S", "30S", "15S", "15N", "30N", "50N"]


def check_data(d):
    """What is wrong with thesis/data.json, as a list of sentences."""
    errs = []

    def want(ok, what):
        if not ok:
            errs.append(f"thesis/data.json: {what}")

    def bands(x):
        return isinstance(x, list) and len(x) == BANDS and all(isinstance(v, (int, float)) for v in x)

    for k in ("T_uni", "T_opt", "T_land", "P_4x", "P_uni", "P_opt", "E1", "E2", "E3", "E4"):
        m = d["maps"].get(k, {})
        want(m.get("v", 0) > 0 and re.fullmatch(r"[A-Za-z0-9+/]{%d}" % (BANDS * LONGITUDES), m.get("d", "")), f"map {k} is not {BANDS} by {LONGITUDES}")
    for k in ("t4", "tu", "to", "p4", "pu", "po", "pp", "pn", "ps"):
        want(bands(d["z"].get(k)), f"z.{k} does not have {BANDS} bands")
    for k in ("ua", "ut"):
        want(list(d[k]) == SITES and all(map(bands, d[k].values())), f"{k} needs {BANDS} bands for each of {', '.join(SITES)}")
    want(all(map(bands, d["aod"].values())), f"a pattern in aod does not have {BANDS} bands")
    st = d["st"]
    want(len(st["t"]) == len(st["p"]) == 7 and len({len(x) for x in st["t"] + st["p"] + [st["tu"], st["pu"]]}) == 1, "st needs seven stripes of one length")
    want(len(d["volc"]["d"]) == 24 and len({len(r) for r in d["volc"]["d"]}) == 1, "volc needs 24 rows of one length")
    want(all(len(r) == 5 for r in d["fig23"]), "a row of fig23 does not have five numbers")
    want(len(d["base"]) == 2060 - 1765 + 1, "base does not run from 1765 to 2060")
    want(len(d["reg"]) == 22 and len({r["id"] for r in d["reg"]}) == 22, "reg does not have 22 regions")
    for r in d["reg"] + [{"id": "world", "c2": d["world"]["c"], "cw": d["world"]["c"]}]:
        want(len(r["c2"]) == len(r["cw"]) == len(SITES), f"region {r['id']} does not have six numbers in its mix")
    patterns = {"none", "even", "topt", "popt", "nh", "sh", "stripes", *SITES, *d["aod"]}
    for name, n, haze in d["runs"]:
        want(isinstance(n, int) and n > 0 and haze in patterns, f"run {name!r} has an unknown haze or no count")
    return errs


def check_page(t, d):
    """What is wrong with thesis_template.html."""
    errs = []
    for gap, n in (("/*__DATA__*/null", 1), ("__URL__", 1), ("__OG__", 1)):
        if t.count(gap) != n:
            errs.append(f"{gap} appears {t.count(gap)} times, not {n}")
    ids = re.findall(r'\sid="([^"$]+)"', re.sub(r"<script\b.*?</script>", "", t, flags=re.S))
    errs += [f"id {i!r} is used more than once" for i in sorted({i for i in ids if ids.count(i) > 1})]
    slides = re.findall(r'<section class="slide[^>]*\sid="([^"]+)"', t)
    for to in set(re.findall(r'data-to="([\w-]+)"', t)) - set(slides):
        errs.append(f"a link goes to a slide that does not exist: {to}")
    for hook in set(re.findall(r"^hooks\.(\w+)=", t, re.M)) - set(slides):
        errs.append(f"the script draws a slide that does not exist: {hook}")
    for refs in re.findall(r'class="ref">\((.*?)\)<', t):
        for p in re.findall(r"\d+", refs):
            if not 1 <= int(p) <= LAST_PAGE:
                errs.append(f"p. {p} is not a page of the thesis")
    total = sum(n for _, n, _ in d["runs"])
    if f"{total} planets" not in t:
        errs.append(f"the runs in thesis/data.json add up to {total}, but the page does not say so")
    return [f"thesis_template.html: {e}" for e in errs]


def build(t, d):
    data = json.dumps(d, separators=(",", ":"), ensure_ascii=False).replace("</", "<\\/")
    for gap, value in (("/*__DATA__*/null", data), ("__FONTS__", FONTS), ("__URL__", PAGE_URL), ("__OG__", PAGE_URL + "og.png")):
        t = t.replace(gap, value)
    return t


def main():
    ap = argparse.ArgumentParser(description="Build the thesis visualiser at /thesis/.")
    ap.add_argument("--out", help="folder to write the page to")
    ap.add_argument("--check", action="store_true", help="validate only")
    a = ap.parse_args()
    if not (a.out or a.check):
        ap.error("give --out or --check")
    with open(TEMPLATE, encoding="utf-8") as f:
        t = f.read()
    with open(DATA, encoding="utf-8") as f:
        d = json.load(f)
    errs = check_data(d) + check_page(t, d) + ([] if os.path.exists(PREVIEW) else ["thesis/og.png is missing"])
    if errs:
        sys.exit("\n".join(errs))
    if a.check:
        print("The thesis page is sound.")
        return
    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, "index.html"), "w", encoding="utf-8") as f:
        f.write(build(t, d))
    shutil.copyfile(PREVIEW, os.path.join(a.out, "og.png"))
    print(f"wrote {a.out}/index.html")


if __name__ == "__main__":
    main()
