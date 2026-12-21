#!/usr/bin/env python3
"""Build the beta review of what followed the committee's reports, at /science-and-tech-impact/.

Each report with a presentation (reports/<slug>.json) can have a reading in impact/<slug>.json:

  as_of     the date the reading was last checked (YYYY-MM-DD)
  headline  one or two sentences for the report's opening slide
  summary   a short paragraph on what changed
  credit    optional {quote, who, src}: someone in government or Parliament crediting the report
  awaiting  optional true: no government response yet (every recommendation is "awaiting")
  changes   [{d, when, what, src, recs, key?, dir?}] (dir "back" marks a move away from what was asked): dated policy changes; "key" is a short line for
            the cross-report slide of the biggest changes
  watch     things to watch next
  src       {key: [label, url]}: the sources that readings and changes cite by key
  recs      {n: {s, w, src, o?}}: a status, a note and source keys for every recommendation. Every
            reading marked done or part also has o = {v, t, src?, k?}: whether the problem behind the
            recommendation has gone away (v: solved, partly or not), why (t, a sentence or three),
            any extra sources, and for a solved problem a short label (k) for the summary slide.
            Every answered reading also has a = {k, due?, num?, who?}: what the recommendation mainly
            asks for (one of ASKS), and whether it sets a deadline, names a number to hit or names a
            body to act; the "What kind of ask gets acted on?" slide is built from these
  debate    optional, for a report the Lords has debated: {date, src (the Hansard transcript, as
            linked from the committee page), opened, minister, lede, asks [{ask, reply, since, s,
            recs, src, who?}], close}. Each ask is something pressed for in the debate (by the
            member who opened it unless "who" names others), with the Minister's reply and where it
            stands now; its recommendations are marked "Raised in the debate" on the scorecard.
  debate_scheduled  optional date of a Lords debate that is scheduled but not yet held

Statuses: done, part, accepted (shown as "Promised"), none, rejected, back, awaiting.

Three interactive slides (sort, flow and clock) draw every answered recommendation from the readings
and from impact_codes.json, which adds what the Government's response said, the size of the ask,
whether the response named work already under way, and when action came. That file explains its fields.
When a recommendation in a report with timings becomes done or part, add its timing there.

RUN_DATE below is the date of the last comprehensive run, shown as "when this analysis was run".
Change it only when every report has been re-read, not for a single correction.

The page is a beta, linked from the committee page (st_template.html) but asking search engines
not to index it. Words are in impact_template.html; the fonts come from /recommendations/fonts/
(written by recs_build.py). Standard library only.

  python3 impact_build.py --out site/science-and-tech-impact
  python3 impact_build.py --check
"""
import argparse
import datetime as dt
import glob
import html
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
TEMPLATE = os.path.join(HERE, "impact_template.html")
CODES_FILE = os.path.join(HERE, "impact_codes.json")
RUN_DATE = "2026-12-21"  # the last comprehensive run: update only when every report is re-read
# the slideshow of the analysis (what gets accepted and acted on, 2021 to 2026), linked from the opening slide
SLIDESHOW = "https://claude.ai/artifact/LmJfsN4VXuwVxWs7B3qsbs"
e = html.escape

# status code, label, colour (checked with the dataviz palette validator against #F3F5F4), meaning
STATUS = [
    ("done", "Done", "#13734F", "The change the committee asked for has happened."),
    ("part", "In part", "#56A86F", "Some of it has happened, or something close to it. This covers a wide range, from a first step to most of what was asked: the note beside each recommendation says which."),
    ("accepted", "Promised", "#3B7DD8", "The Government has committed to it, but it has not happened yet."),
    ("none", "No sign found", "#9AA5AD", "We found no action on it, and no clear refusal."),
    ("rejected", "Turned down", "#E2843F", "The Government said no, or chose a different course."),
    ("back", "Gone backwards", "#B42F2F", "Policy has moved the other way since the report."),
    ("awaiting", "Awaiting a response", None, "The Government has not responded yet."),
]
CODES = [s[0] for s in STATUS]
# For readings marked done or in part: has the problem behind the recommendation gone away?
OUTCOME = [
    ("solved", "Solved", "The problem the recommendation was meant to fix has been fixed, as far as the public record shows."),
    ("partly", "Partly solved", "The fix is in place or the problem is easing, but it has not gone away; often it is too early to tell."),
    ("not", "Not solved", "Something has been done, but the problem the committee identified is still there."),
]
OCODES = [o[0] for o in OUTCOME]
# what each answered recommendation mainly asks for (our classification), with an example of each
ASKS = [
    ("publish", "Publish, explain or clarify", "a timeline, a list of members"),
    ("research", "Research, review or monitor", "new research, a map"),
    ("plan", "Set a strategy, plan or target", "a land use strategy"),
    ("policy", "Change a policy, scheme or rule", "a business model, visa costs"),
    ("money", "Spend more or resource", "£2 billion, doctoral training"),
    ("practice", "Work differently", "coordinate, take more risks"),
    ("body", "Set up or reform a body or role", "a council, a champion"),
]
AKEYS = [a[0] for a in ASKS]
OLABEL = {o[0]: o[1] for o in OUTCOME}
# what the Government's response said about each recommendation (impact_codes.json)
RESPONSE = [
    ("accept", "Accepted"),
    ("partial", "In part or in principle"),
    ("already", "Already doing it"),
    ("note", "Noted, or will consider"),
    ("other", "Another route, or no answer"),
    ("reject", "Refused"),
]
RCODES = {"accept": "accept", "partial": "partial", "already": "already", "note": "note", "alt": "other", "none": "other", "reject": "reject"}
SIZES = [("s", "Small"), ("m", "Medium"), ("l", "Large")]
LABEL = {s[0]: s[1] for s in STATUS}
LOWER = {"done": "done", "part": "in part", "accepted": "promised", "none": "with no sign found",
         "rejected": "turned down", "back": "gone backwards", "awaiting": "awaiting a response"}
ICON = {
    "done": '<path d="M2.6 6.4l2.2 2.2 4.6-4.9" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/>',
    "part": '<circle cx="6" cy="6" r="3.6" fill="none" stroke="currentColor" stroke-width="1.4"/><path d="M6 2.4a3.6 3.6 0 0 1 0 7.2z" fill="currentColor"/>',
    "accepted": '<circle cx="6" cy="6" r="3.7" fill="none" stroke="currentColor" stroke-width="1.4"/><path d="M6 3.9V6l1.5 1" fill="none" stroke="currentColor" stroke-width="1.4" stroke-linecap="round"/>',
    "none": '<path d="M3 6h6" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"/>',
    "rejected": '<path d="M3.4 3.4l5.2 5.2M8.6 3.4l-5.2 5.2" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"/>',
    "back": '<path d="M6 2.6v6.6M3.3 6.6L6 9.3l2.7-2.7" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/>',
    "awaiting": '<circle cx="3" cy="6" r="1" fill="currentColor"/><circle cx="6" cy="6" r="1" fill="currentColor"/><circle cx="9" cy="6" r="1" fill="currentColor"/>',
}
# short names for the mosaic, the overview and the cross-report timeline
SHORT = {
    "nature-based-solutions": "Nature-based solutions",
    "science-and-technology-superpower": "Science superpower",
    "neglected-pollutants": "Light and noise",
    "long-duration-energy-storage": "Energy storage",
    "engineering-biology": "Engineering biology",
    "bleeding-to-death": "Bleeding to death",
    "rebuilding-forensic-science": "Forensic science",
    "innovation-in-the-nhs": "NHS innovation",
}
NUM = {1: "one", 2: "two", 3: "three", 4: "four", 5: "five", 6: "six", 7: "seven", 8: "eight", 9: "nine", 10: "ten",
       11: "eleven", 12: "twelve", 13: "thirteen", 14: "fourteen", 15: "fifteen", 16: "sixteen", 17: "seventeen",
       18: "eighteen", 19: "nineteen", 20: "twenty"}


def log(msg):
    print(msg, file=sys.stderr)


def month(iso):
    d = dt.date.fromisoformat(iso[:10])
    return d.strftime("%B %Y")


def day(iso):
    d = dt.date.fromisoformat(iso[:10])
    return f"{d.day} {d.strftime('%B %Y')}"


def plain(t):
    return re.sub(r"\s+", " ", (t or "").replace("•", " ")).strip()


def clip(t, lim=200):
    """The heart of a recommendation for the scorecard: its first sentence if that asks for
    something, otherwise the first sentence that does (the full text is a click away)."""
    t = re.sub(r"\s*•\s*", "; ", (t or "").replace("\n", " "))
    t = re.sub(r"\s+", " ", re.sub(r"[:;]\s*;\s*", lambda m: m.group(0)[0] + " ", t)).strip(" ;")
    sents = [x for x in re.split(r"(?<=[.;?])\s+(?=[A-Z“‘\"])", t) if x]
    asks = re.compile(r"\b(should|must|need to|needs to|recommend)", re.I)
    pick = 0
    if sents and not asks.search(sents[0]):
        for pat in (r"\bshould\b", r"\bmust\b", r"\b(need to|needs to|recommend)"):
            hit = next((i for i, x in enumerate(sents) if re.search(pat, x, re.I)), None)
            if hit is not None:
                pick = hit
                break
    s = sents[pick] if sents else t
    if s.endswith(":") or len(s) < 50:  # a list follows: show the start of it
        s = " ".join(sents[pick:pick + 3])
    lead = re.match(r"([^:]{0,40}):\s+(?=[A-Z])", s)
    if pick and lead and not asks.search(lead.group(1)):  # "As part of this: The Office should…"
        s = s[lead.end():]
    if len(s) > lim:
        s = s[:lim].rsplit(" ", 1)[0].rstrip(",;:") + "…"
    return s


def paras(t):
    """A recommendation's full text as paragraphs and bullet lists."""
    out, items = [], []
    for line in (t or "").split("\n"):
        line = line.strip()
        if not line:
            continue
        if line.startswith(("•", "o ")):
            items.append(line.lstrip("•o ").strip())
            continue
        if items:
            out.append("<ul>" + "".join(f"<li>{e(i)}</li>" for i in items) + "</ul>")
            items = []
        out.append(f"<p>{e(line)}</p>")
    if items:
        out.append("<ul>" + "".join(f"<li>{e(i)}</li>" for i in items) + "</ul>")
    return "".join(out)


def use(code):
    return f'<use href="#i-{code}"/>'


def symbols():
    """The status icons, once; chips and legends point at them."""
    return ('<svg width="0" height="0" style="position:absolute" aria-hidden="true" focusable="false">' +
            "".join(f'<symbol id="i-{k}" viewBox="0 0 12 12">{v}</symbol>' for k, v in ICON.items()) + "</svg>")


def chip(code, extra=""):
    return (f'<span class="st s-{code}"{extra}><svg class="ic" viewBox="0 0 12 12" aria-hidden="true" focusable="false">{use(code)}</svg>'
            f'{e(LABEL[code])}</span>')


def link(url, label):
    return f'<a href="{e(url)}" target="_blank" rel="noopener">{e(label)}</a>'


def motif_svg(rep):
    """The report's tile artwork, as drawn on the committee and career pages (st_build.MOTIFS)."""
    try:
        sys.path.insert(0, HERE)
        import st_build
        c = {**st_build.CARD_DEFAULT, **(rep.get("card") or {})}
        return st_build.MOTIFS.get(c["motif"], st_build.motif_bars)(rep["recs"], c), c
    except Exception as ex:  # the page still works without the art
        log(f"no tile art for {rep.get('title')}: {ex}")
        return "", None


# ---------------------------------------------------------------------------------------- data

def load_all():
    """Every report with a reading, oldest first, checked. Returns (reports, errors)."""
    reports, errs = [], []
    for path in sorted(glob.glob(os.path.join(HERE, "impact", "*.json"))):
        slug = os.path.splitext(os.path.basename(path))[0]
        rp = os.path.join(HERE, "reports", slug + ".json")
        if not os.path.exists(rp):
            errs.append(f"{slug}: no reports/{slug}.json")
            continue
        with open(rp, encoding="utf-8") as f:
            rep = json.load(f)
        with open(path, encoding="utf-8") as f:
            imp = json.load(f)
        errs += check(slug, rep, imp)
        reports.append({"slug": slug, "rep": rep, "imp": imp})
    reports.sort(key=lambda r: r["rep"]["published"])
    return reports, errs


def check(slug, rep, imp):
    errs = []
    for k in ("as_of", "headline", "summary", "changes", "watch", "src", "recs"):
        if k not in imp:
            errs.append(f"{slug}: missing {k}")
    if errs:
        return errs
    src = imp["src"]
    for k, v in src.items():
        if not (isinstance(v, list) and len(v) == 2 and str(v[1]).startswith("https://")):
            errs.append(f"{slug}: source {k} should be [label, https URL]")
    nums = sorted(r["n"] for r in rep["recs"] if r["kind"] == "rec")
    got = sorted(int(n) for n in imp["recs"])
    if nums != got:
        errs.append(f"{slug}: readings for {sorted(set(got) - set(nums))} have no recommendation; "
                    f"recommendations {sorted(set(nums) - set(got))} have no reading")
    for n, r in imp["recs"].items():
        if r.get("s") not in CODES:
            errs.append(f"{slug} rec {n}: unknown status {r.get('s')!r}")
        if r.get("s") != "awaiting" and not r.get("w"):
            errs.append(f"{slug} rec {n}: no note")
        for k in r.get("src", []):
            if k not in src:
                errs.append(f"{slug} rec {n}: unknown source {k}")
        a = r.get("a")
        if r.get("s") != "awaiting":
            if not isinstance(a, dict) or a.get("k") not in AKEYS:
                errs.append(f"{slug} rec {n}: needs a kind of ask (a.k)")
        o = r.get("o")
        if r.get("s") in ("done", "part"):
            if not isinstance(o, dict) or o.get("v") not in OCODES or not o.get("t"):
                errs.append(f"{slug} rec {n}: a reading marked {r.get('s')} needs a verdict on the problem (o.v, o.t)")
            else:
                for k in o.get("src", []):
                    if k not in src:
                        errs.append(f"{slug} rec {n}: verdict cites unknown source {k}")
                if o["v"] == "solved" and not o.get("k"):
                    errs.append(f"{slug} rec {n}: a solved problem needs a short label (o.k)")
        elif o:
            errs.append(f"{slug} rec {n}: only readings marked done or part carry a verdict")
        if imp.get("awaiting") and r.get("s") != "awaiting":
            errs.append(f"{slug} rec {n}: the report awaits a response, so every reading should be 'awaiting'")
    for c in imp["changes"]:
        if c.get("src") not in src:
            errs.append(f"{slug}: change {c.get('when')} cites unknown source {c.get('src')}")
        for n in c.get("recs", []):
            if str(n) not in imp["recs"]:
                errs.append(f"{slug}: change {c.get('when')} names recommendation {n}, which has no reading")
        try:
            dt.date.fromisoformat((c["d"] + "-01")[:10] if len(c["d"]) == 7 else c["d"])
        except Exception:
            errs.append(f"{slug}: change has a bad date {c.get('d')!r}")
    if imp.get("credit") and imp["credit"].get("src") not in src:
        errs.append(f"{slug}: credit cites unknown source")
    deb = imp.get("debate")
    if deb:
        for k in ("date", "src", "opened", "minister", "lede", "asks", "close"):
            if not deb.get(k):
                errs.append(f"{slug}: debate is missing {k}")
        if deb.get("src") not in src or "hansard.parliament.uk" not in src.get(deb.get("src"), ["", ""])[1]:
            errs.append(f"{slug}: the debate should cite its Hansard transcript")
        for i, a in enumerate(deb.get("asks", []), 1):
            for k in ("ask", "reply", "since"):
                if not a.get(k):
                    errs.append(f"{slug}: debate ask {i} has no {k}")
            if a.get("s") not in CODES:
                errs.append(f"{slug}: debate ask {i} has unknown status {a.get('s')!r}")
            for n in a.get("recs", []):
                if str(n) not in imp["recs"]:
                    errs.append(f"{slug}: debate ask {i} names recommendation {n}, which has no reading")
            for k in a.get("src", []):
                if k not in src:
                    errs.append(f"{slug}: debate ask {i} cites unknown source {k}")
    try:
        dt.date.fromisoformat(imp["as_of"])
    except Exception:
        errs.append(f"{slug}: bad as_of")
    return errs


def counts(imp):
    c = {k: 0 for k in CODES}
    for r in imp["recs"].values():
        c[r["s"]] += 1
    return c


def ocounts(imp):
    c = {k: 0 for k in OCODES}
    for r in imp["recs"].values():
        if r.get("o"):
            c[r["o"]["v"]] += 1
    return c


def ovs(code):
    """The verdict's small square: full, half or empty."""
    return f'<span class="vsw v-{code}" aria-hidden="true"></span>'


def tally_words(c):
    """'5 done, 18 in part and 1 gone backwards'"""
    bits = [f"{c[k]} {LOWER[k]}" for k in CODES if c[k]]
    return bits[0] if len(bits) == 1 else ", ".join(bits[:-1]) + " and " + bits[-1]


def bar(c, cls="bar"):
    total = sum(c.values()) or 1
    segs = "".join(f'<span class="seg s-{k}" style="flex-grow:{c[k]}" title="{e(LABEL[k])}: {c[k]}"></span>'
                   for k in CODES if c[k])
    return f'<div class="{cls}" role="img" aria-label="{e(tally_words(c))}">{segs}</div>'


def legend(c, slug=None):
    """Status counts as a legend; on a scorecard they are buttons that filter the table."""
    out = []
    for k in CODES:
        if not c[k]:
            continue
        inner = (f'<span class="sw s-{k}" aria-hidden="true"><svg viewBox="0 0 12 12" focusable="false">{use(k)}</svg></span>'
                 f'<span class="ll">{e(LABEL[k])}</span> <b>{c[k]}</b>')
        if slug:
            out.append(f'<button type="button" class="lg" data-f="{k}" aria-pressed="false">{inner}</button>')
        else:
            out.append(f'<span class="lg">{inner}</span>')
    return "".join(out)


# ---------------------------------------------------------------------------------------- slides

def slide_title(reports, tot, as_of):
    rows = []
    for r in reports:
        slug, rep, imp = r["slug"], r["rep"], r["imp"]
        c = counts(imp)
        cells = []
        for n in sorted(int(k) for k in imp["recs"]):
            s = imp["recs"][str(n)]["s"]
            cells.append(f'<a class="c s-{s}" href="#{slug}-r{n}" data-k="{slug}:{n}" tabindex="-1"></a>')
        year = rep["published"][:4]
        rows.append(f'<div class="mrow"><a class="mlab" href="#{slug}">{e(SHORT.get(slug, rep["title"]))} <span>{year}</span>'
                    f'<span class="vh">: {e(tally_words(c))}</span></a>'
                    f'<div class="cells" aria-hidden="true">{"".join(cells)}</div></div>')
    n_reports = len(reports)
    first, last = reports[0]["rep"]["published"][:4], reports[-1]["rep"]["published"][:4]
    return f'''<section class="slide s-title" id="start" data-tone="light" data-name="Start" aria-labelledby="h-start">
<div class="frame">
<div class="intro">
<h1 id="h-start">What followed</h1>
<p class="sub">{NUM.get(n_reports, n_reports).capitalize()} reports from the House of Lords Science and Technology Committee, {first} to {last}, and what has changed in policy since.</p>
<p class="caveat">This is a high-level, initial, non-comprehensive reading of the public record intended to help track the government responses and impacts of reports. However, it is not systematic and may miss out important developments. When policy moves the way a report recommended, that does not show the report caused it: government, other committees, campaigners and events all play a part.</p>
<p class="meta">Checked against government responses, policy papers and announcements up to {day(as_of)} when this analysis was run. A working page, not a Parliament publication.</p>
<div class="acts"><button type="button" class="btn primary" data-next>Start</button><a class="btn" href="#contents">Contents</a><a class="btn" href="{e(SLIDESHOW)}" target="_blank" rel="noopener">Slideshow: what gets acted on<span class="vh"> (opens in a new tab)</span></a></div>
</div>
<figure class="mosaic" id="mosaic" style="--cols:{max(len(r["imp"]["recs"]) for r in reports)}">
<figcaption class="mcap">Every recommendation, one square each, in the order the reports made them</figcaption>
{"".join(rows)}
<div class="legend">{legend(tot)}</div>
<p class="hint"><span class="mouse">Point at a square to read the recommendation and what followed; select it to open the report’s scorecard.</span><span class="touch">Tap a square to read the recommendation and what followed in the report’s scorecard.</span> <a href="#method">What the colours mean</a></p>
</figure>
</div>
</section>'''


def slide_key_changes(reports):
    n_back = 0
    by_year = {}
    for r in reports:
        for c in r["imp"]["changes"]:
            if c.get("key"):
                by_year.setdefault(c["d"][:4], []).append((c["d"], r, c))
    cols, weights = [], []
    for y in sorted(by_year):
        items = []
        for d, r, c in sorted(by_year[y], key=lambda x: x[0]):
            card = r["rep"].get("card") or {}
            back = c.get("dir") == "back"
            if back:
                n_back += 1
            dirl = (f'<span class="dir"><svg viewBox="0 0 12 12" aria-hidden="true" focusable="false">{ICON["back"]}</svg>Went the other way</span>' if back else "")
            items.append(f'<li{" class=\"back\"" if back else ""} style="--rh:{e(card.get("hi", "#fff"))}">{dirl}<span class="when">{e(c["when"].replace(" " + y, ""))}</span>'
                         f'<span class="what">{e(c["key"])}</span>'
                         f'<a class="who" href="#{r["slug"]}-since">{e(SHORT.get(r["slug"], r["rep"]["title"]))}</a></li>')
        wide = len(items) > 4
        cols.append(f'<div class="yr{" wide" if wide else ""}"><h3>{y}</h3><ol>{"".join(items)}</ol></div>')
        weights.append("2fr" if wide else "1fr")
    return f'''<section class="slide s-key" id="key" data-tone="dark" data-name="The biggest changes" aria-labelledby="h-key">
<div class="frame">
<h2 id="h-key">The biggest changes</h2>
<p class="lede">The moves in policy that most closely match what the committee asked for, and {NUM.get(n_back, n_back)} that went the other way, marked with a downward arrow.</p>
<div class="years" style="--yc:{" ".join(f"minmax(0,{w})" for w in weights)}">{"".join(cols)}</div>
</div>
</section>'''


def slide_overview(reports, tot):
    rows = []
    for r in reports:
        slug, rep, imp = r["slug"], r["rep"], r["imp"]
        c = counts(imp)
        n = sum(c.values())
        if imp.get("awaiting"):
            resp = f'Response due {day(rep["gr_due"])}' if rep.get("gr_due") else "Response awaited"
        else:
            gr = rep.get("gr") or {}
            lab = re.sub(r"^on\s+", "", gr.get("label", "")) if isinstance(gr, dict) else ""
            resp = f"Response {lab}" if lab else ""
        deb = imp.get("debate")
        debl = (f'<span>Debated {day(deb["date"])}</span>' if deb else
                f'<span>Debate due {day(imp["debate_scheduled"])}</span>' if imp.get("debate_scheduled") else "")
        rows.append(f'''<tr>
<th scope="row"><a href="#{slug}">{e(SHORT.get(slug, rep["title"]))}</a><span class="ot">{e(rep["title"])}</span></th>
<td class="od">{month(rep["published"])}<span>{e(resp)}</span>{debl}</td>
<td class="on">{n}</td>
<td class="ob">{bar(c)}<span class="ow">{e(tally_words(c))}</span></td>
</tr>''')
    n_all = sum(v for k, v in tot.items() if k != "awaiting")
    moved = tot["done"] + tot["part"]
    return f'''<section class="slide s-over" id="overview" data-tone="light" data-name="Report by report" aria-labelledby="h-over">
<div class="frame">
<div class="ohead">
<h2 id="h-over">Report by report</h2>
<p class="lede">Of {n_all} recommendations in the reports the Government has answered, {tot["done"]} have been done and {tot["part"]} done in part; {tot["accepted"]} are promised, {tot["rejected"]} were turned down and {tot["back"]} have gone backwards, and for {tot["none"]} we found no sign of action.</p>
</div>
<table class="over">
<thead><tr><th scope="col">Report</th><th scope="col">Published</th><th scope="col">Recommendations</th><th scope="col">What followed</th></tr></thead>
<tbody>{"".join(rows)}</tbody>
</table>
</div>
</section>'''


def slide_solved(reports, tot):
    """Done is not the same as solved: of the recommendations done or done in part, which problems have gone."""
    oc_all = {k: 0 for k in OCODES}
    rows, solved = [], []
    width = 0
    for r in reports:
        slug, rep, imp = r["slug"], r["rep"], r["imp"]
        if imp.get("awaiting"):
            continue
        oc = ocounts(imp)
        dp = sum(oc.values())
        width = max(width, dp)
        for k in OCODES:
            oc_all[k] += oc[k]
        cells = []
        order = {"solved": 0, "partly": 1, "not": 2}
        items = sorted(((int(n), x) for n, x in imp["recs"].items() if x.get("o")), key=lambda t: (order[t[1]["o"]["v"]], t[0]))
        for n, x in items:
            v = x["o"]["v"]
            cells.append(f'<a class="c v-{v}" href="#{slug}-r{n}" data-k="{slug}:{n}" tabindex="-1"></a>')
            if v == "solved":
                solved.append(f'<li><a href="#{slug}-r{n}">{e(x["o"]["k"])}</a> <span>{e(SHORT.get(slug, rep["title"]))}, {n}</span></li>')
        words = f'{oc["solved"]} solved, {oc["partly"]} partly solved and {oc["not"]} not solved, of {dp} done or in part'
        rows.append(f'<div class="mrow"><a class="mlab" href="#{slug}-recs">{e(SHORT.get(slug, rep["title"]))}'
                    f'<span class="vh">: {e(words)}</span></a>'
                    f'<div class="cells" aria-hidden="true">{"".join(cells)}</div>'
                    f'<span class="vn" aria-hidden="true">{oc["solved"]}<i>/{dp}</i></span></div>')
    dp_all = sum(oc_all.values())
    legend_ = "".join(f'<span class="lg">{ovs(k)}<span class="ll">{e(OLABEL[k])}</span> <b>{oc_all[k]}</b></span>' for k in OCODES)
    return f'''<section class="slide s-solved" id="solved" data-tone="light" data-name="Done is not solved" aria-labelledby="h-solved">
<div class="frame">
<div class="vhead">
<h2 id="h-solved">Done is not the same as solved</h2>
<p class="lede">The Government has done {tot["done"]} recommendations and done {tot["part"]} in part. For each of those {dp_all}, we asked whether the problem the committee identified has actually gone away. For {oc_all["solved"]} it has. {oc_all["partly"]} are partly solved: the fix is in place or the problem is easing. For {oc_all["not"]}, something was done but the problem remains.</p>
</div>
<div class="vbody">
<figure class="mosaic vmos" id="vmos" style="--cols:{width}">
<figcaption class="mcap">Each recommendation done or done in part, one square each, by whether its problem has gone</figcaption>
{"".join(rows)}
<div class="legend">{legend_}</div>
<p class="hint"><span class="mouse">Point at a square to read why; select it to open the report’s scorecard.</span><span class="touch">Tap a square to read why in the report’s scorecard.</span> The number is how many problems each report has seen solved.</p>
</figure>
<div class="vlist">
<h3>The {NUM.get(oc_all["solved"], oc_all["solved"])} problems solved</h3>
<ol>{"".join(solved)}</ol>
</div>
</div>
</div>
</section>'''


def pct(a, b):
    return round(100 * a / b) if b else 0


def ask_rows(items):
    """Counts for a group of answered recommendations: status counts, any action, done, solved, refused."""
    c = {k: 0 for k in CODES}
    for _, _, rd in items:
        c[rd["s"]] += 1
    n = len(items)
    acted = c["done"] + c["part"]
    solved = sum(1 for _, _, rd in items if (rd.get("o") or {}).get("v") == "solved")
    return {"c": c, "n": n, "acted": acted, "done": c["done"], "solved": solved, "neg": c["rejected"] + c["back"]}


def slide_asks(reports):
    """What kind of ask gets acted on: answered recommendations by what they ask for, and how SMART they are."""
    items = []  # (report, n, reading)
    for r in reports:
        if r["imp"].get("awaiting"):
            continue
        for n, rd in r["imp"]["recs"].items():
            items.append((r, int(n), rd))
    N = len(items)
    tot_solved = sum(1 for _, _, rd in items if (rd.get("o") or {}).get("v") == "solved")

    def caption(g):
        return (f'{pct(g["acted"], g["n"])}% some action, {pct(g["done"], g["n"])}% done in full'
                + (f', {g["solved"]} solved' if g["solved"] else ", none solved"))

    def which(group):
        by = {}
        for r, n, _ in sorted(group, key=lambda x: (reports.index(x[0]), x[1])):
            by.setdefault(r["slug"], []).append(f'<a href="#{r["slug"]}-r{n}">{n}</a>')
        lis = "".join(f'<li><span>{e(SHORT[slug])}</span> {" ".join(ns)}</li>' for slug, ns in by.items())
        return f'<details class="which"><summary>Which ones</summary><ul>{lis}</ul></details>'

    kinds = []
    for k, lab, ex in ASKS:
        group = [x for x in items if x[2]["a"]["k"] == k]
        kinds.append((k, lab, ex, group, ask_rows(group)))
    kinds.sort(key=lambda t: -t[4]["acted"] / t[4]["n"])
    rows = "".join(f'''<tr>
<th scope="row"><span class="ak">{e(lab)}</span><span class="ax">For example, {e(ex)}</span></th>
<td class="an">{g["n"]}</td>
<td class="ab">{bar(g["c"])}<span class="ow">{caption(g)}</span>{which(group)}</td>
</tr>''' for k, lab, ex, group, g in kinds)

    def pair(flag, yes, no):
        out = []
        for lab, group in ((yes, [x for x in items if x[2]["a"].get(flag)]), (no, [x for x in items if not x[2]["a"].get(flag)])):
            g = ask_rows(group)
            out.append((lab, group, g))
        return out
    due = pair("due", "Sets a deadline", "No deadline")
    num = pair("num", "Names a number to hit", "No number")
    who = pair("who", "Names a body to act", "Leaves it to ‘the Government’")
    srows = []
    for grp in (due, num, who):
        for i, (lab, group, g) in enumerate(grp):
            srows.append(f'''<tr class="{"p1" if i == 0 else "p2"}">
<th scope="row"><span class="ak">{e(lab)}</span></th>
<td class="an">{g["n"]}</td>
<td class="ab">{bar(g["c"])}<span class="ow">{caption(g)}</span>{which(group) if i == 0 else ""}</td>
</tr>''')
    both = [x for x in items if x[2]["a"].get("due") and x[2]["a"].get("num")]

    # the words below make claims about the data: fail the build if they stop being true
    best, worst = kinds[0], kinds[-1]
    gd_y, gd_n = due[0][2], due[1][2]
    gn_y, gn_n = num[0][2], num[1][2]
    gw_y, gw_n = who[0][2], who[1][2]
    claims = {
        "publishing fares best": best[0] == "publish",
        "none of the publishing asks turned down": best[4]["neg"] == 0,
        "a body fares worst": worst[0] == "body",
        "numbers: none done in full": gn_y["done"] == 0,
        "numbers: most saw some action": gn_y["acted"] * 2 > gn_y["n"],
        "deadlines: no more action": gd_y["acted"] / gd_y["n"] <= gd_n["acted"] / gd_n["n"],
        "deadlines: more refusals": gd_y["neg"] / gd_y["n"] > gd_n["neg"] / gd_n["n"],
        "both: two, neither done": len(both) == 2 and all(x[2]["s"] != "done" for x in both),
        "named body: little difference": abs(gw_y["acted"] / gw_y["n"] - gw_n["acted"] / gw_n["n"]) < 0.1,
    }
    bad = [k for k, v in claims.items() if not v]
    if bad:
        raise ValueError("the asks slide's words no longer match the data: " + "; ".join(bad))
    bothl = " and ".join(f'<a href="#{r["slug"]}-r{n}">{e(SHORT[r["slug"]])} {n}</a>' for r, n, _ in both)
    rep_by = {r["slug"]: ask_rows([x for x in items if x[0] is r]) for r in reports if not r["imp"].get("awaiting")}
    hi = max(rep_by, key=lambda k: rep_by[k]["acted"] / rep_by[k]["n"])
    lo = min(rep_by, key=lambda k: rep_by[k]["acted"] / rep_by[k]["n"])
    year = {r["slug"]: r["rep"]["published"][:4] for r in reports}
    return f'''<section class="slide s-asks" id="asks" data-tone="light" data-name="What gets acted on" aria-labelledby="h-asks">
<div class="frame">
<div class="vhead">
<h2 id="h-asks">What kind of ask gets acted on?</h2>
<p class="lede">We sorted the {N} answered recommendations by what each mainly asks for. Asks to {best[1][0].lower() + best[1][1:]} fare best: {pct(best[4]["acted"], best[4]["n"])}% saw at least some action, none was turned down, and they include {NUM.get(best[4]["solved"], best[4]["solved"])} of the {NUM.get(tot_solved, tot_solved)} problems solved. Asks to {worst[1][0].lower() + worst[1][1:]} fare worst: {pct(worst[4]["acted"], worst[4]["n"])}% saw any action, and {pct(worst[4]["neg"], worst[4]["n"])}% were turned down or reversed.</p>
</div>
<div class="abody">
<div>
<h3>By what the recommendation asks for</h3>
<table class="atab">
<thead><tr><th scope="col">The ask</th><th scope="col">Number</th><th scope="col">What followed</th></tr></thead>
<tbody>{rows}</tbody>
</table>
<div class="legend">{legend(ask_rows(items)["c"])}</div>
</div>
<div>
<h3>Are they SMART?</h3>
<p class="anote">Few are. {NUM.get(gn_y["n"], str(gn_y["n"])).capitalize()} name a number to hit: most saw some movement, but none was met in full. {NUM.get(gd_y["n"], str(gd_y["n"])).capitalize()} set a deadline: they were no more likely to see action than the rest, and more likely to be turned down. Only two do both, {bothl}, and neither has been met. Naming who should act made little difference.</p>
<table class="atab smart">
<thead><tr><th scope="col"><span class="vh">The recommendation</span></th><th scope="col">Number</th><th scope="col">What followed</th></tr></thead>
<tbody>{"".join(srows)}</tbody>
</table>
<p class="meta">Our own classification, by each recommendation’s main ask; many ask for several things, and small groups move a lot with one or two readings. The report matters at least as much as the kind of ask: {pct(rep_by[hi]["acted"], rep_by[hi]["n"])}% of the {year[hi]} {e(SHORT[hi].lower() if hi != "bleeding-to-death" else SHORT[hi])} report’s recommendations saw some action, against {pct(rep_by[lo]["acted"], rep_by[lo]["n"])}% of the {year[lo]} {e(SHORT[lo].lower())} report’s, which has had less time.</p>
</div>
</div>
</div>
</section>'''


# ------------------------------------------------------------------- the three interactive slides

def load_codes(reports):
    """impact_codes.json, checked against the readings. Returns (rows, timed, errors): one row for every
    answered recommendation, and the reports whose timings are coded."""
    with open(CODES_FILE, encoding="utf-8") as f:
        codes = json.load(f)
    rows, timed, errs = [], [], []
    for r in reports:
        slug, imp = r["slug"], r["imp"]
        if imp.get("awaiting"):
            continue
        c = codes.get(slug)
        if not c:
            errs.append(f"{slug}: no codes in impact_codes.json")
            continue
        has_t = any("t" in x for x in c["recs"].values())
        if has_t:
            obs = (dt.date.fromisoformat(RUN_DATE) - dt.date.fromisoformat(c["response"])).days / 30.44
            timed.append({"slug": slug, "name": SHORT.get(slug, r["rep"]["title"]), "obs": round(obs, 1)})
        for n in sorted(imp["recs"], key=int):
            rd, x = imp["recs"][n], c["recs"].get(n)
            if not x or x.get("r") not in RCODES:
                errs.append(f"{slug} rec {n}: impact_codes.json needs what the response said (r)")
                continue
            acted = rd["s"] in ("done", "part")
            t = x.get("t") if acted else None
            if has_t and acted and not t:
                errs.append(f"{slug} rec {n}: marked {rd['s']}, so impact_codes.json needs its timing (t)")
            rows.append([f"{slug}:{n}", rd["a"]["k"], RCODES[x["r"]], rd["s"], (rd.get("o") or {}).get("v", ""),
                         x.get("z", ""), x.get("v", ""), t or ""])
    return rows, timed, errs


def sort_groups(rows, reports):
    """The ways to sort the squares: [key, button, index into a row, [[value, label], ...]]."""
    coded = [r for r in rows if r[5]]
    none = " and ".join(sorted({SHORT[r[0].split(":")[0]] for r in rows if not r[5]}))
    blank = [["", f"Not coded ({none})"]] if len(coded) < len(rows) else []
    slugs = [r["slug"] for r in reports if not r["imp"].get("awaiting")]
    return [
        ["resp", "The response", 2, [[k, l] for k, l in RESPONSE]],
        ["ask", "Kind of ask", 1, [[k, l] for k, l, _ in ASKS]],
        ["rep", "Report", 0, [[x, SHORT.get(x, x)] for x in slugs]],
        ["later", "What followed", 3, [[k, LABEL[k]] for k in CODES if k != "awaiting"]],
        ["size", "Size of the ask", 5, [[k, l] for k, l in SIZES] + blank],
        ["veh", "Work already under way", 6, [[1, "Response named a scheme, strategy or Budget under way"], [0, "It did not"]] + blank],
    ]


def slide_sort(rows, groups):
    c = {k: sum(1 for r in rows if r[3] == k) for k in CODES}
    cells = "".join(f'<a class="c s-{r[3]}" href="#{r[0].replace(":", "-r")}" data-k="{r[0]}" data-i="{i}" tabindex="-1"></a>' for i, r in enumerate(rows))
    btns = "".join(f'<button type="button" class="opt" data-by="{k}" aria-pressed="{"true" if i == 0 else "false"}">{e(l)}</button>'
                   for i, (k, l, _, _) in enumerate(groups))
    return f'''<section class="slide s-sort" id="sort" data-tone="light" data-name="Sort them yourself" aria-labelledby="h-sort">
<div class="frame">
<div class="vhead">
<h2 id="h-sort">Sort them yourself</h2>
<p class="lede">Every recommendation the Government has answered, all {len(rows)}, one square each. Choose how to group them and watch where each colour collects. <span class="mouse">Point at a square to read it; select it to open the report’s scorecard.</span><span class="touch">Tap a square to read it in the report’s scorecard.</span></p>
</div>
<div class="tools"><div class="opts" id="by" role="group" aria-label="Group by">{btns}</div><label class="find"><span class="vh">Find recommendations that mention</span><input type="search" id="find" placeholder="Find, such as hydrogen" autocomplete="off"></label><span class="found" id="found" aria-live="polite"></span></div>
<div class="sq cells" id="sq">{cells}</div>
<div class="legend">{legend(c)}</div>
<p class="meta"><span id="sqnote"></span> What the response said, the size of the ask and whether work was under way are our own reading, made with AI and not double-checked.</p>
</div>
</section>'''


def slide_flow(rows):
    c = {k: sum(1 for r in rows if r[3] == k) for k in CODES}
    return f'''<section class="slide s-flow" id="flow" data-tone="light" data-name="From ask to outcome" aria-labelledby="h-flow">
<div class="frame">
<div class="vhead">
<h2 id="h-flow">Follow any group from ask to outcome</h2>
<p class="lede">Each strand runs from what was asked, through what the Government said in its response, to what followed and whether the problem has gone. Select any step to trace only the recommendations that went through it.</p>
</div>
<div class="tools"><p class="say" id="say" aria-live="polite"></p><button type="button" class="opt" id="flowall" hidden>Show all {len(rows)}</button></div>
<div class="flowbox" id="flowbox"></div>
<div class="legend">{legend(c)}</div>
<p class="meta"><span class="swipe">Swipe the chart sideways to see it all. </span>Whether the problem has gone is judged only for recommendations done or done in part. What the response said is our own reading, made with AI and not double-checked.</p>
</div>
</section>'''


def slide_clock(rows, timed):
    slugs = {t["slug"] for t in timed}
    c = {k: sum(1 for r in rows if r[3] == k and r[0].split(":")[0] in slugs) for k in CODES}
    top = int(max(t["obs"] for t in timed) + 1)
    panels = "".join(f'<div class="pn"><h3>{e(t["name"])}<span id="pc{i}"></span></h3><svg data-p="{i}" role="img" aria-label="{e(t["name"])}: when each recommendation saw action"></svg></div>'
                     for i, t in enumerate(timed))
    return f'''<section class="slide s-clock" id="clock" data-tone="light" data-name="When action came" aria-labelledby="h-clock">
<div class="frame">
<div class="vhead">
<h2 id="h-clock">Press play to see when action came</h2>
<p class="lede">The Government has two months to respond to a report. Much of what follows takes longer. For the {NUM.get(len(timed), len(timed))} reports up to 2024, each row is a recommendation and the clock starts at the response: an open dot is the first step after it, a filled one the step that brought it to where it stands now.</p>
</div>
<div class="tools clk"><button type="button" class="btn primary" id="play">Play</button><label class="vh" for="mth">Months after the response</label><input type="range" id="mth" min="0" max="{top}" step="1" value="{top}"><p class="say" id="now"></p></div>
<div class="pns" id="pns">{panels}</div>
<div class="legend">{legend(c)}<span class="lg"><span class="lk open"></span>First step</span><span class="lg"><span class="lk dash"></span>No action</span><span class="lg"><span class="lk ahead"></span>After {day(RUN_DATE)}</span></div>
<p class="meta">Dots left of the line were already in hand at the response. Months come from the dates in our notes, read with AI and not double-checked, so treat them as approximate.</p>
</div>
</section>'''


def slide_contents(reports, nums):
    """Contents: the cross-report slides, then each report and its slides, with slide numbers."""
    def num(i):
        return f'<span class="cnum">{nums[i]}</span>' if i in nums else ""
    n_back = sum(1 for r in reports for c in r["imp"]["changes"] if c.get("key") and c.get("dir") == "back")
    across = [
        ("key", "The biggest changes", f"The moves that most closely match what was asked, and {NUM.get(n_back, n_back)} the other way"),
        ("overview", "Report by report", "Every report, what it asked and what followed"),
        ("solved", "Done is not the same as solved", "Which problems have actually gone away"),
        ("asks", "What kind of ask gets acted on?", "Publishing, plans, money, new bodies; and are they SMART?"),
        ("sort", "Sort them yourself", "Regroup every recommendation, or search them"),
        ("flow", "Follow any group from ask to outcome", "What was asked, what the Government said, what followed"),
        ("clock", "Press play to see when action came", "How long after the response each step took"),
    ]
    alist = "".join(f'<li><a href="#{i}">{num(i)}<span class="ct">{e(t)}</span><span class="cd">{e(d)}</span></a></li>'
                    for i, t, d in across if i in nums)
    rlist = []
    for k, r in enumerate(reports, 1):
        slug, rep, imp = r["slug"], r["rep"], r["imp"]
        card = rep.get("card") or {}
        subs = []
        for sid, lab in ((f"{slug}-since", "What changed"), (f"{slug}-debate", "In the debate"), (f"{slug}-recs", "Every recommendation")):
            if sid in nums:
                subs.append(f'<a href="#{sid}">{e(lab)}</a>')
        if imp.get("awaiting"):
            subs.append('<span class="aw">Awaiting a response</span>')
        rlist.append(f'''<li style="--rh:{e(card.get("hi", "#16232E"))}">
<a class="cr" href="#{slug}">{num(slug)}<span class="ct">{e(SHORT.get(slug, rep["title"]))} <span class="cy">{rep["published"][:4]}</span></span><span class="cd">{e(rep["title"])}</span></a>
<p class="csub">{"".join(subs)}</p>
</li>''')
    return f'''<section class="slide s-toc" id="contents" data-tone="light" data-name="Contents" aria-labelledby="h-toc">
<div class="frame">
<div class="cleft">
<h2 id="h-toc">Contents</h2>
<p class="lede">Start with the picture across all {NUM.get(len(reports), len(reports))} reports, or go straight to one. The numbers are the slide numbers shown at the bottom of the screen.</p>
<h3>Across the reports</h3>
<ol class="clist">{alist}</ol>
<h3>And finally</h3>
<ol class="clist"><li><a href="#method">{num("method")}<span class="ct">How to read this</span><span class="cd">What each status and verdict means</span></a></li></ol>
</div>
<div class="cright">
<h3>The reports</h3>
<ol class="clist creps">{"".join(rlist)}</ol>
</div>
</div>
</section>'''


def slide_opener(r, i, n_reports):
    slug, rep, imp = r["slug"], r["rep"], r["imp"]
    card = {**{"bg": "#16232E", "fg": "#E8EEF1", "mute": "#9FB0BC", "hi": "#FF4FA3"}, **(rep.get("card") or {})}
    svg, _ = motif_svg(rep)
    c = counts(imp)
    n = sum(c.values())
    nall = len(rep["recs"])
    gr = rep.get("gr") or {}
    if imp.get("awaiting"):
        due = day(rep["gr_due"]) if rep.get("gr_due") else "soon"
        resp = f"The Government’s response is due by {due}."
    else:
        lab = gr.get("label", "") if isinstance(gr, dict) else ""
        resp = f"The Government responded {e(lab)}." if lab else ""
    credit = ""
    if imp.get("credit"):
        cr = imp["credit"]
        url = imp["src"][cr["src"]][1]
        credit = (f'<blockquote class="credit"><p>“{e(cr["quote"])}”</p>'
                  f'<footer>{link(url, cr["who"])}</footer></blockquote>')
    debated = (f'Debated in the Lords on {day(imp["debate"]["date"])}. ' if imp.get("debate") else
               f'A Lords debate is scheduled for {day(imp["debate_scheduled"])}. ' if imp.get("debate_scheduled") else "")
    oc = ocounts(imp)
    dp = sum(oc.values())
    sol = oc["solved"]
    solved = ("" if not dp else
              f' Of the {dp} done or done in part, none has yet solved the problem behind it.' if not sol else
              f' Of the {dp} done or done in part, {sol} {"has" if sol == 1 else "have"} solved the problem behind {"it" if sol == 1 else "them"}.')
    tally = (f'{n} recommendations: {e(tally_words(c))}.{solved}' if not imp.get("awaiting")
             else f'{n} recommendations, all awaiting a response.')
    style = (f'--bg:{card["bg"]};--fg:{card["fg"]};--mute:{card["mute"]};--hi:{card.get("link", card["hi"])};'
             f'--line:color-mix(in srgb,{card["fg"]} 18%,{card["bg"]})')
    art = (f'<figure class="art"><svg viewBox="0 0 480 212" aria-hidden="true" focusable="false">{svg}</svg>'
           f'<figcaption>The report’s tile from the rest of the site: one mark for each of its {nall} numbered conclusions and recommendations.</figcaption></figure>') if svg else ""
    deck = f"../recommendations/{slug}/"
    more = ""
    if imp.get("awaiting"):
        themes = []
        for p in rep["priorities"]:
            k = sum(1 for x in rep["recs"] if x["kind"] == "rec" and x.get("pri") == p["id"])
            if k:
                themes.append(f'<li><b>{k}</b> {e(p["title"])}</li>')
        watch = "".join(f"<li>{e(w)}</li>" for w in imp["watch"])
        more = (f'<div class="await"><h3>Its recommendations, by theme</h3><ul class="themes">{"".join(themes)}</ul>'
                f'<h3>What to watch for in the response</h3><ul class="watch">{watch}</ul></div>')
    return f'''<section class="slide s-open{" s-await" if imp.get("awaiting") else ""}" id="{slug}" data-tone="report" style="{style}" data-name="{e(SHORT.get(slug, rep["title"]))}" aria-labelledby="h-{slug}">
<div class="frame">
<div class="otext">
<p class="kicker">Report {i} of {n_reports}, {month(rep["published"])}</p>
<h2 id="h-{slug}">{e(rep["title"])}</h2>
<p class="head">{e(imp["headline"])}</p>
<p class="meta">{e(rep.get("paper", ""))}. {"" if imp.get("awaiting") else resp + " "}{debated}{tally}</p>
{credit}
<div class="acts">{'<button type="button" class="btn primary" data-next>What changed</button>' if not imp.get("awaiting") else ""}<a class="btn" href="{deck}">The report in brief</a></div>
</div>
{art}
{more}
</div>
</section>'''


def slide_since(r):
    slug, rep, imp = r["slug"], r["rep"], r["imp"]
    c = counts(imp)
    src = imp["src"]
    items = []
    for ch in sorted(imp["changes"], key=lambda x: x["d"]):
        lab, url = src[ch["src"]]
        recs = "".join(f'<a class="rn" href="#{slug}-r{n}" data-row="{slug}-r{n}">{n}</a>' for n in ch.get("recs", []))
        rl = f'<span class="rl"><span class="vh">Recommendations</span>{recs}</span>' if recs else ""
        items.append(f'<li><p class="wh"><span class="when">{e(ch["when"])}</span>{rl}</p>'
                     f'<p class="what">{e(ch["what"])} <span class="sl">{link(url, lab)}</span></p></li>')
    watch = "".join(f"<li>{e(w)}</li>" for w in imp["watch"])
    short = SHORT.get(slug, rep["title"])
    return f'''<section class="slide s-since" id="{slug}-since" data-tone="light" data-name="{e(short)}: what changed" aria-labelledby="h-{slug}-since">
<div class="frame">
<div class="left">
<p class="kicker">{e(short)}</p>
<h2 id="h-{slug}-since">What changed</h2>
<p class="lede">{e(imp["summary"])}</p>
<div class="tallies">{bar(c, "bar big")}<div class="legend">{legend(c)}</div></div>
<h3>What to watch</h3>
<ul class="watch">{watch}</ul>
<p class="acts"><a class="btn" href="#{slug}-recs">Every recommendation</a></p>
</div>
<ol class="tl{" dense" if len(items) > 7 else ""}{" denser" if len(items) > 9 else ""}">{"".join(items)}</ol>
</div>
</section>'''


def slide_recs(r):
    slug, rep, imp = r["slug"], r["rep"], r["imp"]
    c = counts(imp)
    src = imp["src"]
    recs = {x["n"]: x for x in rep["recs"] if x["kind"] == "rec"}
    raised = {n for a in (imp.get("debate") or {}).get("asks", []) for n in a.get("recs", [])}
    oc = {k: 0 for k in OCODES}
    pri = [p for p in rep["priorities"]]
    known = {p["id"] for p in pri}
    groups = []
    for p in pri + [{"id": None, "title": "Other recommendations"}]:
        ns = sorted(n for n, x in recs.items() if (x.get("pri") == p["id"] if p["id"] else x.get("pri") not in known))
        if not ns:
            continue
        gc = {k: 0 for k in CODES}
        rows = []
        for n in ns:
            rd = imp["recs"][str(n)]
            gc[rd["s"]] += 1
            full = plain(recs[n]["text"])
            short = clip(recs[n]["text"])
            more = (f'<details><summary>Read it in full</summary>{paras(recs[n]["text"])}</details>'
                    if short != full else "")
            o = rd.get("o")
            keys = list(dict.fromkeys(rd.get("src", []) + ((o or {}).get("src") or [])))
            sl = ", ".join(link(src[k][1], src[k][0]) for k in keys)
            if o:
                oc[o["v"]] += 1
            out = (f'<p class="out">{ovs(o["v"])}<b>{e(OLABEL[o["v"]])}.</b> {e(o["t"])}</p>' if o else "")
            deb = n in raised
            rows.append(f'''<tr id="{slug}-r{n}" class="r s-{rd["s"]}" data-s="{rd["s"]}"{f' data-o="{o["v"]}"' if o else ""}{' data-deb="1"' if deb else ""}>
<td class="n">{n}</td>
<td class="t"><p>{e(short)}</p>{more}</td>
<td class="s">{chip(rd["s"])}{f'<a class="deb" href="#{slug}-debate">Raised in the debate</a>' if deb else ""}</td>
<td class="w"><p>{e(rd["w"])}</p>{out}{f'<p class="src">{sl}</p>' if sl else ""}</td>
</tr>''')
        groups.append(f'''<tbody class="grp" data-pri="{e(p["id"] or "other")}">
<tr class="gh"><th colspan="4" scope="colgroup"><span class="gt">{e(p["title"])}</span>{bar(gc, "bar mini")}<span class="gn">{len(ns)}</span></th></tr>
{"".join(rows)}
</tbody>''')
    short = SHORT.get(slug, rep["title"])
    n = sum(c.values())
    ofilters = "".join(f'<button type="button" class="lg of" data-f="o:{k}" aria-pressed="false">{ovs(k)}<span class="ll">{e(OLABEL[k])}</span> <b>{oc[k]}</b></button>'
                       for k in OCODES if oc[k])
    if ofilters:
        ofilters = f'<span class="fbreak" aria-hidden="true"></span><span class="fl">The problem:</span>{ofilters}'
    return f'''<section class="slide s-recs" id="{slug}-recs" data-tone="light" data-name="{e(short)}: every recommendation" aria-labelledby="h-{slug}-recs">
<div class="frame">
<div class="rhead">
<div><p class="kicker">{e(short)}</p>
<h2 id="h-{slug}-recs">Every recommendation</h2>
<p class="lede">All {n} of the report’s recommendations, by theme, with what we found and where. For those done or done in part, we also say whether the problem itself has been solved.</p></div>
<div class="filters" role="group" aria-label="Show only">{legend(c, slug)}{f'<button type="button" class="lg debf" data-f="deb" aria-pressed="false">Raised in the debate <b>{len(raised)}</b></button>' if raised else ""}{ofilters}<button type="button" class="lg clear" data-f="" hidden>Show all</button></div>
</div>
<table class="sc">
<colgroup><col class="cn"><col class="ct"><col class="cs"><col class="cw"></colgroup>
<thead><tr><th scope="col"><span class="vh">Number</span></th><th scope="col">The recommendation</th><th scope="col">Status</th><th scope="col">What we found</th></tr></thead>
{"".join(groups)}
</table>
<p class="none-shown" hidden>No recommendations match. <button type="button" class="lnk" data-f="">Show all</button></p>
</div>
</section>'''


def slide_debate(r):
    slug, rep, imp = r["slug"], r["rep"], r["imp"]
    deb = imp["debate"]
    src = imp["src"]
    lab, url = src[deb["src"]]
    rows = []
    for a in deb["asks"]:
        recs = "".join(f'<a class="rn" href="#{slug}-r{n}">{n}</a>' for n in a.get("recs", []))
        sl = ", ".join(link(src[k][1], src[k][0]) for k in a.get("src", []))
        rows.append(f'''<tr class="r s-{a["s"]}">
<td class="t"><p>{e(a["ask"])}</p>{f'<p class="by">Raised by {e(a["who"])}</p>' if a.get("who") else ""}{f'<p class="rl"><span class="vh">Recommendations</span>{recs}</p>' if recs else ""}</td>
<td class="w"><p>{e(a["reply"])}</p></td>
<td class="w now">{chip(a["s"])}<p>{e(a["since"])}</p>{f'<p class="src">{sl}</p>' if sl else ""}</td>
</tr>''')
    short = SHORT.get(slug, rep["title"])
    return f'''<section class="slide s-deb" id="{slug}-debate" data-tone="light" data-name="{e(short)}: in the debate" aria-labelledby="h-{slug}-debate">
<div class="frame">
<div class="dhead">
<div><p class="kicker">{e(short)}</p>
<h2 id="h-{slug}-debate">In the debate</h2></div>
<div><p class="lede">{e(deb["lede"])}</p>
<p class="meta">{day(deb["date"])}. Opened by {e(deb["opened"])}; the reply came from {e(deb["minister"])}. {link(url, "Read the debate in Hansard")}</p></div>
</div>
<table class="sc db">
<colgroup><col class="da"><col class="dr"><col class="dn"></colgroup>
<thead><tr><th scope="col">Pressed for in the debate</th><th scope="col">The Minister said</th><th scope="col">Where it stands now</th></tr></thead>
<tbody>{"".join(rows)}</tbody>
</table>
<p class="close">{e(deb["close"])}</p>
</div>
</section>'''


def slide_end(as_of):
    defs = "".join(f'<div><dt>{chip(k)}</dt><dd>{e(d)}</dd></div>' for k, _, _, d in STATUS)
    odefs = "".join(f'<div><dt><span class="ov">{ovs(k)}{e(lab)}</span></dt><dd>{e(d)}</dd></div>' for k, lab, d in OUTCOME)
    return f'''<section class="slide s-end" id="method" data-tone="light" data-name="How to read this" aria-labelledby="h-method">
<div class="frame">
<div>
<h2 id="h-method">How to read this</h2>
<p class="lede">Each reading starts from the Government’s response, then follows the recommendation through later policy papers, legislation, budgets, regulators’ decisions and announcements. Sources are linked beside every reading.</p>
<p class="lede">Where the Lords has debated a report, a slide sets out what was pressed for in the debate, mostly by the Committee’s chair, what the Minister said and where each point stands now, from the Hansard record. Those recommendations are marked on the scorecard.</p>
<p class="meta">Readings are as of {day(as_of)}, when this analysis was run. Recommendations are numbered as in each report; conclusions are not scored.</p>
</div>
<div class="dcol">
<dl class="defs">{defs}</dl>
<p class="dlh">For every recommendation done or done in part, we also ask whether the problem behind it has gone away:</p>
<dl class="defs odefs">{odefs}</dl>
</div>
</div>
</section>'''


# ---------------------------------------------------------------------------------------- page

def tip_data(reports):
    """For the mosaic's tooltips: the start of each recommendation, its status and note."""
    out = {}
    for r in reports:
        slug, rep, imp = r["slug"], r["rep"], r["imp"]
        recs = {x["n"]: x for x in rep["recs"] if x["kind"] == "rec"}
        for n, rd in imp["recs"].items():
            o = rd.get("o") or {}
            out[f"{slug}:{n}"] = [SHORT.get(slug, rep["title"]), int(n), rd["s"], clip(recs[int(n)]["text"], 150), rd.get("w", ""),
                                  o.get("v", ""), o.get("t", "")]
    return out


def build(out):
    reports, errs = load_all()
    if errs:
        return None, errs
    if not reports:
        return None, ["no readings in impact/"]
    tot = {k: 0 for k in CODES}
    for r in reports:
        for k, v in counts(r["imp"]).items():
            tot[k] += v
    as_of = RUN_DATE
    try:
        asks = slide_asks(reports)
    except ValueError as x:
        return None, [str(x)]
    rows, timed, errs = load_codes(reports)
    if errs:
        return None, errs
    groups = sort_groups(rows, reports)
    slides = [slide_title(reports, tot, as_of), slide_key_changes(reports), slide_overview(reports, tot), slide_solved(reports, tot), asks,
              slide_sort(rows, groups), slide_flow(rows), slide_clock(rows, timed)]
    for i, r in enumerate(reports, 1):
        slides.append(slide_opener(r, i, len(reports)))
        if not r["imp"].get("awaiting"):
            slides.append(slide_since(r))
            if r["imp"].get("debate"):
                slides.append(slide_debate(r))
            slides.append(slide_recs(r))
    slides.append(slide_end(as_of))
    ids = [re.search(r'id="([^"]+)" data-tone', x).group(1) for x in slides]
    ids.insert(1, "contents")
    nums = {sid: i for i, sid in enumerate(ids, 1)}
    slides.insert(1, slide_contents(reports, nums))
    status_css = "".join(f".s-{k}{{--sc:{col}}}" for k, _, col, _ in STATUS if col)
    data = {"tips": tip_data(reports), "labels": LABEL, "olabels": OLABEL, "lower": LOWER, "codes": CODES[:-1],
            "rows": rows, "timed": timed, "groups": groups, "resp": RESPONSE, "asks": [[k, l] for k, l, _ in ASKS],
            "outcomes": [[k, l] for k, l, _ in OUTCOME], "asof": day(as_of)}
    with open(TEMPLATE, encoding="utf-8") as f:
        page = f.read()
    fills = {"<!--SLIDES-->": symbols() + "\n" + "\n\n".join(slides), "/*__STATUSCSS__*/": status_css,
             "__DATA__": json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/"),
             "__FONTS__": "../recommendations/fonts/"}
    for k, v in fills.items():
        if k not in page:
            return None, [f"template has no {k}"]
        page = page.replace(k, v)
    if re.search(r"__[A-Z]+__|<!--[A-Z]+-->", page):
        return None, ["unfilled placeholders: " + ", ".join(sorted(set(re.findall(r"__[A-Z]+__|<!--[A-Z]+-->", page))))]
    if out:
        os.makedirs(out, exist_ok=True)
        with open(os.path.join(out, "index.html"), "w", encoding="utf-8") as f:
            f.write(page)
    otot = {k: 0 for k in OCODES}
    for r in reports:
        for k, v in ocounts(r["imp"]).items():
            otot[k] += v
    return {"reports": len(reports), "slides": len(slides), **tot, **{"problem " + OLABEL[k].lower(): v for k, v in otot.items()}}, []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="site/science-and-tech-impact")
    ap.add_argument("--check", action="store_true", help="validate only, write nothing")
    a = ap.parse_args()
    res, errs = build(None if a.check else a.out)
    if errs:
        for x in errs:
            log("impact: " + x)
        sys.exit(1)
    log(f"impact: {res['reports']} reports, {res['slides']} slides; " +
        ", ".join(f"{LABEL[k].lower()} {res[k]}" for k in CODES) + "; problems " +
        ", ".join(f"{OLABEL[k].lower()} {res['problem ' + OLABEL[k].lower()]}" for k in OCODES) +
        ("" if a.check else f"; written to {a.out}"))


if __name__ == "__main__":
    main()
