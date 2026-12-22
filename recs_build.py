#!/usr/bin/env python3
"""Build pages for exploring the conclusions and recommendations of committee reports.

Each reports/<slug>.json holds one report's summary of conclusions and
recommendations, transcribed from the published report and checked against
the paragraphs in its body. For each report this writes:

    <out>/<slug>/index.html          the report in brief: a slide presentation, from
                                     reports/<slug>.deck.html if there is one, otherwise
                                     a redirect to the explorer
    <out>/<slug>/explore/index.html  the explorer (recs_template.html)
    <out>/<slug>/data.json           the data
    <out>/<slug>/og.png              link-preview image, from reports/<slug>.og.png
    <out>/<slug>/summary/index.html  the report on one slide, from reports/<slug>.summary.html
                                     if there is one (every report has one so far)
    <out>/<slug>/summary.pdf         that slide as a PDF: the workflow prints it afresh with
                                     Chrome; reports/<slug>.summary.pdf is the fallback copy
    <out>/<slug>/slides.pdf          the whole presentation as a handout, one page a slide, for a
                                     deck with a printed edition (so far Bleeding to Death: open
                                     it with ?paper to see it); the workflow prints it afresh, and
                                     reports/<slug>.slides.pdf is the fallback copy

the gallery of every presentation, with a search across all the reports' text:

    <out>/index.html                 a card for each report and each letter (gallery_template.html)
    <out>/all.json                   the text the search reads

and, from every report that has a summary, oldest first:

    <out>/summaries/index.html       a slideshow of all the summaries, from reports/summaries.html:
                                     a contents slide, then each summary page in a frame
    <out>/summaries/order.txt        their slugs, one a line, in that order (the workflow joins
                                     the printed summaries into one PDF in this order)
    <out>/summaries/all.pdf          the contents slide and every summary in one PDF; the workflow
                                     rebuilds it, and reports/summaries.pdf is the fallback copy

and the shared typefaces go to <out>/fonts/. Set SITE_URL for absolute links
in link previews (default https://lords-inquiries.github.io/).

What followed each recommendation comes from the impact tracker's readings
(impact/<slug>.json) and is put into the pages' data as "track": the presentations
that score the recommendations and the explorer's "What followed" note both read it,
so they cannot disagree with the tracker. data.json leaves it out.

Usage:
    python recs_build.py --out site/recommendations
    python recs_build.py --check            # validate the JSON files only
    python recs_build.py --check-pdf FILE   # is FILE a one-page PDF? (for the printed summaries)
    python recs_build.py --check-pdf FILE --pages 9   # ... or a PDF of 9 pages (for the slideshow's all.pdf)

Standard library only.
"""
import argparse
import glob
import html
import json
import os
import re
import shutil
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SITE_URL = (os.environ.get("SITE_URL") or "https://lords-inquiries.github.io/").rstrip("/") + "/"
REDIRECT = """<!DOCTYPE html>
<html lang="en-GB"><head><meta charset="utf-8"><title>Redirecting</title>
<meta http-equiv="refresh" content="0; url=explore/">
<script>location.replace('explore/'+location.hash)</script></head>
<body><p><a href="explore/">Go to the explorer</a></p></body></html>
"""
SLUG = re.compile(r"^[a-z0-9][a-z0-9-]*$")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
REQUIRED = ("title", "committee", "number", "paper", "session", "published", "pdf", "finding",
            "chapters", "sections", "priorities", "actors", "topics", "recs")


def validate(d):
    """Return a list of problems with one report (empty if it is fine)."""
    errs = [f"missing {k}" for k in REQUIRED if not d.get(k)]
    if errs:
        return errs
    for k in ("published", "gr_due", "gr_due_was"):
        if d.get(k) and not DATE.match(d[k]):
            errs.append(f"{k} is not YYYY-MM-DD: {d[k]!r}")
    chapters = [c["n"] for c in d["chapters"]]
    sections = {s["id"]: s for s in d["sections"]}
    pris = {p["id"] for p in d["priorities"]}
    actors = [a["id"] for a in d["actors"]]
    if len(set(actors)) != len(actors):
        errs.append("duplicate actor ids")
    for t in d["topics"]:
        try:
            re.compile(t["re"])
        except re.error as e:
            errs.append(f"topic {t['id']}: bad pattern ({e})")
    used = set()
    last = (0, 0)
    for i, r in enumerate(d["recs"], 1):
        where = f"item {r.get('n', '?')}"
        if r.get("n") != i:
            errs.append(f"{where}: expected number {i} (items must run 1..N in order)")
        if r.get("ch") not in chapters:
            errs.append(f"{where}: unknown chapter {r.get('ch')!r}")
        sec = sections.get(r.get("sec"))
        if not sec:
            errs.append(f"{where}: unknown section {r.get('sec')!r}")
        elif sec["ch"] != r.get("ch"):
            errs.append(f"{where}: section {sec['id']} belongs to chapter {sec['ch']}")
        if r.get("pri") not in pris:
            errs.append(f"{where}: unknown priority {r.get('pri')!r}")
        if r.get("kind") not in ("rec", "con"):
            errs.append(f"{where}: kind must be 'rec' or 'con'")
        if not (r.get("text") or "").strip():
            errs.append(f"{where}: empty text")
        if not isinstance(r.get("para"), int) or not isinstance(r.get("page"), int):
            errs.append(f"{where}: para and page must be numbers")
        if r.get("kind") == "con" and r.get("to"):
            errs.append(f"{where}: conclusions do not ask anyone to act")
        if r.get("words") != len((r.get("text") or "").split()):
            errs.append(f"{where}: words does not match the text")
        key = (chapters.index(r["ch"]) if r.get("ch") in chapters else 0, r.get("para") or 0)
        if key < last:
            errs.append(f"{where}: out of order")
        last = key
        for a in r.get("to", []):
            if a not in actors:
                errs.append(f"{where}: unknown actor {a!r}")
            used.add(a)
    for a in actors:
        if a not in used:
            errs.append(f"actor {a!r} is listed but nothing names it")
    for k, v in (d.get("para_pages") or {}).items():
        if not str(k).isdigit() or not isinstance(v, int):
            errs.append(f"para_pages: bad entry {k!r}: {v!r}")
            break
    return errs


def load_all(src):
    out = []
    for path in sorted(glob.glob(os.path.join(src, "*.json"))):
        slug = os.path.splitext(os.path.basename(path))[0]
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        errs = ([] if SLUG.match(slug) else [f"bad file name {slug!r}"]) + validate(d)
        out.append((slug, d, errs))
    return out


def track(slug):
    """The impact tracker's reading of what followed each recommendation, or None if it has none."""
    path = os.path.join(HERE, "impact", slug + ".json")
    if not os.path.exists(path):
        return None
    import impact_build  # for its words for each status
    with open(path, encoding="utf-8") as f:
        imp = json.load(f)
    recs = {}
    for n, r in imp["recs"].items():
        recs[n] = {"s": r["s"], "w": r.get("w", ""), "src": [imp["src"][k] for k in dict.fromkeys(r.get("src", []))]}
        if r.get("o"):
            recs[n]["o"] = r["o"]["t"]
    return {"slug": slug, "as_of": imp["as_of"], "awaiting": bool(imp.get("awaiting")),
            "labels": impact_build.LABEL, "recs": recs}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="site/recommendations")
    ap.add_argument("--src", default=os.path.join(HERE, "reports"), help="folder of report JSON files")
    ap.add_argument("--check", action="store_true", help="validate only, write nothing")
    ap.add_argument("--check-pdf", metavar="FILE", help="check that FILE is a one-page PDF, then stop")
    ap.add_argument("--pages", type=int, default=1, help="with --check-pdf: how many pages FILE should have")
    a = ap.parse_args()
    if a.check_pdf:
        errs = check_pdf(a.check_pdf, a.pages)
        if errs:
            sys.exit(f"{a.check_pdf}: " + "; ".join(errs))
        n = "one" if a.pages == 1 else str(a.pages)
        print(f"{a.check_pdf}: a {n}-page PDF, {os.path.getsize(a.check_pdf):,} bytes")
        return

    reports = load_all(a.src)
    bad = [(s, e) for s, _, e in reports if e]
    for s, errs in bad:
        for e in errs:
            print(f"{s}: {e}", file=sys.stderr)
    if bad:
        sys.exit(f"{len(bad)} report file(s) failed validation: nothing written.")
    if not reports:
        print(f"No report files in {a.src}.")
        return
    for s, d, _ in reports:
        n_rec = sum(r["kind"] == "rec" for r in d["recs"])
        print(f"{s}: OK, {len(d['recs'])} items ({n_rec} recommendations), {len(d['actors'])} bodies, {len(d['sections'])} sections")
    if a.check:
        return

    with open(os.path.join(HERE, "recs_template.html"), encoding="utf-8") as f:
        tpl = f.read()
    fonts = os.path.join(a.out, "fonts")
    os.makedirs(fonts, exist_ok=True)
    for name in os.listdir(os.path.join(HERE, "recs_assets", "fonts")):
        shutil.copy(os.path.join(HERE, "recs_assets", "fonts", name), fonts)
    for slug, d, _ in reports:
        dest = os.path.join(a.out, slug)
        os.makedirs(os.path.join(dest, "explore"), exist_ok=True)
        followed = track(slug)
        blob = json.dumps({**d, "track": followed} if followed else d, ensure_ascii=False,
                          separators=(",", ":")).replace("</", "<\\/")
        n_rec = sum(r["kind"] == "rec" for r in d["recs"])
        desc = (f"Explore the {len(d['recs'])} conclusions and recommendations of the {d['committee']} report "
                f"{d['title']} ({d['paper']}): where they fall, who they ask to act ({n_rec} recommendations), and each in full.")
        home = f"{SITE_URL}recommendations/{slug}/"
        page = (tpl.replace("__TITLE__", html.escape(d["title"] + ": the conclusions and recommendations"))
                   .replace("__OGTITLE__", html.escape(f"{d['title']}: all {len(d['recs'])} conclusions and recommendations"))
                   .replace("__DESC__", html.escape(desc))
                   .replace("__URL__", home + "explore/").replace("__OG__", home + "og.png")
                   .replace("__FONTS__", "../../fonts/")
                   .replace("__ROOT__", "../../../")
                   .replace("/*__DATA__*/null", blob))
        with open(os.path.join(dest, "explore", "index.html"), "w", encoding="utf-8") as f:
            f.write(page)
        with open(os.path.join(dest, "data.json"), "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=1)

        og = os.path.join(a.src, slug + ".og.png")
        if os.path.exists(og):
            shutil.copy(og, os.path.join(dest, "og.png"))
        deck_src = os.path.join(a.src, slug + ".deck.html")
        if os.path.exists(deck_src):
            with open(deck_src, encoding="utf-8") as f:
                deck = f.read()
            url = f"{SITE_URL}recommendations/{slug}/"
            if not os.path.exists(og):
                deck = "\n".join(l for l in deck.split("\n") if "__OG__" not in l and "twitter:card" not in l)
            deck = (deck.replace("__FONTS__", "../fonts/").replace("__ROOT__", "../../")
                        .replace("__URL__", url).replace("__OG__", url + "og.png")
                        .replace("/*__DATA__*/null", blob))
        else:
            deck = REDIRECT
        with open(os.path.join(dest, "index.html"), "w", encoding="utf-8") as f:
            f.write(deck)
        extra = ""
        summary_src = os.path.join(a.src, slug + ".summary.html")
        if os.path.exists(summary_src):
            with open(summary_src, encoding="utf-8") as f:
                page = f.read()
            url = f"{SITE_URL}recommendations/{slug}/"
            if not os.path.exists(og):
                page = "\n".join(l for l in page.split("\n") if "__OG__" not in l and "twitter:card" not in l)
            page = (page.replace("__FONTS__", "../../fonts/").replace("__ROOT__", "../../../")
                        .replace("__URL__", url + "summary/").replace("__OG__", url + "og.png")
                        .replace("__DECK__", url).replace("/*__DATA__*/null", blob))
            os.makedirs(os.path.join(dest, "summary"), exist_ok=True)
            with open(os.path.join(dest, "summary", "index.html"), "w", encoding="utf-8") as f:
                f.write(page)
            pdf = os.path.join(a.src, slug + ".summary.pdf")
            if os.path.exists(pdf):
                shutil.copy(pdf, os.path.join(dest, "summary.pdf"))
            extra = ", summary/" + (" and summary.pdf" if os.path.exists(pdf) else "")
        slides_pdf = os.path.join(a.src, slug + ".slides.pdf")
        if os.path.exists(slides_pdf):
            shutil.copy(slides_pdf, os.path.join(dest, "slides.pdf"))
            extra += ", slides.pdf"
        print(f"Wrote {dest}/ (" + ("presentation" if os.path.exists(deck_src) else "redirect") + f", explore/{extra})")
    write_slideshow(a, reports)
    write_gallery(a, reports)


MONTHS = ("January February March April May June July August September October November December").split()
WORDS = {2: "Two", 3: "Three", 4: "Four", 5: "Five", 6: "Six", 7: "Seven", 8: "Eight", 9: "Nine", 10: "Ten",
         11: "Eleven", 12: "Twelve"}


def write_slideshow(a, reports):
    """The slideshow of every one-slide summary, oldest report first (see reports/summaries.html)."""
    tpl_path = os.path.join(a.src, "summaries.html")
    items = sorted(((d["published"], slug, d) for slug, d, _ in reports
                    if os.path.exists(os.path.join(a.src, slug + ".summary.html"))))
    if not items or not os.path.exists(tpl_path):
        return
    with open(tpl_path, encoding="utf-8") as f:
        page = f.read()
    month = lambda iso, short=False: (MONTHS[int(iso[5:7]) - 1][:3] if short else MONTHS[int(iso[5:7]) - 1]) + " " + iso[:4]
    rows = []
    for pub, slug, d in items:
        card = d.get("card") or {}
        rows.append(f'<li><a href="#{slug}"><span class="chip" style="background:{html.escape(card.get("bg", "#17202A"))}" aria-hidden="true">'
                    f'<i style="background:{html.escape(card.get("hi", "#FFFFFF"))}"></i></span>'
                    f'<span class="d">{month(pub, True)}</span><span class="t">{html.escape(d["title"])}</span></a></li>')
    n = len(items)
    span = f"{month(items[0][0])} to {month(items[-1][0])}"
    lst = json.dumps([{"slug": slug, "title": d["title"], "published": pub} for pub, slug, d in items],
                     ensure_ascii=False).replace("</", "<\\/")
    import site_common
    page = (page.replace("__FONTS__", "../fonts/").replace("__ROOT__", "../../")
                .replace("<!--__PREVIEW__-->", site_common.preview("summaries", SITE_URL))
                .replace("__URL__", f"{SITE_URL}recommendations/summaries/")
                .replace("__COUNT__", WORDS.get(n, str(n))).replace("__WORD__", WORDS.get(n, str(n)))
                .replace("__SPAN__", span).replace("__ROWS__", str((n + 1) // 2)).replace("__TOTAL__", str(n + 1))
                .replace("__LIST_HTML__", "\n".join(rows)).replace("/*__LIST__*/[]", lst))
    dest = os.path.join(a.out, "summaries")
    os.makedirs(dest, exist_ok=True)
    with open(os.path.join(dest, "index.html"), "w", encoding="utf-8") as f:
        f.write(page)
    with open(os.path.join(dest, "order.txt"), "w", encoding="utf-8") as f:
        f.write("".join(slug + "\n" for _, slug, _ in items))
    pdf = os.path.join(a.src, "summaries.pdf")
    if os.path.exists(pdf):
        shutil.copy(pdf, os.path.join(dest, "all.pdf"))
    print(f"Wrote {dest}/ (a slideshow of {n} summaries, {span}" + (", and all.pdf" if os.path.exists(pdf) else "") + ")")


def write_gallery(a, reports):
    """The gallery at /recommendations/: every report's card, as on the committee page, the letters' smaller
    cards, and a search across the reports' numbered paragraphs, whose text is loaded when someone uses it."""
    import impact_build  # for the reports' short names
    import letters_build  # for the letters' cards
    import site_common
    import st_build  # for the reports' cards
    by_slug = {slug: d for slug, d, _ in reports}
    cards = []
    for _, slug, li, _ in st_build.report_cards():
        if slug not in by_slug:
            continue
        ways = [(f"{slug}/summary/", "On one slide")] if os.path.exists(os.path.join(a.src, slug + ".summary.html")) else []
        ways.append((f"{slug}/explore/", f"All {len(by_slug[slug]['recs'])} points"))
        name = html.escape(by_slug[slug]["title"])
        links = "".join(f'<a href="{u}">{t}<span class="vh">: {name}</span></a>' for u, t in ways)
        li = li.replace(f'href="../recommendations/{slug}/"', f'href="{slug}/"')
        cards.append(li.replace("</div></li>", f'<p class="ways">{links}</p></div></li>'))
    letters = letters_build.cards("../")
    newest = sorted(reports, key=lambda x: x[1]["published"], reverse=True)
    items = [{"r": i, "n": r["n"], "kind": r["kind"], "para": r["para"], "text": re.sub(r"\s+", " ", r["text"]).strip()}
             for i, (_, d, _) in enumerate(newest) for r in d["recs"]]
    small = lambda n: WORDS.get(n, str(n))
    intro = (f"{small(len(cards))} reports and {small(len(letters)).lower()} letters from the House of Lords Science and Technology "
             "Committee, each as an interactive presentation: the evidence, what the committee concluded and what it asked for.")
    with open(os.path.join(HERE, "gallery_template.html"), encoding="utf-8") as f:
        page = f.read()
    page = (page.replace("<!--__HEAD__-->", site_common.head("recommendations", "../", SITE_URL))
                .replace("/*__FONTS__*/", site_common.fonts("../")).replace("__INTRO__", html.escape(intro))
                .replace("__CARDS__", "\n".join(cards)).replace("__LETTERS__", "\n".join(li for _, _, li in letters))
                .replace("__N__", str(len(items))))
    with open(os.path.join(a.out, "index.html"), "w", encoding="utf-8") as f:
        f.write(page)
    with open(os.path.join(a.out, "all.json"), "w", encoding="utf-8") as f:
        json.dump({"about": "Every numbered conclusion (con) and recommendation (rec) in the reports; r is the report's place in the list",
                   "reports": [{"slug": s, "title": d["title"], "short": impact_build.SHORT.get(s, d["title"]), "year": d["published"][:4],
                                "bg": (d.get("card") or {}).get("bg", "#17202A"), "hi": (d.get("card") or {}).get("hi", "#FFFFFF")} for s, d, _ in newest],
                   "items": items}, f, ensure_ascii=False, separators=(",", ":"))
    print(f"Wrote {a.out}/ (a gallery of {len(cards)} reports and {len(letters)} letters, and a search of {len(items)} paragraphs)")


def check_pdf(path, want=1):
    """A printed one-slide summary is usable if it is a PDF of exactly one page and a reasonable size
    (the slideshow's all.pdf: exactly one page per summary, plus its contents page)."""
    try:
        with open(path, "rb") as f:
            b = f.read()
    except OSError as ex:
        return [f"no PDF ({ex})"]
    pages = len(re.findall(rb"/Type\s*/Page(?!s)", b))
    errs = []
    if not b.startswith(b"%PDF"):
        errs.append("not a PDF")
    if pages != want:
        errs.append(f"{pages} pages, not {'one' if want == 1 else want}")
    if len(b) < 20_000:
        errs.append(f"only {len(b):,} bytes")
    return errs


if __name__ == "__main__":
    main()
