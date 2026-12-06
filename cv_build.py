#!/usr/bin/env python3
"""Build Thomas Hornigold's unlisted career page: <out>/index.html and <out>/og.png.

    python cv_build.py --out site/thomas-hornigold
    python cv_build.py --check          # validate only, write nothing

UNLISTED. No page on the site links here, and the page asks search engines not to
index it, but its address is public and so is this repository.

The words of the page are in cv_template.html. Its figures and lists are built here from
the same data as the rest of the site, so they stay in step with it:

  cv/thomas-hornigold.json   what only this page needs: each report's evidence counts,
                             debate and coverage, the follow-up items, the Hansard quotes
  reports/<slug>.json        each report's conclusions and recommendations (the dots)
  letters/<deck>.json        the asks in each letter (the rings)
  st_letters_sessions.json   the committee's letters and one-off evidence sessions; anything
                             dated before the JSON's "from" is left out

The shared typefaces come from /recommendations/fonts/ (written by recs_build.py).
Standard library only.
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
SITE_URL = os.environ.get("SITE_URL", "https://lords-inquiries.github.io").rstrip("/")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August",
          "September", "October", "November", "December"]
WORDS = {1: "once", 2: "twice", 3: "three times", 4: "four times", 5: "five times", 6: "six times"}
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


def times(n):
    return WORDS.get(n, f"{n} times")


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
    data = {"from": start, "until": cv["until"], "now": cv["now"], "domains": cv["domains"], "reports": reports,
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
                link = f'<a href="{e(dd["url"])}">{long_date(dd["d"])}</a>' if dd.get("url") else long_date(dd["d"])
                thanks = f'; I was thanked by name {times(dd["mentions"])}' if dd["mentions"] else ""
                steps.append(f'<li><b>Lords debate</b> {link}{thanks}</li>')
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
<p class="links"><a href="{e(r["deck"])}">The report in brief</a><a href="{e(r["explore"])}">Explore all {len(r["recs"])}</a>{f'<a href="{e(r["pdf"])}">The report (PDF)</a>' if r.get("pdf") else ""}</p></div>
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
        extra = f'<a class="viz" href="{e(l["viz"])}">The letter in brief</a>' if l["viz"] else ""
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


def build(out):
    cv = load(SRC)
    data, errs = gather(cv)
    if errs:
        return None, errs
    doms = {d["id"]: d for d in cv["domains"]}
    with open(TEMPLATE, encoding="utf-8") as f:
        page = f.read()
    t = data["totals"]
    fills = {
        "__FONTS__": "../recommendations/fonts/", "__ROOT__": "../",
        "__URL__": f"{SITE_URL}/thomas-hornigold/", "__OG__": f"{SITE_URL}/thomas-hornigold/og.png",
        "<!--REGISTER-->": register(data, doms), "<!--FOLLOWED-->": followed(cv, data, doms),
        "<!--SESSIONS-->": sessions_html(data), "<!--LETTERS-->": letters_html(data),
        "<!--QUOTES-->": quotes_html(cv),
        "__DATA__": json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/"),
    }
    for k, v in t.items():
        fills["{{" + k + "}}"] = f"{v:,}"
        fills["{{" + k + "_w}}"] = NUM.get(v, f"{v:,}")
    for k, v in fills.items():
        page = page.replace(k, v)
    left = re.findall(r"\{\{\w+\}\}|__[A-Z]+__|<!--[A-Z]+-->", page)
    if left:
        return None, [f"unfilled placeholders in the template: {sorted(set(left))}"]
    if out:
        os.makedirs(out, exist_ok=True)
        with open(os.path.join(out, "index.html"), "w", encoding="utf-8") as f:
            f.write(page)
        if os.path.exists(OG):
            shutil.copy(OG, os.path.join(out, "og.png"))
    return t, []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="site/thomas-hornigold")
    ap.add_argument("--check", action="store_true", help="validate only, write nothing")
    a = ap.parse_args()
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
