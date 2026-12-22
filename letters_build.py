#!/usr/bin/env python3
"""Build short slide presentations of the committee's policy letters.

Each letters/<slug>.json holds one letter: what the committee heard, what its
letter asked, and how the Government's reply answered (see the file's _about).
A letter closer to a report (letters/people-and-skills.json) can also set
"heard_cols" (witnesses grouped by theme), "recs" (the numbered recommendations,
printed as the letter prints them, each ask lettered), and "since" (closing
slides on what the Government has announced since the reply). A letter that
quotes no witnesses (letters/nature-based-solutions-at-cop26.json) sets
"heard": false and leaves out "session" and "witnesses": it then has no
"What the committee heard" slide.
For each letter this writes, using letter_template.html:

    <out>/<slug>/index.html   the slides
    <out>/<slug>/og.png       link-preview image, from letters/<slug>.og.png

The slides use the shared typefaces that recs_build.py puts in
<site>/recommendations/fonts/. Set SITE_URL for absolute links in link previews.

Usage:
    python letters_build.py --out site/letters
    python letters_build.py --check      # validate the JSON files only

Standard library only.
"""
import argparse
import datetime as dt
import glob
import html
import json
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SITE_URL = (os.environ.get("SITE_URL") or "https://lords-inquiries.github.io/").rstrip("/") + "/"
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
STATUSES = ("answered", "partly", "later", "none")
e = html.escape


def md(s):
    """Escape, then set the letter's own bold type (**like this**) in bold."""
    s = re.sub(r"\*\*(.+?)\*\*", r'<strong class="hl">\1</strong>', e(s or ""))
    return re.sub(r"(\d+–\d+)", r'<span style="white-space:nowrap">\1</span>', s)  # keep ranges like 11–16 on one line


WORDS = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split()


def num(n, cap=False):
    w = WORDS[n] if 0 <= n < len(WORDS) else str(n)
    return w[0].upper() + w[1:] if cap else w


def fmt(d):
    return f"{int(d[8:10])} {dt.date(int(d[:4]), int(d[5:7]), 1).strftime('%B')} {d[:4]}"


def validate(d):
    errs = []
    corr = bool(d.get("docs"))
    heard = d.get("heard", True) is not False
    for k in ("slug", "title", "sub", "description") + (() if corr else ("letter", "reply")) + (("session", "witnesses") if heard else ()) + ("concerns", "themes", "questions", "statuses"):
        if not d.get(k):
            errs.append(f"missing {k}")
    if errs:
        return errs
    for side in (() if corr else ("letter", "reply")):
        # a reply from a department rather than a named minister may leave out from_role
        need = ("from", "to", "dated", "url") if side == "letter" else ("from", "dated", "url") + (() if d["reply"].get("department") else ("from_role",))
        for k in need:
            if not d[side].get(k):
                errs.append(f"{side} needs {k}")
        for k in ("dated", "published"):
            if d[side].get(k) and not DATE.match(d[side][k]):
                errs.append(f"{side}.{k} is not YYYY-MM-DD")
    if [s["id"] for s in d["statuses"]] != list(STATUSES):
        errs.append(f"statuses must be {STATUSES}, in that order")
    nums = [q["n"] for q in d["questions"]]
    if nums != list(range(1, len(nums) + 1)):
        errs.append("questions must be numbered 1, 2, 3 … in order")
    themes = {t["id"]: t for t in d["themes"]}
    for t in d["themes"]:
        if not t.get("evidence"):
            errs.append(f"theme {t['id']!r} needs evidence for its slide")
    for q in d["questions"]:
        if q.get("status") not in STATUSES:
            errs.append(f"question {q['n']}: status {q.get('status')!r}")
        if q.get("theme") not in themes or q["n"] not in themes[q["theme"]]["questions"]:
            errs.append(f"question {q['n']}: its theme must list it")
        if not (q.get("q") and q.get("reply") and q.get("short")):
            errs.append(f"question {q['n']} needs q, short and reply")
    labels = [label(q) for q in d["questions"]]
    if len(set(labels)) != len(labels):
        errs.append("question labels must be unique")
    listed = sorted(n for t in d["themes"] for n in t["questions"])
    if listed != nums:
        errs.append("every question must belong to exactly one theme")
    errs += validate_recs(d) + validate_since(d) + (validate_docs(d) if corr else [])
    if d.get("heard_cols"):
        for w in d["witnesses"]:
            if not 1 <= w.get("col", 0) <= len(d["heard_cols"]):
                errs.append(f"witness {w.get('name')!r}: col must pick one of the {len(d['heard_cols'])} heard_cols")
    for u in re.findall(r'"url": "([^"]*)"', json.dumps(d)):
        if not u.startswith("https://"):
            errs.append(f"link is not https: {u}")
    return errs


MONTH = re.compile(r"^\d{4}-\d{2}(-\d{2})?$")
DIRS = ("for", "against", "committee", "reply")


def validate_docs(d):
    """A correspondence: several letters and the Government's replies ("docs"), each ask tied to the letter that made it
    and answered by the reply that names that letter."""
    errs, D = [], {}
    for x in d["docs"]:
        i = x.get("id")
        if i in D:
            errs.append(f"doc {i!r} is listed twice")
        D[i] = x
        if x.get("kind") not in ("letter", "reply"):
            errs.append(f"doc {i!r}: kind must be letter or reply")
        if not DATE.match(x.get("d", "")) or (x.get("published") and not DATE.match(x["published"])):
            errs.append(f"doc {i!r}: d and published must be YYYY-MM-DD")
        for k in ("from", "url", "label", "tag") + (("to",) if x.get("kind") == "letter" else ("answers",)):
            if not x.get(k):
                errs.append(f"doc {i!r} needs {k}")
    letters = {i for i, x in D.items() if x.get("kind") == "letter"}
    for x in D.values():
        if x.get("kind") == "reply" and any(a not in letters for a in x.get("answers") or []):
            errs.append(f"doc {x.get('id')!r}: answers must name letters")
    for q in d["questions"]:
        if q.get("letter") not in letters:
            errs.append(f"question {q['n']}: letter must name one of the letters")
        elif not answered_by(d, q["letter"]):
            errs.append(f"question {q['n']}: no reply answers its letter")
    Q = {q["n"]: q for q in d["questions"]}
    for r in d.get("recs") or []:
        if r.get("letter") not in letters:
            errs.append(f"rec {r['n']}: letter must name one of the letters")
        for p in r.get("parts") or []:
            if "q" in p and p["q"] in Q and Q[p["q"]].get("letter") != r.get("letter"):
                errs.append(f"rec {r['n']}: question {p['q']} comes from another letter")
    return errs


def doc(d, i):
    return next(x for x in d["docs"] if x["id"] == i)


def answered_by(d, letter_id):
    """The reply that answers a letter in a correspondence."""
    return next((x for x in d["docs"] if x["kind"] == "reply" and letter_id in x["answers"]), None)


def validate_recs(d):
    """A letter of recommendations can group its questions ("asks") into the numbered recommendations the
    reply answers, each read as the letter reads: its own words, with the asks lettered in place."""
    if not d.get("recs"):
        return []
    errs, Q, seen = [], {q["n"]: q for q in d["questions"]}, []
    if [r["n"] for r in d["recs"]] != list(range(1, len(d["recs"]) + 1)):
        errs.append("recs must be numbered 1, 2, 3 … in order")
    for r in d["recs"]:
        if not (r.get("short") and r.get("parts")):
            errs.append(f"rec {r['n']} needs short and parts")
            continue
        for p in r["parts"]:
            if "q" in p:
                q = Q.get(p["q"])
                if not q or q.get("rec") != r["n"] or q.get("theme") != r.get("theme"):
                    errs.append(f"rec {r['n']}: question {p['q']} must exist and give rec {r['n']} and theme {r.get('theme')!r}")
                seen.append(p["q"])
            elif not p.get("t"):
                errs.append(f"rec {r['n']}: each part needs t (the letter's words) or q (a question number)")
    if sorted(seen) != sorted(Q):
        errs.append("every question must appear exactly once in the recs' parts")
    return errs


def validate_since(d):
    """Optional closing slides on what the Government has announced since the reply."""
    S = d.get("since")
    if not S:
        return []
    errs = []
    lanes = {l["id"] for l in S.get("lanes") or []}
    known = {label(q) for q in d["questions"]} | {str(r["n"]) for r in d.get("recs") or []}
    for i, ev in enumerate(S.get("events") or [], 1):
        where = f"since event {i} ({ev.get('title')!r})"
        if not MONTH.match(ev.get("d", "")):
            errs.append(f"{where}: d is not YYYY-MM-DD or YYYY-MM")
        if ev.get("lane") not in lanes:
            errs.append(f"{where}: lane {ev.get('lane')!r} is not one of the lanes")
        if ev.get("dir") not in DIRS:
            errs.append(f"{where}: dir must be one of {DIRS}")
        if not (ev.get("title") and ev.get("text") and ev.get("url") and ev.get("src")):
            errs.append(f"{where}: needs title, text, url and src")
        for x in ev.get("r") or []:
            if x not in known:
                errs.append(f"{where}: {x!r} is not a question label or recommendation number")
    for a in S.get("areas") or []:
        if a.get("lane") not in lanes or not (a.get("title") and a.get("lede")):
            errs.append(f"since area {a.get('title')!r}: needs a known lane, a title and a lede")
    if not S.get("events"):
        errs.append("since needs events")
    return errs


# ---------- slides ----------

def asks(d):
    """How the letter's asks are named. Defaults suit a letter of questions; a letter of recommendations sets "asks" in its JSON."""
    n = len(d["questions"])
    a = {"noun": "question", "plural": "questions", "heading": "It asked the Government",
         "score_title": f"How the reply answered the letter’s {n} questions",
         "note": "The letter does not number its questions; we number them in the order it asks them.",
         "cover": f"The letter’s <b>{n} questions</b> to the Government, numbered here in the order it asks them."}
    a.update(d.get("asks") or {})
    return a


def label(q):
    return str(q.get("label") or q["n"])


def ask_html(q):
    return f'<span style="font-style:normal">{md(q["q"])}</span>' if q.get("roman") else md(q["q"])


def thread(d):
    """The cover's picture of a correspondence: each letter and reply as a small sheet, in date order down a line,
    the replies set in from the letters they answer, and each letter's asks as gold marks, written in."""
    items, k = [], 0
    for x in sorted(d["docs"], key=lambda x: x["d"]):
        n = sum(1 for q in d["questions"] if q.get("letter") == x["id"])
        marks = "".join(f'<i style="--d:{k + j}"></i>' for j in range(n))
        k += n
        what = ("Letter" if x["kind"] == "letter" else "Reply")
        count = f'<span class="thn"><span class="thm" aria-hidden="true">{marks}</span>{n} {asks(d)["noun"] + "s" if n != 1 else asks(d)["noun"]}{e(x.get("asks_note", ""))}</span>' if n else ""
        items.append(f'<li class="th {x["kind"]}"><span class="thh"><b>{what}</b><span>{fmt(x["d"])}</span></span>'
                     f'<span class="thw">{e(x.get("cover") or (("To " + x["to"]) if x["kind"] == "letter" else ("From " + x["from"])))}</span>{count}</li>')
    return (f'<figure class="thread-wrap"><ol class="thread" aria-label="The letters and replies, in date order">{"".join(items)}</ol>'
            f'<figcaption class="qcount">{asks(d)["cover"]}</figcaption></figure>')


def page(d):
    """The cover's picture of the letter: notepaper, the areas it covers and its numbered questions."""
    if d.get("docs"):
        return thread(d)
    rnd = [0.62, 0.9, 0.74, 0.83, 0.68, 0.95, 0.78, 0.71, 0.88, 0.66, 0.92, 0.75, 0.84, 0.7, 0.8, 0.86]
    Q = {q["n"]: q for q in d["questions"]}
    rows, k, line = [], 0, 0
    R = d.get("recs")
    for t in d["themes"]:
        if t.get("cover_title", True) is not False:
            rows.append(f'<p class="ar">{e(t.get("cover_title") or t["title"])}</p><i style="width:94%"></i><i style="width:{int(60 + 30 * rnd[k % 16])}%"></i>')
        k += 1
        # one block of lines per numbered recommendation if the letter has them, else one per question
        items = ([(str(r["n"]), r["n"], " ".join(p.get("t") or Q[p["q"]]["q"] for p in r["parts"]), 420) for r in R if r["theme"] == t["id"]] if R
                 else [(label(Q[n]), n, Q[n]["q"], d.get("cover_line_chars", 150)) for n in t["questions"]])
        for lab, seed, text, per in items:
            lines = max(1, -(-len(text.replace("**", "")) // per))
            for j in range(lines):
                w = 90 if j < lines - 1 else int(40 + 50 * rnd[(seed * 3 + j) % 16])
                rows.append(f'<span class="qb"><em>{lab if j == 0 else ""}</em><i style="width:{w}%;--d:{line}"></i></span>')
                line += 1
    L = d["letter"]
    return (f'<figure class="page-wrap"><div class="page" aria-hidden="true">'
            f'<div class="lh"><span>Science and Technology Committee</span><small>House of Lords</small></div>'
            f'<p class="to">{e(L["to"])}</p><p class="dt">{fmt(L["dated"])}</p>'
            f'{"".join(rows)}<p class="sig">{e(L["from"])}, {e(L["from_role"])}</p><p class="ar">{e(d.get("annex") or "Annex: evidence summary")}</p><i style="width:94%"></i><i style="width:72%"></i></div>'
            f'<figcaption class="qcount">{asks(d)["cover"]}</figcaption></figure>')


CARD = {"bg": "#121B2E", "fg": "#EDF1F7", "mute": "#A8B2C4", "red": "#E5677A", "gold": "#E2B84E", "teal": "#45C29E", "ink": "#121B2E"}


def drawing(d):
    """A small drawing of a letter for its card in the gallery: the sheet, with a dark line for each area and a
    gold one for each thing it asks; for a correspondence, the letters (red) and the replies (teal, set in)."""
    c, out = CARD, [f'<rect width="200" height="112" fill="#1A2640"/>']
    if d.get("docs"):
        docs = sorted(d["docs"], key=lambda x: x["d"])
        step = min(14.6, 100 / len(docs))
        out.append(f'<path d="M50 8V{8 + step * (len(docs) - 1) + 8:.1f}" stroke="#3A4A6B" stroke-width="1.2"/>')
        for i, x in enumerate(docs):
            letter = x["kind"] == "letter"
            y, x0, col = 7 + i * step, 60 if letter else 70, "#C22A41" if letter else "#1B8F75"
            asks_here = sum(1 for q in d["questions"] if q.get("letter") == x["id"])
            out.append(f'<circle cx="50" cy="{y + 5:.1f}" r="2.3" fill="{c["red"] if letter else c["teal"]}"/>'
                       f'<rect x="{x0}" y="{y:.1f}" width="{150 - x0}" height="{step - 3.4:.1f}" rx="1" fill="#fff"/>'
                       f'<rect x="{x0}" y="{y:.1f}" width="{150 - x0}" height="1.7" fill="{col}"/>'
                       f'<rect x="{x0 + 5}" y="{y + 4:.1f}" width="{38 if letter else 46}" height="1.8" fill="#8C98AC"/>'
                       + "".join(f'<rect x="{x0 + 5 + j * 6}" y="{y + 7.4:.1f}" width="4.4" height="1.9" fill="{c["gold"]}"/>' for j in range(min(asks_here, 12))))
        return "".join(out)
    out.append('<rect x="54" y="12" width="96" height="112" fill="#33436A"/><rect x="50" y="9" width="96" height="112" fill="#fff"/>'
               '<rect x="58" y="17" width="34" height="2.2" fill="#A3172B"/><rect x="58" y="22" width="80" height="1" fill="#A3172B"/>')
    Q, y = {q["n"]: q for q in d["questions"]}, 29.0
    for i, t in enumerate(d["themes"]):
        out.append(f'<rect x="58" y="{y:.1f}" width="{[46, 58, 40, 52, 48, 60][i % 6]}" height="2.4" fill="{c["ink"]}"/>')
        y += 5.6
        for n in t["questions"]:
            out.append(f'<rect x="64" y="{y:.1f}" width="{min(74, 26 + len(Q[n]["q"]) / 4.2):.1f}" height="2.4" fill="{c["gold"]}"/>')
            y += 5
        y += 2.4
        if y > 112:
            break
    return "".join(out)


def cards(root="../"):
    """A card for each letter with a presentation, newest first, for the gallery (see recs_build.py)."""
    out = []
    for path in glob.glob(os.path.join(HERE, "letters", "*.json")):
        with open(path, encoding="utf-8") as fh:
            d = json.load(fh)
        if d.get("docs"):
            ls = sorted(x["d"] for x in d["docs"] if x["kind"] == "letter")
            rs = sorted(x["d"] for x in d["docs"] if x["kind"] == "reply")
            when, meta = ls[-1], f"{num(len(ls), True)} letters and {num(len(rs))} replies, {ls[0][:4]} to {max(ls[-1], rs[-1])[:4]}"
        else:
            when = d["letter"]["dated"]
            meta = f"To {d['letter']['to']}, " + fmt(when).replace(" ", "\u00a0")
        out.append((when, d["slug"], f'''<li class="lcard" style="--cb:{CARD["bg"]};--cf:{CARD["fg"]};--cm:{CARD["mute"]};--ch:{CARD["red"]}">
<svg class="motif" viewBox="0 0 200 112" preserveAspectRatio="xMidYMid slice" aria-hidden="true" focusable="false">{drawing(d)}</svg>
<div class="bbody"><h3 class="bt"><a href="{root}letters/{e(d["slug"])}/">{e(d["title"])}<span class="vh">: visualise the letter</span></a></h3>
<p class="bm">{e(meta)}</p></div></li>'''))
    return sorted(out, reverse=True)


def reply_by(R):
    """Who replied: a named minister and their role, or a department (set "department": true)."""
    return e(R["from"]) if R.get("department") or not R.get("from_role") else f'{e(R["from"])}, {e(R["from_role"])}'


def reply_when(R):
    """'dated 4 March 2025', or for an undated reply 'published 6 March 2023' (set "undated": true)."""
    return f'published {fmt(R.get("published") or R["dated"])}' if R.get("undated") else f'dated {fmt(R["dated"])}'


def s_cover(d, n_slides):
    if d.get("docs"):
        Ls = sorted((x for x in d["docs"] if x["kind"] == "letter"), key=lambda x: x["d"])
        Rs = sorted((x for x in d["docs"] if x["kind"] == "reply"), key=lambda x: x["d"])
        meta = (f'{num(len(Ls), True)} letters from the committee, {fmt(Ls[0]["d"])} to {fmt(Ls[-1]["d"])}, and {num(len(Rs))} replies '
                f'from the Government, the last on {fmt(Rs[-1]["d"])}. An unofficial guide, not a Parliament publication.')
        return f'''<section class="slide" id="start" data-tone="dark" data-name="Start" aria-labelledby="h-start">
<div class="frame cover corr">
<div>
<p class="kick">Letters from the House of Lords Science and Technology Committee</p>
<h1 id="h-start"{' class="long"' if len(d["title"]) > 22 else ""}><span>{e(d["title"])}</span><span class="rule" aria-hidden="true"></span></h1>
<p class="sub">{e(d["sub"].replace("{slides}", num(n_slides)))}</p>
<p class="meta">{meta}</p>
<div class="acts"><button type="button" class="btn primary" data-next>Start</button><button type="button" class="btn" data-go="{n_slides - 1}">The letters and replies</button></div>
<p class="hint">Scroll, swipe or use the arrow keys.</p>
</div>
{page(d)}
</div>
</section>'''
    L, R = d["letter"], d["reply"]
    return f'''<section class="slide" id="start" data-tone="dark" data-name="Start" aria-labelledby="h-start">
<div class="frame cover">
<div>
<p class="kick">A letter from the House of Lords Science and Technology Committee</p>
<h1 id="h-start"{' class="long"' if len(d["title"]) > 22 else ""}><span>{e(d["title"])}</span><span class="rule" aria-hidden="true"></span></h1>
<p class="sub">{e(d["sub"].replace("{slides}", num(n_slides)))}</p>
<p class="meta">Letter from {e(L["from"])}, {e(L["from_role"])}, to {e(L["to"])}, {e(L["to_role"])}, dated {fmt(L["dated"])}. Reply from {reply_by(R)}, {reply_when(R)}. An unofficial guide, not a Parliament publication.</p>
<div class="acts"><button type="button" class="btn primary" data-next>Start</button><a class="btn" href="{e(L["url"])}">Read the letter (PDF)</a></div>
<p class="hint">Scroll, swipe or use the arrow keys.</p>
</div>
{page(d)}
</div>
</section>'''


def s_why(d):
    S, w, hd = d.get("session") or {}, d.get("waffle"), d.get("headline")
    items = "".join(f'<li><span class="big">{e(c["big"])}</span><p>“{e(c["quote"])}”{(", " + e(c["after"])) if c.get("after") else "."}</p></li>' for c in d["concerns"])
    fig = ""
    if w:
        cells = "".join(f'<i class="{"on" if i < w["n"] else ""}"></i>' for i in range(w["of"]))
        fig = f'<figure class="waffle"><div class="grid" role="img" aria-label="{w["n"]} squares of {w["of"]} filled">{cells}</div><figcaption>{e(w["caption"])}</figcaption></figure>'
    if hd:
        fig = f'<figure class="headline"><figcaption class="kick">{e(hd["label"])}</figcaption><blockquote>“{md(hd["quote"])}”</blockquote></figure>'
    areas = d.get("areas") or []
    alist = "; ".join(e(a) for a in areas[:-1]) + (f"; and {e(areas[-1])}" if len(areas) > 1 else e(areas[0]) if areas else "")
    wide = " wide" if d.get("concerns_wide") else ""  # room for words rather than figures, like Greenwash
    return f'''<section class="slide" id="why" data-tone="light" data-name="Why the committee wrote" aria-labelledby="h-why">
<div class="frame">
<div class="two">
<div>
<h2 id="h-why">Why the committee wrote</h2>
<p class="lede">{e(d["why_lede"]) if d.get("why_lede") else f'On {fmt(S["date"])} the committee held {e(S["about"])}. The letter that followed opens with three concerns:'}</p>
<ul class="concerns{wide}">{items}</ul>
</div>
{fig}
</div>
{f'<p class="areas">{"The letters cover" if d.get("docs") else "It covers"} {num(len(areas))} areas: {alist}.</p>' if areas else ""}
</div>
</section>'''


def heard_when(S):
    days = sorted({t.get("date") or S["date"] for t in S["transcripts"]})
    if len(days) == 1:
        return f"on {fmt(days[0])}, in {num(len(S['transcripts']))} panels"
    return "on " + ", ".join(fmt(x) for x in days[:-1]) + f" and {fmt(days[-1])}"


def s_heard(d):
    S = d["session"]
    cols = []
    # columns are the transcripts by default; a letter from a long inquiry can group its witnesses by theme instead
    groups = d.get("heard_cols") or S["transcripts"]
    key = "col" if d.get("heard_cols") else "panel"
    for i, t in enumerate(groups, 1):
        items, prev = [], None
        for w in d["witnesses"]:
            if w[key] != i:
                continue
            if w["name"] == prev:  # the same witness again: just the question number
                cite = f'<span class="q-cite"><span>{e(w["ref"])}</span></span>' if w.get("ref") else ""
            else:
                cite = f'<span class="q-cite"><b>{e(w["name"])}</b><span>{e(w["role"])}{", " + e(w["ref"]) if w.get("ref") else ""}</span></span>'
            prev = w["name"]
            items.append(f'<li><blockquote>“{e(w["quote"])}”</blockquote>{cite}</li>')
        ws = "".join(items)
        link = f' <a href="{e(t["url"])}">Transcript</a>' if t.get("url") else ""
        cols.append(f'<section class="panel"><h3>{e(t.get("heading") or t["panel"] + ": " + t["topic"])}{link}</h3><ul class="wit">{ws}</ul></section>')
    return f'''<section class="slide" id="heard" data-tone="dark" data-name="What the committee heard" aria-labelledby="h-heard">
<div class="frame">
<h2 id="h-heard">What the committee heard</h2>
<p class="lede">{e(d["heard_lede"]) if d.get("heard_lede") else f'{num(len({w["name"] for w in d["witnesses"]}), True)} witnesses gave evidence {heard_when(S)}. Their words are quoted as the letter’s evidence summary gives them, with question numbers from the transcripts.'}</p>
<div class="panels{" c" + str(len(groups)) if d.get("heard_cols") else ""}">{"".join(cols)}</div>
</div>
</section>'''


def bar_v(x, r):
    """A bar's value as printed: its own text if it has one (like £8,419), else the number and the unit."""
    return r.get("v") or f'{r["value"]:g}{x.get("unit", "")}'


def bars_html(x, cls="bars"):
    top = max(r["value"] for r in x["rows"])
    wide = " wide" if any(r.get("v") for r in x["rows"]) else ""
    rows = "".join(f'<div class="r{" hi" if r.get("hi") else ""}{" mute" if r.get("mute") else ""}"><span>{e(r["label"])}</span><span class="track"><span class="fill" style="display:block;width:{100 * r["value"] / max(top, 1):.1f}%"></span></span><span class="v">{e(bar_v(x, r))}</span></div>' for r in x["rows"])
    return f'<div class="{cls}{wide}" role="img" aria-label="{e(x["title"])}: ' + "; ".join(f'{e(r["label"])} {e(bar_v(x, r))}' for r in x["rows"]) + f'">{rows}</div>'


def ev_item(x):
    cite = f'<span class="q-cite"><b>{e(x["who"])}</b>{", " + e(x["ref"]) if x.get("ref") else ""}</span>' if x.get("who") else ""
    quote = f'<blockquote>“{e(x["quote"])}”{cite}</blockquote>' if x.get("quote") else ""
    if x["type"] == "stat":
        src = f'<p class="src">{e(x["source"])}</p>' if x.get("source") else ""
        return f'<div class="item"><div class="bignum">{e(x["big"])}</div><p>{e(x["label"])}</p>{src}{quote}</div>'
    if x["type"] == "bars":
        src = f'<p class="src">{e(x["source"])}</p>' if x.get("source") else ""
        return f'<div class="item"><p class="t">{e(x["title"])}</p>{bars_html(x)}{src}{quote}</div>'
    if x["type"] == "matrix":
        # which options each arrangement covers: a filled square for yes, an empty one for no
        head = "".join(f'<th scope="col">{e(c)}</th>' for c in x["cols"])
        body = "".join(f'<tr><th scope="row">{e(r["label"])}</th>' + "".join(
            f'<td><span class="cell{" on" if v else ""}" aria-hidden="true"></span><span class="vh">{"Yes" if v else "No"}</span></td>' for v in r["on"]) + "</tr>"
            for r in x["rows"])
        src = f'<p class="src">{e(x["source"])}</p>' if x.get("source") else ""
        return f'<div class="item"><p class="t">{e(x["title"])}</p><table class="mx"><thead><tr><td></td>{head}</tr></thead><tbody>{body}</tbody></table>{src}{quote}</div>'
    if x["type"] == "people":
        fig = "".join(f'<svg viewBox="0 0 34 52" aria-hidden="true"><circle class="{"on" if i < x["n"] else "off"}" cx="17" cy="9" r="8"/><path class="{"on" if i < x["n"] else "off"}" d="M4 50V30c0-7 6-12 13-12s13 5 13 12v20z"/></svg>' for i in range(x["of"]))
        return f'<div class="item"><div class="people" role="img" aria-label="{x["n"]} in {x["of"]}">{fig}</div><p class="t">{x["n"]} in {x["of"]} {e(x["label"])}</p>{quote}</div>'
    ctx = f'<p class="ctx">{e(x["context"])}</p>' if x.get("context") else ""
    return f'<div class="item">{ctx}{quote}</div>'


def rec_html(d, r):
    """One numbered recommendation as the letter prints it: its conclusions in roman, the things it asks for in
    italics, each with its letter (a, b, c …) in the margin of the line so the scorecard can point back to it."""
    Q = {q["n"]: q for q in d["questions"]}
    A = asks(d)
    out = []
    if d.get("docs"):  # a correspondence: a block for each letter's passage, its asks numbered across all the letters
        for p in r["parts"]:
            if "t" in p:
                out.append(f'<span class="cc">{md(p["t"])}</span>')
                continue
            q = Q[p["q"]]
            first, _, rest = md(q["q"]).partition(" ")
            out.append(f'<span class="{"ak rm" if q.get("roman") else "ak"}" data-q="{q["n"]}"><span class="nw"><span class="al" aria-hidden="true">{e(label(q))}</span>'
                       f'<span class="vh">({A["noun"]} {label(q)}) </span>{first}</span> {rest}</span>')
        L = doc(d, r["letter"])
        return f'<li class="lb"><p class="lbd">{e(r.get("head") or L["label"] + " letter")}</p><span class="rtext">{" ".join(out)}</span></li>'
    for p in r["parts"]:
        if "t" in p:
            out.append(f'<span class="cc">{md(p["t"])}</span>')
        else:
            q = Q[p["q"]]
            sub = label(q)[len(str(r["n"])):]  # "a" for 1a; empty when the recommendation asks one thing
            cls = "ak rm" if q.get("roman") else "ak"
            mark = f'<span class="al" aria-hidden="true">{e(sub)}</span><span class="vh">({label(q)}) </span>' if sub else ""
            first, _, rest = md(q["q"]).partition(" ")
            out.append(f'<span class="{cls}" data-q="{q["n"]}"><span class="nw">{mark}{first}</span> {rest}</span>')
    return f'<li value="{r["n"]}"><span class="qn" aria-hidden="true">{r["n"]}</span><span class="rtext"><span class="vh">{A["noun"].capitalize()} {r["n"]}: </span>{" ".join(out)}</span></li>'


def s_theme(d, t, i):
    Q = {q["n"]: q for q in d["questions"]}
    paras = "".join(f"<p>{md(p)}</p>" for p in t.get("letter") or [])
    ask = f'<p class="ask">{md(t["ask"])}</p>' if t.get("ask") else ""
    A = asks(d)
    if d.get("recs"):
        qs = "".join(rec_html(d, r) for r in d["recs"] if r["theme"] == t["id"])
        qcls = "qs recs" + (" corr" if d.get("docs") else "")
    else:
        qs = "".join(f'<li value="{n}"><span class="qn" aria-hidden="true">{label(Q[n])}</span><span><span class="vh">{A["noun"].capitalize()} {label(Q[n])}: </span>{ask_html(Q[n])}</span></li>' for n in t["questions"])
        qcls = "qs"
    ev = "".join(ev_item(x) for x in t["evidence"])
    return f'''<section class="slide" id="{e(t["id"])}" data-tone="light" data-name="{e(t["short"])}" aria-labelledby="h-{e(t["id"])}">
<div class="frame theme{" byrec" if d.get("recs") else ""}">
<article class="sheet">
<p class="kick">{e(t["kick"]) if t.get("kick") else f"The letter, area {i} of {len(d['themes'])}"}</p>
<h2 id="h-{e(t["id"])}">{e(t["title"])}</h2>
{f'<div class="ltext">{paras}</div>' if paras or not d.get("recs") else ""}
{ask}
<div class="{qcls}"><p class="qh">{e(t.get("heading") or A["heading"])}</p><ol>{qs}</ol></div>
</article>
<aside class="ev" aria-label="From the evidence">
<p class="kick">From the evidence</p>
{ev}
</aside>
</div>
</section>'''


def s_reply(d):
    R = d.get("reply") or {}
    T = {t["id"]: t for t in d["themes"]}
    cols = []
    for rp in d.get("reply_points") or []:
        items = ""
        for x in rp.get("items") or []:
            if x.get("type") == "bars":  # a small chart from the reply's own figures
                src = f'<p class="qnote">{e(x["source"])}</p>' if x.get("source") else ""
                items += f'<div class="rbars"><p class="t">{e(x["title"])}</p>{bars_html(x)}{src}</div>'
            else:
                items += f'<p class="rp"><b>{e(x["big"])}</b>{e(x["text"])}</p>'
        quote = f'<blockquote>“{e(rp["quote"])}”</blockquote><p class="qnote">{e(rp.get("quote_note", ""))}</p>' if rp.get("quote") else ""
        cols.append(f'<section class="rcol"><h3>{e(rp.get("title") or T[rp["theme"]]["short"])}</h3>{items}{quote}</section>')
    who = "" if d.get("reply_lede") else reply_by(R) + ("" if R.get("department") or not R.get("from_role") else ",")
    lede = d.get("reply_lede") or f'{who} replied on {fmt(R["dated"])}, taking the committee’s areas in turn. Some of what the reply set out:'
    return f'''<section class="slide" id="reply" data-tone="dark" data-name="What the Government said" aria-labelledby="h-reply">
<div class="frame">
<p class="kick" style="color:var(--teal)">{"The replies" if d.get("docs") else "The reply"}</p>
<h2 id="h-reply">What the Government said</h2>
<p class="lede">{e(lede) if d.get("reply_lede") else lede}</p>
<div class="rgrid">{"".join(cols)}</div>
</div>
</section>'''


def s_score(d):
    ST = {s["id"]: s for s in d["statuses"]}
    A = asks(d)
    counts = {s: sum(1 for q in d["questions"] if q["status"] == s) for s in STATUSES}
    marks = "".join(f'<span class="mk {q["status"]}" data-mk="{q["n"]}" title="{A["noun"].capitalize()} {label(q)}: {e(ST[q["status"]]["label"])}"></span>' for q in d["questions"])
    legend = "".join(f'<li><span class="mk {s}" aria-hidden="true"></span>{e(ST[s]["label"])} <b>{counts[s]}</b></li>' for s in STATUSES)
    groups = []
    for t in d["themes"]:
        tiles = "".join(f'<button type="button" class="tile" data-n="{q["n"]}" aria-pressed="false"><span class="mk {q["status"]}" data-mk="{q["n"]}" aria-hidden="true"></span><span class="tn">{label(q)}</span><span>{e(q["short"])}<span class="vh">: {e(ST[q["status"]]["label"])}</span></span></button>'
                        for q in d["questions"] if q["theme"] == t["id"])
        groups.append(f'<div class="grp"><h3>{e(t["short"])}</h3>{tiles}</div>')
    summary = ", ".join(f'{counts[s]} {ST[s]["label"].lower()}' for s in STATUSES)
    if d.get("recs"):
        # a letter with many asks: one row per numbered recommendation, one mark per thing it asks for
        Q = {q["n"]: q for q in d["questions"]}
        rows = []
        for t in d["themes"]:
            rr = []
            for r in d["recs"]:
                if r["theme"] != t["id"]:
                    continue
                corr = bool(d.get("docs"))
                btns = "".join(
                    f'<button type="button" class="tile mkb" data-n="{q["n"]}" aria-pressed="false"><span class="mk {q["status"]}" data-mk="{q["n"]}" aria-hidden="true"></span><span class="ml" aria-hidden="true">{e(label(q) if corr else (label(q)[len(str(r["n"])):] or label(q)))}</span><span class="vh">{A["noun"].capitalize()} {label(q)}, {e(q["short"])}: {e(ST[q["status"]]["label"])}</span></button>'
                    for q in (Q[p["q"]] for p in r["parts"] if "q" in p))
                rn = e(doc(d, r["letter"])["tag"]) if corr else r["n"]
                rr.append(f'<div class="rrow"><span class="rn" aria-hidden="true">{rn}</span><span class="rt">{e(r["short"])}</span><span class="rmk">{btns}</span></div>')
            rows.append(f'<div class="rgp"><h3>{e(t["short"])}</h3>{"".join(rr)}</div>')
        body = f'<ul class="legend">{legend}</ul>\n<div class="rrows">{"".join(rows)}</div>'
    else:
        body = f'<div class="sumline" role="img" aria-label="{e(summary)}">{marks}</div>\n<ul class="legend">{legend}</ul>\n<div class="groups">{"".join(groups)}</div>'
    reply = "replies" if d.get("docs") else "reply"
    article = "an" if A["noun"][:1] in "aeiou" else "a"
    return f'''<section class="slide" id="scorecard" data-tone="light" data-name="How the {reply} answered" aria-labelledby="h-score">
<div class="frame">
<p class="kick" style="color:var(--teal)">The {reply}</p>
<h2 id="h-score" class="wide">{e(A["score_title"])}</h2>
<div class="tk{" byrec" if d.get("recs") else ""}{" corr" if d.get("docs") else ""}">
<div>
{body}
</div>
<div><div class="detail" id="detail" aria-live="polite"></div>
<p class="small">Our reading of the {reply}, not an official assessment. Pick {article} {A["noun"]} to see what it asked and what the reply said. {e(A["note"])}</p></div>
</div>
</div>
</section>'''


# ---------- since the reply (optional) ----------

def ev_date(s):
    """'2025-05-12' → '12 May 2025'; '2026-04' → 'April 2026'."""
    if len(s) == 7:
        return f"{dt.date(int(s[:4]), int(s[5:7]), 1).strftime('%B')} {s[:4]}"
    return fmt(s)


def ev_day(s):
    return dt.date.fromisoformat(s if len(s) == 10 else s + "-15")


def chips(d, labels):
    """Small numbered marks for the recommendations an event bears on, each titled with what it asked."""
    Q = {label(q): q for q in d["questions"]}
    R = {str(r["n"]): r for r in d.get("recs") or []}
    A = asks(d)
    out = []
    for x in labels or []:
        what = Q[x]["short"] if x in Q else R[x]["short"]
        out.append(f'<span class="chip" title="{A["noun"].capitalize()} {e(x)}: {e(what)}"><span aria-hidden="true">{e(x)}</span><span class="vh">{A["noun"]} {e(x)}, {e(what)}</span></span>')
    return "".join(out)


DIR_TAG = {"against": "Runs against the letter’s asks"}


def dir_tag(d, dr):
    """The words on an announcement that runs against the asks; a correspondence names its own."""
    return (d["since"].get("tag_against") or DIR_TAG[dr]) if dr in DIR_TAG else ""


def s_since_tl(d):
    """An overview: every announcement since the reply on one time axis, a lane per area, picked to read."""
    S = d["since"]
    start, end = dt.date.fromisoformat(S["from"]), dt.date.fromisoformat(S["until"])
    span = (end - start).days
    pos = lambda day: max(0.0, min(100.0, 100 * (day - start).days / span))
    ticks = "".join(f'<span class="tlt" style="left:{pos(dt.date(y, 1, 1)):.2f}%">{y}</span>' for y in range(start.year + 1, end.year + 1) if pos(dt.date(y, 1, 1)) > 5)
    order = sorted(range(len(S["events"])), key=lambda i: ev_day(S["events"][i]["d"]))
    rows = []
    for ln in S["lanes"]:
        btns, last, k = [], None, 0
        for i in order:
            ev = S["events"][i]
            if ev["lane"] != ln["id"]:
                continue
            x = pos(ev_day(ev["d"]))
            k = (k + 1) if last is not None and x - last < 2.2 else 0  # nudge markers that would touch
            last = x
            off = (0, -1, 1, -2)[k % 4]
            btns.append(f'<button type="button" class="evm {ev["dir"]}" data-e="{i}" aria-pressed="false" style="left:{x:.2f}%;--o:{off}" aria-label="{e(ev_date(ev["d"]))}, {e(ln["label"])}: {e(ev["title"])}"></button>')
        rows.append(f'<div class="tlr"><span class="tll">{e(ln["label"])}</span><div class="tltr">{"".join(btns)}</div></div>')
    key = (f'<li><span class="evm for" aria-hidden="true"></span>{e(S.get("key_for") or "Aimed at an issue the letter raised")}</li>'
           f'<li><span class="evm against" aria-hidden="true"></span>{e(S.get("key_against") or "Runs against one of its asks")}</li>'
           + (f'<li><span class="evm committee" aria-hidden="true"></span>{e(S.get("key_committee") or "The committee’s own follow-up letters")}</li>' if any(ev["dir"] == "committee" for ev in S["events"]) else "")
           + (f'<li><span class="evm reply" aria-hidden="true"></span>{e(S.get("key_reply") or "The Government’s replies")}</li>' if any(ev["dir"] == "reply" for ev in S["events"]) else ""))
    vlines = "".join(f'<span class="tlv" style="--x:{pos(dt.date(y, 1, 1)) / 100:.4f}" aria-hidden="true"></span>' for y in range(start.year + 1, end.year + 1))
    # on a phone the axis is too short to pick from: the same announcements as a list, by date
    L = {l["id"]: l["label"] for l in S["lanes"]}
    tlist = "".join(f'<li><span class="evm {S["events"][i]["dir"]}" aria-hidden="true"></span><span><b>{e(ev_date(S["events"][i]["d"]))}, {e(lc_first(L[S["events"][i]["lane"]]))}</b>{e(S["events"][i]["title"])}</span></li>' for i in order)
    return f'''<section class="slide" id="since" data-tone="dark" data-name="{e(S.get("name") or "Since the reply")}" aria-labelledby="h-since">
<div class="frame">
<p class="kick gold">{e(S.get("kick") or "Since the reply")}</p>
<h2 id="h-since" class="wide">{e(S["title"])}</h2>
<p class="lede">{e(S["lede"])}</p>
<div class="tl" role="group" aria-label="Announcements since the reply, by area. Pick one to read about it.">
<div class="tlr tlh"><span class="tll"></span><div class="tltr"><span class="tlt tl0" style="left:0">{e(S.get("from_label") or "The reply")}</span>{ticks}</div></div>
{"".join(rows)}{vlines}
</div>
<ul class="tlkey">{key}</ul>
<div class="tld" id="tl-detail" aria-live="polite"></div>
<ol class="tlist">{tlist}</ol>
</div>
</section>'''


def lc_first(s):
    """A label lower-cased for use mid-sentence: its first letter only, so an acronym like NHS keeps its capitals."""
    return s if s[:2].isupper() else s[:1].lower() + s[1:]


def s_since_area(d, a, tone):
    S = d["since"]
    lane = {l["id"]: l for l in S["lanes"]}[a["lane"]]
    evs = sorted((ev for ev in S["events"] if ev["lane"] == a["lane"]), key=lambda ev: ev_day(ev["d"]))
    items = []
    for ev in evs:
        tag = f'<span class="evtag">{e(dir_tag(d, ev["dir"]))}</span>' if ev["dir"] in DIR_TAG else ""
        items.append(f'<li class="evi {ev["dir"]}"><span class="evm {ev["dir"]}" aria-hidden="true"></span><details>'
                     f'<summary><span class="evd"><time datetime="{e(ev["d"])}">{e(ev_date(ev["d"]))}</time>{tag}<span class="evcs">{chips(d, ev.get("r"))}</span></span>'
                     f'<span class="evt">{e(ev["title"])}</span></summary>'
                     f'<p class="evx">{e(ev["text"])} <a href="{e(ev["url"])}">{e(ev["src"])}</a></p></details></li>')
    fig = ""
    F = a.get("figure")
    if F and F["type"] == "bars":
        fig = f'<figure class="sfig"><figcaption class="t">{e(F["title"])}</figcaption>{bars_html(F, "bars sb")}<p class="src">{e(F["source"])}</p></figure>'
    elif F and F["type"] == "stats":
        st = "".join(f'<div class="sst"><b>{e(x["big"])}</b><span>{e(x["label"])}</span></div>' for x in F["items"])
        fig = f'<figure class="sfig sstats">{st}<p class="src">{e(F["source"])}</p></figure>'
    sid = f'since-{a["lane"]}'
    return f'''<section class="slide" id="{sid}" data-tone="{tone}" data-name="{e(a.get("name") or lane["label"] + " since")}" aria-labelledby="h-{sid}">
<div class="frame sarea">
<div>
<p class="kick gold">{e(a.get("kick") or "Since the reply: " + lc_first(lane["label"]))}</p>
<h2 id="h-{sid}">{e(a["title"])}</h2>
<p class="lede">{e(a["lede"])}</p>
{fig}
</div>
<div>
<p class="evh">{e(a.get("list_title") or "What the Government announced")}<span>Open one to read more</span></p>
<ol class="evl">{"".join(items)}</ol>
</div>
</div>
</section>'''


def since_data(d):
    S = d.get("since")
    if not S:
        return None
    L = {l["id"]: l["label"] for l in S["lanes"]}
    return {"events": [{"d": ev_date(ev["d"]), "lane": L[ev["lane"]], "dir": ev["dir"], "tag": dir_tag(d, ev["dir"]),
                        "title": e(ev["title"]), "text": e(ev["text"]), "url": e(ev["url"]), "src": e(ev["src"]),
                        "chips": chips(d, ev.get("r")), "t": ev_day(ev["d"]).isoformat()} for ev in S["events"]]}


def docs_links(d):
    """Each letter and reply of a correspondence, in date order, for the closing slide."""
    out = []
    for x in sorted(d["docs"], key=lambda x: x["d"]):
        pub = f", published {fmt(x['published'])}" if x.get("published") else ""
        if x["kind"] == "letter":
            who = e(x["from"]) + (f', {e(x["from_role"])},' if x.get("from_role") else "")
            out.append(f'<li><a href="{e(x["url"])}">The {e(x["label"])} letter (PDF)</a><span>From {who} to {e(x["to"])}, dated {fmt(x["d"])}{pub}.{(" " + e(x["note"])) if x.get("note") else ""}</span></li>')
        else:
            out.append(f'<li><a href="{e(x["url"])}">The reply of {e(x["label"])} (PDF)</a><span>From {e(x["from"])}, dated {fmt(x["d"])}{pub}.{(" " + e(x["note"])) if x.get("note") else ""}</span></li>')
    return "".join(out)


def s_close(d):
    if d.get("docs"):
        more = "".join(f'<li><a href="{e(x["url"])}">{e(x["label"])}</a><span>{e(x["note"])}</span></li>' for x in d.get("close_links") or [])
        return f'''<section class="slide" id="close" data-tone="dark" data-name="Read more" aria-labelledby="h-close">
<div class="frame">
<h2 id="h-close">Read more</h2>
<ul class="links two">
{docs_links(d)}
{more}
<li><a href="../../science-and-technology/#policy-letters">The committee’s other policy letters</a><span>{e(d.get("close_letters_note") or "On the Science and Technology Committee reports tracker, with the Government’s replies.")}</span></li>
</ul>
<div class="acts"><button type="button" class="btn" data-go="0">Back to the start</button></div>
<p class="small">An unofficial guide, not a Parliament service. Quotes come from the letters and the replies; the witnesses’ words are quoted as the letters give them. How the replies answered each {asks(d)["noun"]} is our reading.{(" " + e(d["since"]["small"])) if (d.get("since") or {}).get("small") else ""}</p>
<p class="small" style="margin-top:6px">A personal project maintained by Thomas Hornigold, Lords Science &amp; Technology Committee Policy Analyst. Built with generative AI, which may introduce mistakes: always check the underlying letters or website for complete accuracy. Contact: <a href="mailto:hornigoldt@parliament.uk">hornigoldt@parliament.uk</a></p>
</div>
</section>'''
    L, R, S = d["letter"], d["reply"], d.get("session") or {"transcripts": []}
    pub = lambda x: f", published {fmt(x['published'])}" if x.get("published") else ""
    trs = "".join(f'<li><a href="{e(t["url"])}">{e(t.get("link") or "Transcript of the " + t["panel"].lower())}</a><span>{fmt(t.get("date") or S["date"])}, on {e(t["topic"])}: {e(t["who"])}.</span></li>' for t in S["transcripts"])
    # links of the letter's own choosing (the inquiry's evidence, follow-up letters) after the letter and the reply
    trs += "".join(f'<li><a href="{e(x["url"])}">{e(x["label"])}</a><span>{e(x["note"])}</span></li>' for x in d.get("close_links") or [])
    reply_line = (f'From {reply_by(R)}, {reply_when(R)}.' if R.get("undated")
                  else f'From {e(R["from"])}, dated {fmt(R["dated"])}{pub(R)}.')
    return f'''<section class="slide" id="close" data-tone="dark" data-name="Read more" aria-labelledby="h-close">
<div class="frame">
<h2 id="h-close">Read more</h2>
<ul class="links">
<li><a href="{e(L["url"])}">The letter (PDF)</a><span>From {e(L["from"])} to {e(L["to"])}, dated {fmt(L["dated"])}{pub(L)}. {e(d.get("letter_note") or "It ends with a summary of the evidence.")}</span></li>
<li><a href="{e(R["url"])}">The Government’s reply (PDF)</a><span>{reply_line}</span></li>
{trs}
<li><a href="../../science-and-technology/#policy-letters">The committee’s other policy letters</a><span>{e(d.get("close_letters_note") or "On the Science and Technology Committee reports tracker, with the Government’s replies.")}</span></li>
</ul>
<div class="acts"><button type="button" class="btn" data-go="0">Back to the start</button></div>
<p class="small">An unofficial guide, not a Parliament service. Quotes come from the letter and the reply{"; the witnesses’ words are quoted as the letter gives them" if d.get("heard", True) is not False else ""}. How the reply answered each {asks(d)["noun"]} is our reading.{(" " + e(d["since"]["small"])) if (d.get("since") or {}).get("small") else ""}</p>
<p class="small" style="margin-top:6px">A personal project maintained by Thomas Hornigold, Lords Science &amp; Technology Committee Policy Analyst. Built with generative AI, which may introduce mistakes: always check the underlying letter or website for complete accuracy. Contact: <a href="mailto:hornigoldt@parliament.uk">hornigoldt@parliament.uk</a></p>
</div>
</section>'''


def render(d, tpl):
    S = d.get("since")
    areas = (S or {}).get("areas") or []
    heard = d.get("heard", True) is not False
    n_slides = 5 + heard + len(d["themes"]) + ((1 + len(areas)) if S else 0)
    slides = [s_cover(d, n_slides), s_why(d)] + ([s_heard(d)] if heard else [])
    slides += [s_theme(d, t, i) for i, t in enumerate(d["themes"], 1)]
    slides += [s_reply(d), s_score(d)]
    if S:  # what the Government has announced since: an overview, then an area at a time, light and dark in turn
        slides += [s_since_tl(d)] + [s_since_area(d, a, "light" if i % 2 == 0 else "dark") for i, a in enumerate(areas)]
    slides += [s_close(d)]

    def qdata(q):
        x = {"n": q["n"], "label": label(q), "status": q["status"], "qh": ask_html(q), "rh": e(q["reply"])}
        R = answered_by(d, q["letter"]) if d.get("docs") else d["reply"]
        if q.get("page"):  # where the reply answers it, for a link under the reply's words
            x["rp"] = f'{R["url"]}#page={q["page"]}'
        if d.get("docs"):  # which of the replies answered it
            x["rl"] = f'The reply of {e(R["label"])}'
        return x
    data = {"statuses": d["statuses"], "noun": asks(d)["noun"].capitalize(), "questions": [qdata(q) for q in d["questions"]]}
    if S:
        data["since"] = since_data(d)
    blob = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    url = f"{SITE_URL}letters/{d['slug']}/"
    title = (f"{d['title']}: the Lords Science and Technology Committee’s letters, and the Government’s replies" if d.get("docs")
             else f"{d['title']}: the Lords Science and Technology Committee’s letter, and the Government’s reply")
    return (tpl.replace("<!--__SLIDES__-->", "\n\n".join(slides))
               .replace("/*__DATA__*/null", blob)
               .replace("__TITLE__", e(title)).replace("__OGTITLE__", e(title))
               .replace("__DESC__", e(d["description"]))
               .replace("__URL__", url).replace("__OG__", url + "og.png")
               .replace("__LETTER__", "#close" if d.get("docs") else e(d["letter"]["url"]))
               .replace("__LETTERTXT__", "The letters and replies" if d.get("docs") else "Read the letter (PDF)")
               .replace("__FONTS__", "../../recommendations/fonts/").replace("__ROOT__", "../../"))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    files = sorted(glob.glob(os.path.join(HERE, "letters", "*.json")))
    letters, bad = [], False
    for f in files:
        with open(f, encoding="utf-8") as fh:
            d = json.load(fh)
        errs = validate(d)
        slug = os.path.basename(f)[:-5]
        if d.get("slug") != slug:
            errs.append(f"slug {d.get('slug')!r} should match the file name {slug!r}")
        for m in errs:
            print(f"{slug}: {m}", file=sys.stderr)
        bad |= bool(errs)
        letters.append(d)
    if bad:
        sys.exit("letters: fix the problems above")
    print(f"letters: {len(letters)} letter(s) valid")
    if a.check or not a.out:
        return
    with open(os.path.join(HERE, "letter_template.html"), encoding="utf-8") as fh:
        tpl = fh.read()
    for d in letters:
        out = os.path.join(a.out, d["slug"])
        os.makedirs(out, exist_ok=True)
        with open(os.path.join(out, "index.html"), "w", encoding="utf-8") as fh:
            fh.write(render(d, tpl))
        og = os.path.join(HERE, "letters", d["slug"] + ".og.png")
        if os.path.exists(og):
            shutil.copy(og, os.path.join(out, "og.png"))
        print(f"letters: wrote {out}/index.html")
    # /letters/ itself has no page of its own: the letters are on the gallery of presentations
    to = "../recommendations/#letters"
    with open(os.path.join(a.out, "index.html"), "w", encoding="utf-8") as fh:
        fh.write(f'<!DOCTYPE html>\n<html lang="en-GB"><head><meta charset="utf-8"><title>Letters to ministers</title>'
                 f'<meta http-equiv="refresh" content="0; url={to}"><link rel="canonical" href="{SITE_URL}recommendations/">\n'
                 f'<script>location.replace("{to}")</script></head>\n<body><p><a href="{to}">The letters, visualised</a></p></body></html>\n')


if __name__ == "__main__":
    main()
