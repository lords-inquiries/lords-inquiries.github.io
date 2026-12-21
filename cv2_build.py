#!/usr/bin/env python3
"""Build Thomas Hornigold's unlisted career page, at /thomas-hornigold/.

    python cv2_build.py --out site/thomas-hornigold
    python cv2_build.py --check          # validate only, write nothing

This is the page's second version, and the current one. The first (cv_build.py) is kept as a backup
at /thomas-hornigold-2/. To swap them, exchange PATH in the two builders and the --out folders in
the workflow. Like the first it is UNLISTED: no page on the site links here, and it asks search
engines not to index it, but its address is public and so is this repository.

What differs from the first: it opens with email addresses and with how many of the committee's
recommendations have been acted on; the report visualisers and the annotated CV come next; it adds a
section on managing and teaching and three case studies; and the timeline of every recommendation and
the register of the eight reports are gone. Some facts are brought up to date.

  cv2_template.html            the words and the design of the page
  cv2_summary.html             its one-slide summary ("Start here"), also the PDF's first page
  cv2_print_template.html      its A4 edition, which the workflow prints to the PDF
  cv/v2.json                   what changes from the first version's data: notes on the CV, the case
                               studies, the fellows' recommendations and the email addresses
  cv/cv-3-v2.webp              page 3 of the CV, with one line brought up to date
  cv/v2.pdf                    a copy of the PDF, used if the daily build cannot print one
  impact/<slug>.json           the reading of each recommendation, counted for the opening

Everything else (letters, sessions, quotes, through-lines, report cards) comes from cv_build.py and
cv/thomas-hornigold.json, so the two versions stay in step. To stop publishing the backup, delete its
two steps in the workflow, but keep those two files. Standard library only.
"""
import argparse
import collections
import glob
import html
import json
import os
import re
import shutil
import sys

import cv_build as v1
from impact_build import RUN_DATE  # the date of the last full reading of the recommendations

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "cv", "v2.json")
TEMPLATE = os.path.join(HERE, "cv2_template.html")
PRINT_TEMPLATE = os.path.join(HERE, "cv2_print_template.html")
SUMMARY = os.path.join(HERE, "cv2_summary.html")
PDF = os.path.join(HERE, "cv", "v2.pdf")
PATH = "thomas-hornigold"  # where this version is published; the workflow builds it there
PAGE_URL = f"{v1.SITE_URL}/{PATH}/"
e = html.escape


def load_cv():
    """The first version's data with this version's changes on top. Returns (cv, errors)."""
    cv, new, errs = v1.load(v1.SRC), v1.load(SRC), []
    cv["cv_pages"]["files"] = new["cv_files"]
    zones = {z["id"]: z for z in cv["zones"]}
    for k, patch in new["zones"].items():
        if k in zones:
            zones[k].update(patch)
        else:
            errs.append(f"no note called {k!r} on the CV")
    for k in ("cases", "fellows", "fellows_url", "emails"):
        cv[k] = new[k]
    return cv, errs


def outcomes():
    """How many recommendations have a reply from the Government, and what became of them."""
    c = collections.Counter()
    for f in sorted(glob.glob(os.path.join(HERE, "impact", "*.json"))):
        c.update(r["s"] for r in v1.load(f)["recs"].values())
    answered = sum(c.values()) - c["awaiting"]
    return {"answered": answered, "done": c["done"], "part": c["part"],
            "other": answered - c["done"] - c["part"], "total": sum(c.values())}


# ---------- three reports, and what changed ----------

def case_html(case, data, shape):
    rep = next(r for r in data["reports"] if r["id"] == case["from"])
    motif, col = "", {"bg": "#0F2A26", "fg": "#EAF2EF", "mute": "#95AEA8", "hi": "#FF4155"}
    try:
        import st_build  # the tracker's builder, for each report's colours and drawing
        raw = v1.load(os.path.join(HERE, "reports", case["from"] + ".json"))
        col = {**st_build.CARD_DEFAULT, **(raw.get("card") or {})}
        svg = st_build.MOTIFS.get(col["motif"], st_build.motif_bars)(raw["recs"], col)
        motif = f'<svg class="fmotif" viewBox="0 0 480 212" preserveAspectRatio="xMidYMid slice" aria-hidden="true" focusable="false">{svg}</svg>'
    except Exception as ex:  # the page still works without the drawing
        print(f"cv2: no drawing for {case['from']} ({ex})", file=sys.stderr)
    nums = {"{{oral}}": str(rep["oral"]), "{{written}}": str(rep["written"])}

    def fill(s):
        for k, v in nums.items():
            s = s.replace(k, v)
        return s

    steps = "".join(f'<li><p class="fw">{e(s["when"])}</p><p>{s["what"]} <a class="src" href="{e(s["url"])}">{e(s["src"])}</a></p></li>'
                    for s in case["steps"])
    return f'''<article class="feat {shape}" id="case-{e(case["from"])}" style="--fb:{e(col["bg"])};--ff:{e(col["fg"])};--fm:{e(col["mute"])};--fh:{e(col.get("link", col["hi"]))}">
<div class="fin"><div class="fh">{motif}<p class="fp">{e(rep["paper"])}, {v1.month(rep["date"])}</p><h3>{e(case["title"])}</h3>
<h4>The question</h4><p>{fill(case["question"])}</p>
<h4>My part</h4><p>{fill(case["part"])}</p>
<p class="fx"><a class="pill" href="{e(rep["deck"])}">Visualise the report</a><a class="pill ghost" href="../science-and-tech-impact/#{e(case["from"])}">Track its recommendations</a></p></div>
<div class="fr"><h4>What it asked for, and what followed</h4><ol class="fs">{steps}</ol></div></div></article>'''


def cases_html(cv, data):
    """In date order: two side by side, then the latest across the full width."""
    *pair, last = cv["cases"]
    return ('<div class="pair">\n' + "\n".join(case_html(c, data, "half") for c in pair) + "\n</div>\n"
            + case_html(last, data, "wide"))


# ---------- leading and teaching ----------

def fellows_html(cv):
    return "\n".join(
        f'<figure class="fq"><blockquote><q>{e(f["text"])}</q></blockquote>'
        f'<figcaption><b>{e(f["who"])}</b> <span>{e(f["role"])}, {e(f["date"])}</span></figcaption></figure>' for f in cv["fellows"])


def emails_html(cv):
    """Each address as a link, with its @ written as an entity to put off the simplest harvesters."""
    return "".join(f'<a href="mailto:{a}">{a}</a>' for a in (e(x).replace("@", "&#64;") for x in cv["emails"]))


# ---------- the one-slide summary ----------

def summary_html(cv, data, doms, root, page):
    with open(SUMMARY, encoding="utf-8") as f:
        s = re.sub(r"^\s*<!--.*?-->\s*", "", f.read(), count=1, flags=re.S)
    top = max(len(r["recs"]) for r in data["reports"]) or 1
    reps = "\n".join(
        f'<li style="--c:{doms[r["domain"]]["color"]}"><a href="{e(r["deck"])}" aria-label="{e(r["title"])}, {r["date"][:4]}: '
        f'{len(r["recs"])} conclusions and recommendations. Visualise the report">'
        f'<span class="y">{r["date"][:4]}</span><span class="t">{e(r["short"])}</span>'
        f'<span class="b" aria-hidden="true"><i style="width:{len(r["recs"]) / top * 100:.0f}%"></i></span><span class="n">{len(r["recs"])}</span></a></li>'
        for r in data["reports"])
    q = next(q for q in cv["quotes"] if q["who"] == "Baroness Northover")
    quote = (f'<blockquote class="sm-q"><q>{e(q["text"])}</q></blockquote>'
             f'<p class="sm-cite"><a href="{e(q["url"])}">{e(q["who"])}, House of Lords, {v1.month(q["date"])}</a></p>')
    for k, v in {"<!--SM-REPORTS-->": reps, "<!--SM-QUOTE-->": quote, "__ROOT__": root, "__PAGE__": page}.items():
        s = s.replace(k, v)
    return s


def build(out):
    cv, errs = load_cv()
    data, more = v1.gather(cv)
    errs += more + v1.check_cv(cv)
    n = outcomes()
    if n["total"] != data["totals"]["rec"]:
        errs.append(f"the impact review reads {n['total']} recommendations, but the reports have {data['totals']['rec']}")
    known = {r["id"] for r in data["reports"]}
    errs += [f"no report called {c['from']!r} for a case study" for c in cv["cases"] if c["from"] not in known]
    if errs:
        return None, errs
    doms = {d["id"]: d for d in cv["domains"]}
    t = data["totals"]
    sheets, notes = v1.cv_html(cv)
    nviz = len({l["viz"] for l in data["letters"] if l["viz"]})  # one presentation covers three visa letters
    tiles, chips = v1.shelf_html(cv, data, doms)
    th_intro, th_rows = v1.threads_html(cv)
    shared = {
        "<!--CASES-->": cases_html(cv, data), "<!--FELLOWS-->": fellows_html(cv), "<!--EMAILS-->": emails_html(cv),
        "<!--THREADSINTRO-->": th_intro, "<!--THREADS-->": th_rows, "<!--SESSIONS-->": v1.sessions_html(data),
        "<!--LETTERS-->": v1.letters_html(data), "<!--QUOTES-->": v1.quotes_html(cv), "<!--MISSION-->": v1.mission_html(cv),
    }
    words = {"{{zones}}": str(len(cv["zones"])), "{{vizletters_w}}": v1.NUM.get(nviz, str(nviz)),
             "{{vizletters_W}}": v1.NUM.get(nviz, str(nviz)).capitalize(), "{{run_date}}": v1.long_date(RUN_DATE),
             "__FELLOWSURL__": e(cv["fellows_url"]), "__URL__": PAGE_URL, "__SHORTURL__": v1.short_url(PAGE_URL), "__OG__": f"{PAGE_URL}og.png", "__PDF__": v1.PDF_NAME}
    for k in ("answered", "done", "part", "other"):
        words["{{n_" + k + "}}"] = str(n[k])
    for k, v in t.items():
        words["{{" + k + "}}"] = f"{v:,}"
        words["{{" + k + "_w}}"] = v1.NUM.get(v, f"{v:,}")
    # the page: links are relative to its own address
    fills = {"<!--SUMMARY-->": summary_html(cv, data, doms, "../", ""), "<!--SHEETS-->": sheets, "<!--NOTES-->": notes,
             "<!--TILES-->": tiles, "<!--CHIPS-->": chips, **shared, "__FONTS__": "../recommendations/fonts/", "__ROOT__": "../", **words}
    with open(TEMPLATE, encoding="utf-8") as f:
        page, left = v1.fill(f.read(), fills)
    if left:
        return None, [f"unfilled placeholders in the template: {left}"]
    # the print edition, at print/ below the page: every link made absolute, for the PDF
    pfills = {"<!--SUMMARY-->": summary_html(cv, data, doms, f"{v1.SITE_URL}/", PAGE_URL), **shared,
              "__FONTS__": "../../recommendations/fonts/", "__ROOT__": f"{v1.SITE_URL}/", **words}
    with open(PRINT_TEMPLATE, encoding="utf-8") as f:
        pr, left = v1.fill(f.read(), pfills)
    if left:
        return None, [f"unfilled placeholders in the print template: {left}"]
    pr = pr.replace('href="../', f'href="{v1.SITE_URL}/').replace('href="#', f'href="{PAGE_URL}#')
    # every link to a part of the page must lead somewhere
    ids = set(re.findall(r'\bid="([^"]+)"', page))
    dead = sorted({h for h in re.findall(r'href="#([^"]+)"', page) if h not in ids})
    if dead:
        return None, [f"links to parts of the page that do not exist: {dead}"]
    if out:
        os.makedirs(os.path.join(out, "print"), exist_ok=True)
        with open(os.path.join(out, "index.html"), "w", encoding="utf-8") as f:
            f.write(page)
        with open(os.path.join(out, "print", "index.html"), "w", encoding="utf-8") as f:
            f.write(pr)
        if os.path.exists(v1.OG):
            shutil.copy(v1.OG, os.path.join(out, "og.png"))
        if os.path.exists(PDF):
            shutil.copy(PDF, os.path.join(out, v1.PDF_NAME))
        for f in cv["cv_pages"]["files"]:
            shutil.copy(os.path.join(HERE, "cv", f), os.path.join(out, f))
    return n, []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=f"site/{PATH}")
    ap.add_argument("--check", action="store_true", help="validate only, write nothing")
    a = ap.parse_args()
    n, errs = build(None if a.check else a.out)
    if errs:
        for x in errs:
            print(f"cv2: {x}", file=sys.stderr)
        sys.exit("cv2: nothing written.")
    print(f"cv2: {'valid' if a.check else 'wrote ' + os.path.join(a.out, 'index.html')}: of {n['answered']} recommendations "
          f"answered, {n['done']} done and {n['part']} in part")


if __name__ == "__main__":
    main()
