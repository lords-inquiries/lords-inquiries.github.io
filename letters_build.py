#!/usr/bin/env python3
"""Build short slide presentations of the committee's policy letters.

Each letters/<slug>.json holds one letter: what the committee heard, what its
letter asked, and how the Government's reply answered (see the file's _about).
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
    for k in ("slug", "title", "sub", "description", "letter", "reply", "session", "concerns", "witnesses", "themes", "questions", "statuses"):
        if not d.get(k):
            errs.append(f"missing {k}")
    if errs:
        return errs
    for side in ("letter", "reply"):
        for k in ("from", "to" if side == "letter" else "from_role", "dated", "url"):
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
    for u in re.findall(r'"url": "([^"]*)"', json.dumps(d)):
        if not u.startswith("https://"):
            errs.append(f"link is not https: {u}")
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


def page(d):
    """The cover's picture of the letter: notepaper, the areas it covers and its numbered questions."""
    rnd = [0.62, 0.9, 0.74, 0.83, 0.68, 0.95, 0.78, 0.71, 0.88, 0.66, 0.92, 0.75, 0.84, 0.7, 0.8, 0.86]
    Q = {q["n"]: q for q in d["questions"]}
    rows, k, line = [], 0, 0
    for t in d["themes"]:
        rows.append(f'<p class="ar">{e(t["title"])}</p><i style="width:94%"></i><i style="width:{int(60 + 30 * rnd[k % 16])}%"></i>')
        k += 1
        for n in t["questions"]:
            lines = max(1, -(-len(Q[n]["q"].replace("**", "")) // 150))
            for j in range(lines):
                w = 90 if j < lines - 1 else int(40 + 50 * rnd[(n * 3 + j) % 16])
                rows.append(f'<span class="qb"><em>{label(Q[n]) if j == 0 else ""}</em><i style="width:{w}%;--d:{line}"></i></span>')
                line += 1
    L = d["letter"]
    return (f'<figure class="page-wrap"><div class="page" aria-hidden="true">'
            f'<div class="lh"><span>Science and Technology Committee</span><small>House of Lords</small></div>'
            f'<p class="to">{e(L["to"])}</p><p class="dt">{fmt(L["dated"])}</p>'
            f'{"".join(rows)}<p class="sig">{e(L["from"])}, {e(L["from_role"])}</p><p class="ar">Annex: evidence summary</p><i style="width:94%"></i><i style="width:72%"></i></div>'
            f'<figcaption class="qcount">{asks(d)["cover"]}</figcaption></figure>')


def s_cover(d, n_slides):
    L, R = d["letter"], d["reply"]
    return f'''<section class="slide" id="start" data-tone="dark" data-name="Start" aria-labelledby="h-start">
<div class="frame cover">
<div>
<p class="kick">A letter from the House of Lords Science and Technology Committee</p>
<h1 id="h-start"{' class="long"' if len(d["title"]) > 22 else ""}><span>{e(d["title"])}</span><span class="rule" aria-hidden="true"></span></h1>
<p class="sub">{e(d["sub"].replace("{slides}", num(n_slides)))}</p>
<p class="meta">Letter from {e(L["from"])}, {e(L["from_role"])}, to {e(L["to"])}, {e(L["to_role"])}, dated {fmt(L["dated"])}. Reply from {e(R["from"])}, {e(R["from_role"])}, dated {fmt(R["dated"])}. An unofficial guide, not a Parliament publication.</p>
<div class="acts"><button type="button" class="btn primary" data-next>Start</button><a class="btn" href="{e(L["url"])}">Read the letter (PDF)</a></div>
<p class="hint">Scroll, swipe or use the arrow keys.</p>
</div>
{page(d)}
</div>
</section>'''


def s_why(d):
    S, w, hd = d["session"], d.get("waffle"), d.get("headline")
    items = "".join(f'<li><span class="big">{e(c["big"])}</span><p>“{e(c["quote"])}”{(", " + e(c["after"])) if c.get("after") else "."}</p></li>' for c in d["concerns"])
    fig = ""
    if w:
        cells = "".join(f'<i class="{"on" if i < w["n"] else ""}"></i>' for i in range(w["of"]))
        fig = f'<figure class="waffle"><div class="grid" role="img" aria-label="{w["n"]} squares of {w["of"]} filled">{cells}</div><figcaption>{e(w["caption"])}</figcaption></figure>'
    if hd:
        fig = f'<figure class="headline"><figcaption class="kick">{e(hd["label"])}</figcaption><blockquote>“{md(hd["quote"])}”</blockquote></figure>'
    areas = d.get("areas") or []
    alist = "; ".join(e(a) for a in areas[:-1]) + (f"; and {e(areas[-1])}" if len(areas) > 1 else e(areas[0]) if areas else "")
    return f'''<section class="slide" id="why" data-tone="light" data-name="Why the committee wrote" aria-labelledby="h-why">
<div class="frame">
<div class="two">
<div>
<h2 id="h-why">Why the committee wrote</h2>
<p class="lede">{e(d["why_lede"]) if d.get("why_lede") else f'On {fmt(S["date"])} the committee held {e(S["about"])}. The letter that followed opens with three concerns:'}</p>
<ul class="concerns">{items}</ul>
</div>
{fig}
</div>
{f'<p class="areas">It covers {num(len(areas))} areas: {alist}.</p>' if areas else ""}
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
    for i, t in enumerate(S["transcripts"], 1):
        items, prev = [], None
        for w in d["witnesses"]:
            if w["panel"] != i:
                continue
            if w["name"] == prev:  # the same witness again: just the question number
                cite = f'<span class="q-cite"><span>{e(w["ref"])}</span></span>' if w.get("ref") else ""
            else:
                cite = f'<span class="q-cite"><b>{e(w["name"])}</b><span>{e(w["role"])}{", " + e(w["ref"]) if w.get("ref") else ""}</span></span>'
            prev = w["name"]
            items.append(f'<li><blockquote>“{e(w["quote"])}”</blockquote>{cite}</li>')
        ws = "".join(items)
        cols.append(f'<section class="panel"><h3>{e(t.get("heading") or t["panel"] + ": " + t["topic"])} <a href="{e(t["url"])}">Transcript</a></h3><ul class="wit">{ws}</ul></section>')
    return f'''<section class="slide" id="heard" data-tone="dark" data-name="What the committee heard" aria-labelledby="h-heard">
<div class="frame">
<h2 id="h-heard">What the committee heard</h2>
<p class="lede">{e(d["heard_lede"]) if d.get("heard_lede") else f'{num(len({w["name"] for w in d["witnesses"]}), True)} witnesses gave evidence {heard_when(S)}. Their words are quoted as the letter’s evidence summary gives them, with question numbers from the transcripts.'}</p>
<div class="panels">{"".join(cols)}</div>
</div>
</section>'''


def ev_item(x):
    cite = f'<span class="q-cite"><b>{e(x["who"])}</b>{", " + e(x["ref"]) if x.get("ref") else ""}</span>'
    quote = f'<blockquote>“{e(x["quote"])}”{cite}</blockquote>'
    if x["type"] == "stat":
        return f'<div class="item"><div class="bignum">{e(x["big"])}</div><p>{e(x["label"])}</p>{quote}</div>'
    if x["type"] == "bars":
        top = max(r["value"] for r in x["rows"])
        rows = "".join(f'<div class="r{" hi" if r.get("hi") else ""}"><span>{e(r["label"])}</span><span class="track"><span class="fill" style="display:block;width:{100 * r["value"] / max(top, 1):.1f}%"></span></span><span class="v">{r["value"]:g}{e(x.get("unit", ""))}</span></div>' for r in x["rows"])
        src = f'<p class="src">{e(x["source"])}</p>' if x.get("source") else ""
        return f'<div class="item"><p class="t">{e(x["title"])}</p><div class="bars" role="img" aria-label="{e(x["title"])}: ' + "; ".join(f'{e(r["label"])} {r["value"]:g}{e(x.get("unit", ""))}' for r in x["rows"]) + f'">{rows}</div>{src}{quote}</div>'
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


def s_theme(d, t, i):
    Q = {q["n"]: q for q in d["questions"]}
    paras = "".join(f"<p>{md(p)}</p>" for p in t["letter"])
    ask = f'<p class="ask">{md(t["ask"])}</p>' if t.get("ask") else ""
    A = asks(d)
    qs = "".join(f'<li value="{n}"><span class="qn" aria-hidden="true">{label(Q[n])}</span><span><span class="vh">{A["noun"].capitalize()} {label(Q[n])}: </span>{ask_html(Q[n])}</span></li>' for n in t["questions"])
    ev = "".join(ev_item(x) for x in t["evidence"])
    return f'''<section class="slide" id="{e(t["id"])}" data-tone="light" data-name="{e(t["short"])}" aria-labelledby="h-{e(t["id"])}">
<div class="frame theme">
<article class="sheet">
<p class="kick">The letter, area {i} of {len(d["themes"])}</p>
<h2 id="h-{e(t["id"])}">{e(t["title"])}</h2>
<div class="ltext">{paras}</div>
{ask}
<div class="qs"><p class="qh">{e(A["heading"])}</p><ol>{qs}</ol></div>
</article>
<aside class="ev" aria-label="From the evidence">
<p class="kick">From the evidence</p>
{ev}
</aside>
</div>
</section>'''


def s_reply(d):
    R = d["reply"]
    T = {t["id"]: t for t in d["themes"]}
    cols = []
    for rp in d.get("reply_points") or []:
        items = "".join(f'<p class="rp"><b>{e(x["big"])}</b>{e(x["text"])}</p>' for x in rp.get("items") or [])
        quote = f'<blockquote>“{e(rp["quote"])}”</blockquote><p class="qnote">{e(rp.get("quote_note", ""))}</p>' if rp.get("quote") else ""
        cols.append(f'<section class="rcol"><h3>{e(T[rp["theme"]]["short"])}</h3>{items}{quote}</section>')
    return f'''<section class="slide" id="reply" data-tone="dark" data-name="What the Government said" aria-labelledby="h-reply">
<div class="frame">
<p class="kick" style="color:var(--teal)">The reply</p>
<h2 id="h-reply">What the Government said</h2>
<p class="lede">{e(R["from"])}, {e(R["from_role"])}, replied on {fmt(R["dated"])}, taking the committee’s areas in turn. Some of what the reply set out:</p>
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
    return f'''<section class="slide" id="scorecard" data-tone="light" data-name="How the reply answered" aria-labelledby="h-score">
<div class="frame">
<p class="kick" style="color:var(--teal)">The reply</p>
<h2 id="h-score" class="wide">{e(A["score_title"])}</h2>
<div class="tk">
<div>
<div class="sumline" role="img" aria-label="{e(summary)}">{marks}</div>
<ul class="legend">{legend}</ul>
<div class="groups">{"".join(groups)}</div>
</div>
<div><div class="detail" id="detail" aria-live="polite"></div>
<p class="small">Our reading of the reply, not an official assessment. Pick a {A["noun"]} to see what it asked and what the reply said. {e(A["note"])}</p></div>
</div>
</div>
</section>'''


def s_close(d):
    L, R, S = d["letter"], d["reply"], d["session"]
    pub = lambda x: f", published {fmt(x['published'])}" if x.get("published") else ""
    trs = "".join(f'<li><a href="{e(t["url"])}">{e(t.get("link") or "Transcript of the " + t["panel"].lower())}</a><span>{fmt(t.get("date") or S["date"])}, on {e(t["topic"])}: {e(t["who"])}.</span></li>' for t in S["transcripts"])
    return f'''<section class="slide" id="close" data-tone="dark" data-name="Read more" aria-labelledby="h-close">
<div class="frame">
<h2 id="h-close">Read more</h2>
<ul class="links">
<li><a href="{e(L["url"])}">The letter (PDF)</a><span>From {e(L["from"])} to {e(L["to"])}, dated {fmt(L["dated"])}{pub(L)}. {e(d.get("letter_note") or "It ends with a summary of the evidence.")}</span></li>
<li><a href="{e(R["url"])}">The Government’s reply (PDF)</a><span>From {e(R["from"])}, dated {fmt(R["dated"])}{pub(R)}.</span></li>
{trs}
<li><a href="../../science-and-technology/#policy-letters">The committee’s other policy letters</a><span>On the Science and Technology Committee reports tracker, with the Government’s replies.</span></li>
</ul>
<div class="acts"><button type="button" class="btn" data-go="0">Back to the start</button></div>
<p class="small">An unofficial guide, not a Parliament service. Quotes come from the letter and the reply; the witnesses’ words are quoted as the letter gives them. How the reply answered each {asks(d)["noun"]} is our reading.</p>
<p class="small" style="margin-top:6px">A personal project maintained by Thomas Hornigold, Lords Science &amp; Technology Committee Policy Analyst. Built with generative AI, which may introduce mistakes: always check the underlying letter or website for complete accuracy. Contact: <a href="mailto:hornigoldt@parliament.uk">hornigoldt@parliament.uk</a></p>
</div>
</section>'''


def render(d, tpl):
    n_slides = 6 + len(d["themes"])
    slides = [s_cover(d, n_slides), s_why(d), s_heard(d)]
    slides += [s_theme(d, t, i) for i, t in enumerate(d["themes"], 1)]
    slides += [s_reply(d), s_score(d), s_close(d)]
    data = {"statuses": d["statuses"], "noun": asks(d)["noun"].capitalize(),
            "questions": [{"n": q["n"], "label": label(q), "status": q["status"], "qh": ask_html(q), "rh": e(q["reply"])} for q in d["questions"]]}
    blob = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    url = f"{SITE_URL}letters/{d['slug']}/"
    title = f"{d['title']}: the Lords Science and Technology Committee’s letter, and the Government’s reply"
    return (tpl.replace("<!--__SLIDES__-->", "\n\n".join(slides))
               .replace("/*__DATA__*/null", blob)
               .replace("__TITLE__", e(title)).replace("__OGTITLE__", e(title))
               .replace("__DESC__", e(d["description"]))
               .replace("__URL__", url).replace("__OG__", url + "og.png")
               .replace("__LETTER__", e(d["letter"]["url"]))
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


if __name__ == "__main__":
    main()
