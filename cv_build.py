#!/usr/bin/env python3
"""Build the first version of Thomas Hornigold's unlisted career page, kept as a backup at /thomas-hornigold-2/.

    python cv_build.py --out site/thomas-hornigold-2
    python cv_build.py --check          # validate only, write nothing

The current version, at /thomas-hornigold/, is built by cv2_build.py, which imports this file and
starts from the same data, so keep both.

UNLISTED. No page on the site links here, and the page asks search engines not to
index it, but its address is public and so is this repository.

The words of the page are in cv_template.html. Its figures and lists are built here from
the same data as the rest of the site, so they stay in step with it:

  cv/thomas-hornigold.json   what only this page needs: each report's evidence counts,
                             debate and coverage, the follow-up items, the Hansard quotes, the
                             notes on each part of the CV, the through-lines and the featured case
  cv/cv-N.webp               the CV's pages as pictures (contact details removed), copied as is
  cv/v1.pdf                  a copy of the PDF edition, used if the daily build cannot print one

It writes the page, its print edition (print/index.html, A4, with links made absolute) and
the PDF. The workflow then prints print/ to the PDF with the runner's Chrome; check it with
--check-pdf. cv_summary.html (the one-slide summary) and cv_record.js (the timeline) go
into both the page and the print edition.
  reports/<slug>.json        each report's conclusions and recommendations (the dots)
  letters/<deck>.json        the asks in each letter (the rings)
  st_letters_sessions.json   the committee's letters and one-off evidence sessions; anything
                             dated before the JSON's "from" is left out

The shared typefaces come from /recommendations/fonts/ (written by recs_build.py); the four
report cards come from st_build.py, so they match the tracker's. Standard library only.
"""
import argparse
import html
import json
import os
import re
import shutil
import sys
from datetime import date

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = os.path.join(HERE, "cv", "thomas-hornigold.json")
OG = os.path.join(HERE, "cv", "thomas-hornigold.og.png")
TEMPLATE = os.path.join(HERE, "cv_template.html")
PRINT_TEMPLATE = os.path.join(HERE, "cv_print_template.html")  # the A4 edition the PDF is printed from
SUMMARY = os.path.join(HERE, "cv_summary.html")    # the one-slide summary, in both
RECORD_JS = os.path.join(HERE, "cv_record.js")     # the timeline, in both
PDF = os.path.join(HERE, "cv", "v1.pdf")  # a fallback copy; the daily build prints a fresh one
PDF_NAME = "thomas-hornigold-science-policy.pdf"
SITE_URL = os.environ.get("SITE_URL", "https://lords-inquiries.github.io").rstrip("/")
PATH = "thomas-hornigold-2"  # where this version is published; the workflow builds it there
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August",
          "September", "October", "November", "December"]
INNER = str.maketrans("“”", "‘’")  # quote marks inside a quote
NUM = {2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight", 9: "nine", 10: "ten", 11: "eleven", 12: "twelve"}


def e(s):
    return html.escape(str(s), quote=True)


def long_date(d):
    y, m, dd = (int(x) for x in d.split("-"))
    return f"{dd} {MONTHS[m - 1]} {y}"


def month(d):
    y, m = (int(x) for x in d.split("-")[:2])
    return f"{MONTHS[m - 1]} {y}"


def short(text, n=230):
    t = re.sub(r"\s+", " ", text).strip()
    if len(t) <= n:
        return t
    cut = t[:n].rsplit(" ", 1)[0].rstrip(",;:")
    return cut + "…"


def short_url(url):
    """An address as it is printed in the words of a page: no https://, no last slash."""
    return url.split("//", 1)[-1].rstrip("/")


def load(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def gather(cv):
    """Everything the page draws, from the JSON files. Returns (data, errors)."""
    errs = []
    start = cv["from"]
    doms = {d["id"]: d for d in cv["domains"]}
    reports = []
    for r in cv["reports"]:
        path = os.path.join(HERE, "reports", r["slug"] + ".json")
        if not os.path.exists(path):
            errs.append(f"no reports/{r['slug']}.json")
            continue
        rep = load(path)
        if r["domain"] not in doms:
            errs.append(f"{r['slug']}: unknown domain {r['domain']!r}")
        for k in ("start", "debate"):
            if r.get(k) and not DATE.match(r[k]):
                errs.append(f"{r['slug']}: {k} should be YYYY-MM-DD")
        gr = rep.get("gr") or {}
        grd = None
        m = re.search(r"(\d{1,2}) (\w+) (\d{4})", gr.get("label", ""))
        if m:
            grd = f"{m.group(3)}-{MONTHS.index(m.group(2)) + 1:02d}-{int(m.group(1)):02d}"
        else:
            m = re.search(r"in (\w+) (\d{4})", gr.get("label", ""))
            if m:
                grd = f"{m.group(2)}-{MONTHS.index(m.group(1)) + 1:02d}"
        recs = [[x["n"], "r" if x["kind"] == "rec" else "c", short(x["text"]), x.get("para")] for x in rep["recs"]]
        reports.append({
            "id": r["slug"], "short": r["short"], "title": rep["title"], "date": rep["published"],
            "paper": rep["paper"], "session": rep.get("session", ""), "domain": r["domain"],
            "start": r["start"], "written": r["written"], "oral": r["oral"],
            "gr": {"d": grd, "url": gr.get("url")} if gr else None, "gr_due": rep.get("gr_due"),
            "debate": {"d": r["debate"], "scheduled": bool(r.get("debate_scheduled")),
                       "url": r.get("debate_url"), "mentions": r.get("mentions", 0)} if r.get("debate") else None,
            "deck": f"../recommendations/{r['slug']}/", "explore": f"../recommendations/{r['slug']}/explore/",
            "pdf": rep.get("pdf"), "work": rep.get("work"), "about": r["about"],
            "headline": r["headline"], "headline_lead": r.get("headline_lead", ""),
            "coverage": r.get("coverage", []), "recs": recs,
        })
    reports.sort(key=lambda x: x["date"])

    cur = load(os.path.join(HERE, "st_letters_sessions.json"))
    lmeta = cv["letters"]
    decks = {}

    def deck(name):
        if name not in decks:
            decks[name] = load(os.path.join(HERE, "letters", name + ".json"))
        return decks[name]

    letters = []
    for ent in cur["letters"]:
        meta = lmeta.get(ent["id"])
        dated = [x for x in ent["letters"] if x["d"] >= start]
        if not dated:
            continue
        if not meta:
            errs.append(f"letter {ent['id']!r} in st_letters_sessions.json has no entry in the CV's letters")
            continue
        asks_spec = meta.get("asks") or []
        reply = (ent.get("responses") or [None])[0]
        for i, x in enumerate(dated):
            spec = asks_spec[i] if i < len(asks_spec) else None
            asks = []
            viz = ent.get("viz") or ""
            if spec:
                dk = deck(spec["deck"])
                qs = [q for q in dk["questions"] if not spec.get("letter") or q.get("letter") == spec["letter"]]
                asks = [[q["n"], q.get("status", ""), short(q.get("q") or q.get("short") or "")] for q in qs]
                viz = f"../letters/{spec['deck']}/"
            letters.append({
                "id": ent["id"] + (f"-{i + 1}" if len(dated) > 1 else ""), "short": meta["short"] + (" (follow-up)" if i else ""),
                "title": ent["topic"], "date": x["d"], "domain": meta["domain"], "url": x["url"],
                "to": (meta.get("to") or [""])[min(i, len(meta.get("to") or [""]) - 1)], "viz": viz,
                "reply": {"d": reply["d"], "from": reply.get("from", ""), "url": reply["url"]} if reply else None,
                "asks": asks,
            })
    letters.sort(key=lambda x: x["date"])

    sdom = cv.get("session_domains", {})
    sessions = []
    for g in cur["sessions"]:
        for it in g["items"]:
            if it.get("show") is False or it["d"] < start:
                continue
            key = it.get("who") or it.get("topic")
            sessions.append({"d": it["d"], "group": g["title"], "who": it.get("who") or "", "role": it.get("role") or "",
                             "topic": it.get("topic") or "", "with": it.get("with") or "", "url": it.get("url") or "",
                             "domain": sdom.get(key, "research")})
    sessions.sort(key=lambda x: x["d"])

    inquiries = [{"short": r["short"], "start": r["start"], "end": r["date"], "domain": r["domain"], "report": r["id"]} for r in reports]
    for x in cv.get("inquiries_extra", []):
        inquiries.append({"short": x["short"], "start": x["start"], "end": x["end"], "domain": x["domain"], "letter": x["letter"]})
    inquiries.sort(key=lambda x: x["start"])

    n_con = sum(1 for r in reports for q in r["recs"] if q[1] == "c")
    n_rec = sum(1 for r in reports for q in r["recs"] if q[1] == "r")
    totals = {
        "reports": len(reports), "cr": n_con + n_rec, "con": n_con, "rec": n_rec,
        "letters": len(letters), "asks": sum(len(l["asks"]) for l in letters),
        "sessions": len(sessions), "written": sum(r["written"] for r in reports), "oral": sum(r["oral"] for r in reports),
        "debates": sum(1 for r in reports if r["debate"] and not r["debate"]["scheduled"]),
        "mentions": cv["mentions"]["total"], "members": len(cv["mentions"]["members"]),
        "responses": sum(1 for r in reports if r["gr"]),
    }
    if sum((r["debate"] or {}).get("mentions", 0) for r in reports) != totals["mentions"]:
        errs.append("the reports' mentions do not add up to mentions.total")
    data = {"from": start, "until": cv["until"], "now": cv["now"], "today": date.today().isoformat(), "domains": cv["domains"], "reports": reports,
            "letters": letters, "sessions": sessions, "inquiries": inquiries, "totals": totals}
    return data, errs


# ---------- the parts of the page drawn from the data ----------

def dom_tag(doms, d):
    x = doms[d]
    return f'<span class="dom"><i style="--c:{x["color"]}"></i>{e(x["name"])}</span>'


def register(data, doms):
    out = []
    for r in reversed(data["reports"]):
        nc = sum(1 for q in r["recs"] if q[1] == "c")
        nr = len(r["recs"]) - nc
        steps = [f'<li><b>Inquiry opened</b> {long_date(r["start"])}</li>',
                 f'<li><b>Report published</b> {long_date(r["date"])}</li>']
        if r["gr"] and r["gr"]["d"]:
            gd = long_date(r["gr"]["d"]) if len(r["gr"]["d"]) == 10 else month(r["gr"]["d"])
            steps.append(f'<li><b>Government response</b> <a href="{e(r["gr"]["url"])}">{gd}</a></li>')
        elif r.get("gr_due"):
            steps.append(f'<li><b>Government response</b> due {long_date(r["gr_due"])}</li>')
        if r["debate"]:
            dd = r["debate"]
            if dd["scheduled"]:
                steps.append(f'<li><b>Lords debate</b> scheduled for {long_date(dd["d"])}</li>')
            else:
                link = f'<a href="{e(dd["url"])}">{long_date(dd["d"])}, in Hansard</a>' if dd.get("url") else long_date(dd["d"])
                steps.append(f'<li><b>Lords debate</b> {link}</li>')
        news = ""
        if r["coverage"]:
            news = '<p class="news"><b>Coverage and responses</b> ' + ", ".join(
                f'<a href="{e(c["url"])}">{e(c["name"])}</a>' for c in r["coverage"]) + "</p>"
        lead = (e(r["headline_lead"]) + " ") if r["headline_lead"] else ""
        out.append(f'''<article class="rep" id="r-{e(r["id"])}" style="--c:{doms[r["domain"]]["color"]}">
<div class="rep-id"><p class="paper">{e(r["paper"]).replace("HL Paper ", "HL&nbsp;Paper&nbsp;")}</p><p class="when">{month(r["date"])}</p>{dom_tag(doms, r["domain"])}</div>
<div class="rep-main"><h3><a href="{e(r["deck"])}">{e(r["title"])}</a></h3>
<p class="about">{e(r["about"])}</p>
<p class="head">{lead}<q>{e(r["headline"])}</q></p>
<p class="facts"><span><b>{r["written"]}</b> written submissions</span><span><b>{r["oral"]}</b> evidence sessions</span><span><b>{len(r["recs"])}</b> conclusions and recommendations, {nr} of them recommendations</span></p>
<p class="links"><a class="vis" href="{e(r["deck"])}">Visualise the report</a><a href="{e(r["explore"])}">Explore all {len(r["recs"])} conclusions and recommendations</a>{f'<a href="{e(r["pdf"])}">The report (PDF)</a>' if r.get("pdf") else ""}</p></div>
<div class="rep-side"><ol class="steps">{"".join(steps)}</ol>{news}</div>
</article>''')
    return "\n".join(out)


def followed(cv, data, doms):
    rep = {r["id"]: r for r in data["reports"]}
    out = []
    for f in cv["followed"]:
        r = rep.get(f["from"])
        dom = r["domain"] if r else ("health" if f["from"] == "clinical-academics" else "research")
        title = r["short"] if r else {"clinical-academics": "Clinical academics", "science-visas": "Science visas"}.get(f["from"], f["from"])
        href = r["deck"] if r else f"../letters/{f['from']}/"
        out.append(f'''<li style="--c:{doms[dom]["color"]}"><div class="ask"><p class="from"><a href="{e(href)}">{e(title)}</a> <span>{e(f["ref"])}</span></p><p>{e(f["asked"])}</p></div>
<div class="then"><p class="from">{e(f["when"])}</p><p>{e(f["what"])} <a class="src" href="{e(f["url"])}">{e(f["src"])}</a></p></div></li>''')
    return "\n".join(out)


GROUPS = [
    ("Secretaries of State", lambda s: s["group"].startswith("Secretaries") and "Secretary of State" in s["role"]),
    ("Science ministers", lambda s: s["group"].startswith("Secretaries") and "Secretary of State" not in s["role"]),
    ("Government Chief Scientific Advisers", lambda s: s["group"].startswith("Government Chief")),
    ("UKRI, ARIA and the Royal Society", lambda s: s["group"].startswith(("UK Research", "Advanced Research", "Royal Society"))),
    ("Single-subject sessions", lambda s: s["group"].startswith("Single")),
]
DEPT = {
    "Secretary of State for Science, Innovation and Technology": "Science, Innovation and Technology",
    "Secretary of State for Energy Security and Net Zero": "Energy Security and Net Zero",
    "Secretary of State for Business, Energy and Industrial Strategy": "Business, Energy and Industrial Strategy",
}
ORG = {"Advanced Research and Invention Agency (ARIA)": "ARIA", "UK Research and Innovation (UKRI)": "UKRI", "Royal Society": "Royal Society"}


def sessions_html(data):
    out = []
    for name, test in GROUPS:
        items = [s for s in data["sessions"] if test(s)]
        if not items:
            continue
        lis = []
        for s in sorted(items, key=lambda s: s["d"]):
            if name == "Single-subject sessions":
                main, sub = s["topic"], s["with"]
            elif name == "Secretaries of State":
                main, sub = s["who"], DEPT.get(s["role"], s["role"])
            elif name.startswith("UKRI"):
                main, sub = s["who"], f'{s["role"]}, {ORG.get(s["group"], s["group"])}'
            elif name.startswith("Government Chief"):
                main, sub = s["who"], "Government Chief Scientific Adviser"
            else:
                main, sub = s["who"], s["role"]
            link = f'<a href="{e(s["url"])}">{e(main)}</a>' if s["url"] else e(main)
            lis.append(f'<li><span class="d">{month(s["d"])}</span>{link}<span class="sub">{e(sub)}</span></li>')
        out.append(f'<div class="grp"><h3>{e(name)}</h3><ul>{"".join(lis)}</ul></div>')
    return "\n".join(out)


def letters_html(data):
    rows = []
    for l in reversed(data["letters"]):
        to = l["to"]
        reply = ""
        if l["reply"]:
            who = l["reply"]["from"]
            reply = f'<a href="{e(l["reply"]["url"])}">{long_date(l["reply"]["d"])}</a>' + (f', {e(who)}' if who else "")
        extra = f'<a class="viz" href="{e(l["viz"])}">Visualise the letter</a>' if l["viz"] else ""
        asks = f'<span class="n">{len(l["asks"])} asks</span>' if l["asks"] else ""
        rows.append(f'<tr><td class="d">{long_date(l["date"])}</td><td><a href="{e(l["url"])}">{e(l["short"])}</a>{asks}<span class="to">To {e(to)}</span></td><td class="reply">{reply or "No published reply"}</td><td class="x">{extra}</td></tr>')
    return "\n".join(rows)


def quotes_html(cv):
    out = []
    for q in cv["quotes"]:
        y, m, d = q["date"].split("-")
        before = f'<span class="ctx">{e(q["before"])}</span> ' if q.get("before") else ""
        after = f' <span class="ctx">{e(q["after"])}</span>' if q.get("after") else ""
        role = f', {e(q["role"])}' if q.get("role") else ""
        out.append(f'''<figure class="qt"><blockquote>{before}<q>{e(q["text"])}</q>{after}</blockquote>
<figcaption><b>{e(q["who"])}</b> <span>{e(q["party"])}{role}</span> <a href="{e(q["url"])}">{e(q["debate"])} debate, {long_date(q["date"])}</a></figcaption></figure>''')
    return "\n".join(out)


# ---------- the CV, annotated ----------

CV_ALT = {
    1: "Page 1 of my CV: the mission statement, and the start of my work as policy analyst to the "
       "House of Lords Science and Technology Committee.",
    2: "Page 2 of my CV: the rest of the policy analyst role, my POST fellowship, science writing and "
       "a start-up internship.",
    3: "Page 3 of my CV: research projects, the Foundation Future Leaders programme, education and "
       "other activities.",
}


def check_cv(cv):
    errs = []
    pages = cv.get("cv_pages") or {}
    files = pages.get("files") or []
    for f in files:
        if not os.path.exists(os.path.join(HERE, "cv", f)):
            errs.append(f"no cv/{f}")
    seen = set()
    for z in cv.get("zones", []):
        if z["id"] in seen:
            errs.append(f"zone {z['id']!r} appears twice")
        seen.add(z["id"])
        for a in z["at"]:
            if not 1 <= a["p"] <= len(files) or not a["y0"] < a["y1"]:
                errs.append(f"zone {z['id']!r}: bad position {a}")
    for t in (cv.get("threads") or {}).get("rows", []):
        for side in ("then", "now"):
            if not t.get(side):
                errs.append(f"through-line {t.get('title')!r} has no {side!r} items")
    return errs


def _geom(pages, p, y0, y1, x0=None, x1=None):
    """Percentages of the page picture for a box given in PDF points on the original page."""
    cl, ct, cr, cb = pages["crop"]
    cut0, cut1 = pages["cut"]
    gx0, gx1 = pages["x"]

    def y(v):
        if p == 1 and v >= cut1:
            v -= cut1 - cut0
        elif p == 1 and v > cut0:
            v = cut0
        return (v - ct) / (cb - ct) * 100

    def x(v):
        return (v - cl) / (cr - cl) * 100

    a, b = x(gx0 if x0 is None else x0), x(gx1 if x1 is None else x1)
    top, bot = y(y0), y(y1)
    return f"left:{a:.2f}%;top:{top:.2f}%;width:{b - a:.2f}%;height:{bot - top:.2f}%"


def cv_html(cv):
    pages = cv["cv_pages"]
    zones = cv["zones"]
    n = len(zones)
    sheets = []
    for pi, f in enumerate(pages["files"], 1):
        parts, k = [], 0
        for i, z in enumerate(zones):
            for a in z["at"]:
                if a["p"] != pi:
                    continue
                parts.append(f'<button type="button" class="zn" data-z="{e(z["id"])}" tabindex="-1" style="{_geom(pages, pi, a["y0"], a["y1"])};--k:{k}" '
                             f'aria-controls="cvnotes" aria-label="Note {i + 1} of {n}: {e(z["title"])}"><i></i></button>')
                k += 1
        for l in cv.get("cv_links", []):
            if l["p"] == pi:
                parts.append(f'<a class="cvl" href="{e(l["href"])}" tabindex="-1" style="{_geom(pages, pi, l["y0"], l["y1"], l["x0"], l["x1"])}" '
                             f'title="{e(l["label"])}"><span class="vh">{e(l["label"])}</span></a>')
        sheets.append(f'''<figure class="sheet" id="cv-p{pi}"><img src="{e(f)}" width="1300" height="1750" alt="{e(CV_ALT.get(pi, f"Page {pi} of my CV"))}" loading="{'eager' if pi == 1 else 'lazy'}" decoding="async">
{"".join(parts)}<figcaption>Page {pi} of {len(pages["files"])}</figcaption></figure>''')
    notes = []
    for i, z in enumerate(zones):
        ps = sorted({a["p"] for a in z["at"]})
        pg = f"page {ps[0]}" if len(ps) == 1 else "pages " + ", ".join(map(str, ps[:-1])) + f" and {ps[-1]}"
        links = "".join(f'<a class="pill" href="{e(h)}">{e(t)}</a>' for t, h in z.get("links", []))
        notes.append(f'''<article class="note" id="n-{e(z["id"])}" data-z="{e(z["id"])}">
<p class="nn">Note {i + 1} of {n}, {pg}</p><h3>{e(z["title"])}</h3><div class="nb">{z["body"]}</div>{f'<p class="nl">{links}</p>' if links else ""}</article>''')
    return "\n".join(sheets), "\n".join(notes)


# ---------- visualise the reports: the tracker's cards, then a row of the rest (this page only) ----------

def shelf_html(cv, data, doms):
    tiles, featured = "", set()
    try:
        sys.path.insert(0, HERE)
        import st_build  # noqa: E402  (the tracker's builder; importing it does nothing by itself)
        cards = st_build.report_cards()
        cards = [x for x in cards if x[3]] + [x for x in cards if not x[3]]
        if cards:
            tiles = '<ul class="shelf">' + "".join(x[2] for x in cards) + "</ul>"
            featured = {x[1] for x in cards}
    except Exception as ex:  # the page still works without the cards
        print(f"cv: no report cards ({ex})", file=sys.stderr)
    chips = [f'<a class="chip" href="{e(r["deck"])}"><i style="--c:{doms[r["domain"]]["color"]}"></i>{e(r["short"])}</a>'
             for r in data["reports"] if r["id"] not in featured]
    seen, lchips = set(), []
    for l in data["letters"]:
        if l["viz"] and l["viz"] not in seen:
            seen.add(l["viz"])
            name = l["short"].replace(" (follow-up)", "")
            if l["viz"].rstrip("/").endswith("science-visas"):
                name = "Science visas"
            lchips.append(f'<a class="chip" href="{e(l["viz"])}"><i style="--c:{doms[l["domain"]]["color"]}"></i>{e(name)}</a>')
    rows = []
    if chips:
        rows.append(f'<p><span class="lbl">{"More reports" if tiles else "The reports"}</span>{"".join(chips)}</p>')
    if lchips:
        rows.append(f'<p><span class="lbl">The letters</span>{"".join(lchips)}</p>')
    return tiles, "\n".join(rows)


# ---------- what followed: the featured case ----------

def feature_html(cv, data):
    f = cv.get("feature")
    if not f:
        return ""
    rep = next((r for r in data["reports"] if r["id"] == f["from"]), None)
    if not rep:
        return ""
    motif, col = "", {"bg": "#0F2A26", "fg": "#EAF2EF", "mute": "#95AEA8", "hi": "#FF4155", "link": "#FF5A6B"}
    try:
        import st_build
        raw = load(os.path.join(HERE, "reports", f["from"] + ".json"))
        col = {**st_build.CARD_DEFAULT, **(raw.get("card") or {})}
        svg = st_build.MOTIFS.get(col["motif"], st_build.motif_bars)(raw["recs"], col)
        motif = f'<svg class="fmotif" viewBox="0 0 480 212" preserveAspectRatio="xMidYMid slice" aria-hidden="true" focusable="false">{svg}</svg>'
    except Exception as ex:
        print(f"cv: no motif for the featured report ({ex})", file=sys.stderr)
    steps = "".join(f'<li><p class="fw">{e(s["when"])}</p><p>{s["what"]} <a class="src" href="{e(s["url"])}">{e(s["src"])}</a></p></li>'
                    for s in f["steps"])
    return f'''<article class="feat" style="--fb:{e(col["bg"])};--ff:{e(col["fg"])};--fm:{e(col["mute"])};--fh:{e(col.get("link", col["hi"]))}">
<div class="fin"><div class="fh">{motif}<p class="fp">{e(rep["paper"])}, {month(rep["date"])}</p><h3>{e(f["title"])}</h3><p>{e(f["intro"])}</p>
<p class="fx"><a class="pill" href="{e(rep["deck"])}">Visualise the report</a><a class="pill ghost" href="{e(rep["explore"])}#r=33">Explore the recommendations</a></p></div>
<ol class="fs">{steps}</ol></div></article>'''


# ---------- same questions explored in different contexts ----------

def threads_html(cv, page=""):
    """The through-lines. 'page' goes in front of the links to transcripts: the PDF needs the whole address."""
    t = cv.get("threads") or {}

    def items(xs):
        out = []
        for title, when, url, *more in xs:  # more: a small button after the date, as [words, address]
            name = f'<a href="{e(url)}">{e(title)}</a>' if url else f"<b>{e(title)}</b>"
            button = "".join(f'&ensp;<a class="mini" href="{e(to)}">{e(words)}</a>' for words, to in more)
            out.append(f'<li>{name}<span>{e(when)}{button}</span></li>')
        return "".join(out)

    def said(qs):  # quotes from the podcast, each with its date and its place in the transcript (cv2_build.py)
        if not qs:
            return ""
        figs = "".join(
            f'<figure class="tq"><p class="on">{e(q["on"])}</p><blockquote><q>{e(q["text"].translate(INNER))}</q></blockquote>'
            f'<figcaption><b>{long_date(q["date"])}</b> <a href="{e(page + q["href"])}">Read it in the transcript<span class="vh">: {e(q["on"][:1].lower() + q["on"][1:])}</span></a></figcaption></figure>'
            for q in qs["items"])
        return f'\n<div class="tqs"><h4>{e(qs["label"])}</h4>{figs}</div>'

    rows = []
    for r in t.get("rows", []):
        rows.append(f'''<div class="trow"><h3>{e(r["title"])}</h3>
<div class="tthen"><h4 class="tl-lbl">Then</h4><ul>{items(r["then"])}</ul></div>{said(r.get("quotes"))}<span class="tx" aria-hidden="true"></span>
<div class="tnow"><h4 class="tl-lbl">Now</h4><ul>{items(r["now"])}</ul></div></div>''')
    return e(t.get("intro", "")), "\n".join(rows)


# ---------- the one-slide summary ("Start here"), in the page and on the PDF's first page ----------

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
    fol = "\n".join(f'<li><span class="y">{e(f["year"])}</span><a href="{e(f["url"])}">{e(f["short"])}</a></li>'
                    for f in cv["followed"])
    sos = list(dict.fromkeys(x["who"].replace(" MP", "") for x in sorted(data["sessions"], key=lambda x: x["d"], reverse=True)
                             if (x.get("role") or "").startswith("Secretary of State")))
    names = ", ".join(sos[:-1]) + " and " + sos[-1] if len(sos) > 1 else "".join(sos)
    q = next((q for q in cv["quotes"] if q["who"] == cv.get("summary_quote", "Baroness Northover")), cv["quotes"][0])
    deb = q["debate"][:1].lower() + q["debate"][1:]
    quote = (f'<blockquote class="sm-q"><q>{e(q["text"])}</q></blockquote>'
             f'<p class="sm-cite"><a href="{e(q["url"])}">{e(q["who"])}, in the Lords debate on {e(deb)}, {month(q["date"])}</a></p>')
    for k, v in {"<!--SM-REPORTS-->": reps, "<!--SM-FOLLOWED-->": fol, "<!--SM-SOS-->": e(names), "<!--SM-QUOTE-->": quote,
                 "{{sos_w}}": NUM.get(len(sos), str(len(sos))), "__ROOT__": root, "__PAGE__": page}.items():
        s = s.replace(k, v)
    return s


# ---------- the PDF edition: the reports as one table ----------

def print_reports(data, doms):
    rows = []
    for r in data["reports"]:
        n, nrec = len(r["recs"]), sum(1 for q in r["recs"] if q[1] == "r")
        if r["gr"] and r["gr"]["d"]:
            gd = long_date(r["gr"]["d"]) if len(r["gr"]["d"]) == 10 else month(r["gr"]["d"])
            gr = f'<a href="{e(r["gr"]["url"])}">{gd}</a>'
        else:
            gr = f'due {long_date(r["gr_due"])}' if r.get("gr_due") else "awaited"
        dd = r.get("debate")
        if dd and not dd.get("scheduled"):
            deb = f'<a href="{e(dd["url"])}">{long_date(dd["d"])}</a>' if dd.get("url") else long_date(dd["d"])
        elif dd:
            deb = f'scheduled for {long_date(dd["d"])}'
        else:
            deb = "to come"
        lead = (e(r["headline_lead"]) + " ") if r["headline_lead"] else ""
        rows.append(f'''<tr style="--c:{doms[r["domain"]]["color"]}">
<td class="pp"><b>{e(r["paper"]).replace("HL Paper ", "HL&nbsp;Paper&nbsp;")}</b><span>{month(r["date"])}</span></td>
<td class="tt"><a href="{e(r["deck"])}">{e(r["title"])}</a><span class="hd">{lead}<q>{e(r["headline"])}</q></span></td>
<td class="nm"><b>{n}</b> conclusions and recommendations, <b>{nrec}</b> of them recommendations<br><b>{r["oral"]}</b> oral sessions, <b>{r["written"]}</b> written submissions</td>
<td class="fu">Response {gr}<br>Lords debate {deb}</td></tr>''')
    return "\n".join(rows)


def mission_html(cv):
    return "\n".join(f"<p>{p}</p>" for p in cv.get("mission", []))


def check_pdf(path):
    """A printed PDF is usable if it is a PDF of a few pages and a reasonable size."""
    try:
        with open(path, "rb") as f:
            b = f.read()
    except OSError as ex:
        return [f"no PDF ({ex})"]
    pages = len(re.findall(rb"/Type\s*/Page(?!s)", b))
    errs = []
    if not b.startswith(b"%PDF"):
        errs.append("not a PDF")
    if not 3 <= pages <= 20:
        errs.append(f"{pages} pages")
    if len(b) < 40_000:
        errs.append(f"only {len(b):,} bytes")
    return errs


def fill(page, fills, extra=()):
    for k, v in fills.items():
        page = page.replace(k, v)
    left = re.findall(r"\{\{\w+\}\}|__[A-Z]+__|<!--[A-Z]+-->|<!--SM-[A-Z]+-->|/\*__[A-Z]+__\*/", page)
    return page, sorted(set(left))


def build(out):
    cv = load(SRC)
    data, errs = gather(cv)
    errs += check_cv(cv)
    if errs:
        return None, errs
    doms = {d["id"]: d for d in cv["domains"]}
    with open(TEMPLATE, encoding="utf-8") as f:
        page = f.read()
    t = data["totals"]
    sheets, notes = cv_html(cv)
    nviz = len({l["viz"] for l in data["letters"] if l["viz"]})  # letter presentations (one covers three visa letters)
    tiles, chips = shelf_html(cv, data, doms)
    th_intro, th_rows = threads_html(cv)
    with open(RECORD_JS, encoding="utf-8") as f:
        record_js = f.read()
    page_url = f"{SITE_URL}/{PATH}/"
    shared = {
        "<!--FEATURE-->": feature_html(cv, data), "<!--THREADSINTRO-->": th_intro, "<!--THREADS-->": th_rows,
        "<!--FOLLOWED-->": followed(cv, data, doms), "<!--SESSIONS-->": sessions_html(data),
        "<!--LETTERS-->": letters_html(data), "<!--QUOTES-->": quotes_html(cv), "<!--MISSION-->": mission_html(cv),
        "/*__RECORDJS__*/": record_js,
    }
    words = {"{{zones}}": str(len(cv["zones"])),
             "{{followed_more}}": NUM.get(len(cv["followed"]), str(len(cv["followed"]))).capitalize(),
             "{{vizletters_w}}": NUM.get(nviz, str(nviz)), "{{vizletters_W}}": NUM.get(nviz, str(nviz)).capitalize(),
             "__DATA__": json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/"),
             "__URL__": page_url, "__SHORTURL__": short_url(page_url), "__OG__": f"{page_url}og.png", "__PDF__": PDF_NAME}
    for k, v in t.items():
        words["{{" + k + "}}"] = f"{v:,}"
        words["{{" + k + "_w}}"] = NUM.get(v, f"{v:,}")
    # the page: links are relative to its own address
    fills = {"<!--SUMMARY-->": summary_html(cv, data, doms, "../", ""),
             "<!--SHEETS-->": sheets, "<!--NOTES-->": notes, "<!--TILES-->": tiles, "<!--CHIPS-->": chips,
             "<!--REGISTER-->": register(data, doms), **shared,
             "__FONTS__": "../recommendations/fonts/", "__ROOT__": "../", **words}
    with open(TEMPLATE, encoding="utf-8") as f:
        page, left = fill(f.read(), fills)
    if left:
        return None, [f"unfilled placeholders in the template: {left}"]
    # the print edition, at print/ below the page: every link made absolute, for the PDF
    pfills = {"<!--SUMMARY-->": summary_html(cv, data, doms, f"{SITE_URL}/", page_url),
              "<!--PREPORTS-->": print_reports(data, doms), **shared,
              "__FONTS__": "../../recommendations/fonts/", "__ROOT__": f"{SITE_URL}/", **words}
    with open(PRINT_TEMPLATE, encoding="utf-8") as f:
        pr, left = fill(f.read(), pfills)
    if left:
        return None, [f"unfilled placeholders in the print template: {left}"]
    pr = pr.replace('href="../', f'href="{SITE_URL}/').replace('href="#', f'href="{page_url}#')
    if out:
        os.makedirs(os.path.join(out, "print"), exist_ok=True)
        with open(os.path.join(out, "index.html"), "w", encoding="utf-8") as f:
            f.write(page)
        with open(os.path.join(out, "print", "index.html"), "w", encoding="utf-8") as f:
            f.write(pr)
        if os.path.exists(OG):
            shutil.copy(OG, os.path.join(out, "og.png"))
        if os.path.exists(PDF):
            shutil.copy(PDF, os.path.join(out, PDF_NAME))
        for f in cv["cv_pages"]["files"]:
            shutil.copy(os.path.join(HERE, "cv", f), os.path.join(out, f))
    return t, []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default=f"site/{PATH}")
    ap.add_argument("--check", action="store_true", help="validate only, write nothing")
    ap.add_argument("--check-pdf", metavar="PDF", help="check a PDF printed from print/ and stop")
    a = ap.parse_args()
    if a.check_pdf:
        errs = check_pdf(a.check_pdf)
        if errs:
            sys.exit(f"cv: the printed PDF is not usable: {'; '.join(errs)}")
        print(f"cv: the printed PDF looks right ({os.path.getsize(a.check_pdf):,} bytes)")
        return
    totals, errs = build(None if a.check else a.out)
    if errs:
        for x in errs:
            print(f"cv: {x}", file=sys.stderr)
        sys.exit("cv: nothing written.")
    print(f"cv: {'valid' if a.check else 'wrote ' + os.path.join(a.out, 'index.html')}: "
          f"{totals['reports']} reports, {totals['cr']} conclusions and recommendations, "
          f"{totals['letters']} letters with {totals['asks']} asks, {totals['sessions']} one-off sessions")


if __name__ == "__main__":
    main()
