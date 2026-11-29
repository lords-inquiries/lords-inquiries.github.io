#!/usr/bin/env python3
"""Build the evidence explorers: unlisted working tools for exploring an inquiry's
oral or written evidence while the committee decides what its report should say.

Each evidence_explorers/<name>.json holds one analysis of the evidence, and its file
name is the page's address:

    evidence_explorers/oral-evidence-explorer.json -> <out>/oral-evidence-explorer/index.html
                                                     <out>/oral-evidence-explorer/data.json

Both pages share evidence_explorer_template.html, which draws whichever kind of
evidence the data holds. The shared typefaces come from /recommendations/fonts/
(written by recs_build.py).

PRIVACY. No other page links to these pages, and they ask search engines not to
index them, but their addresses are public and so is this repository. The files
committed here hold an invented sample. Keep unpublished evidence and the
committee's own thinking out of evidence_explorers/: instead, open the data file
with the page's "Open a data file" button, which reads it in the browser without
uploading it.

DATA FORMAT (version 1). Every list item with an "id" is referred to by that id.

    format "evidence-explorer", version 1, kind "oral" or "written", sample (true for
    invented data: the page says so)
    inquiry {title, committee, url?}, headline (the overall picture, a sentence or two),
    analysed (YYYY-MM-DD), basis (what was read), method (how the analysis was made)
    sectors [{id, name, short?}]: kinds of witness or submitter
    themes [{id, name, summary, agree[], differ[], gaps[]}]: references such as Q12 or
        ABC0001 in the text become links
    claims [{id, theme, text, short?}]: propositions witnesses took sides on; short is a label
    points [{id, theme, who, ref, text, quote?, claim?, stance?}]: one thing someone said.
        text is our paraphrase; quote is verbatim. ref is "Q12" for oral evidence or
        "para 4" for a submission. stance ("for", "mixed" or "against") goes with claim.
    figures [{value, text, who, ref, theme?, check?}]: numbers cited, with what to check
    drafts [{id, kind ("con" or "rec"), theme, text, to?, basis[point ids],
        against[point ids], note?}]: possible conclusions and recommendations
    followups [{text, theme?, why?}]: questions to pursue

  oral only:
    sessions [{id, date, title, url?}]
    witnesses [{id, name, short?, role, org, sector, session}]
    questions [{n, session, words, themes[], who[witness ids], gist}]: one per numbered
        question in the transcripts; words is the length of the exchange
  written only:
    cfe [{n, text}]: the call for evidence's questions
    submissions [{id, name, short?, sector, words, date?, cfe[], themes[], gist, url?}]:
        id is the published reference, such as ABC0001

Usage:
    python evidence_explorer_build.py --out site
    python evidence_explorer_build.py --check              # validate only
    python evidence_explorer_build.py --check my-file.json # validate a file kept elsewhere

Standard library only.
"""
import argparse
import glob
import html
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SLUG = re.compile(r"^[a-z0-9][a-z0-9-]*$")
DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
QREF = re.compile(r"^Q\s?(\d+)")
STANCES = ("for", "mixed", "against")


def validate(d):
    """Return (errors, warnings) for one data file."""
    errs, warns = [], []
    e = errs.append

    if d.get("format") != "evidence-explorer" or d.get("version") != 1:
        return ["not an evidence explorer file (format 'evidence-explorer', version 1)"], []
    kind = d.get("kind")
    if kind not in ("oral", "written"):
        return [f"kind must be 'oral' or 'written', not {kind!r}"], []
    need = ["inquiry", "headline", "sectors", "themes", "points"]
    need += ["sessions", "witnesses", "questions"] if kind == "oral" else ["cfe", "submissions"]
    missing = [k for k in need if not d.get(k)]
    if missing:
        return [f"missing {', '.join(missing)}"], []
    if not (d["inquiry"].get("title") or "").strip():
        e("inquiry has no title")
    if d.get("analysed") and not DATE.match(d["analysed"]):
        e(f"analysed is not YYYY-MM-DD: {d['analysed']!r}")

    def ids(items, what):
        seen = set()
        for it in items:
            i = it.get("id")
            if not i:
                e(f"{what} without an id: {str(it)[:60]}")
            elif i in seen:
                e(f"duplicate {what} id {i!r}")
            seen.add(i)
        return seen

    sectors = ids(d["sectors"], "sector")
    themes = ids(d["themes"], "theme")
    claims = ids(d.get("claims") or [], "claim")
    points = ids(d["points"], "point")
    for t in d["themes"]:
        if not (t.get("name") and t.get("summary")):
            e(f"theme {t.get('id')!r} needs a name and a summary")
        for k in ("agree", "differ", "gaps"):
            if not isinstance(t.get(k, []), list):
                e(f"theme {t.get('id')!r}: {k} must be a list")
    for c in d.get("claims") or []:
        if c.get("theme") not in themes:
            e(f"claim {c.get('id')!r}: unknown theme {c.get('theme')!r}")

    # people and the units of evidence (questions or submissions)
    if kind == "oral":
        sessions = ids(d["sessions"], "session")
        for s in d["sessions"]:
            if not DATE.match(s.get("date") or ""):
                e(f"session {s.get('id')!r}: date is not YYYY-MM-DD")
        people = {w["id"]: w for w in d["witnesses"] if w.get("id")}
        ids(d["witnesses"], "witness")
        for w in d["witnesses"]:
            if w.get("sector") not in sectors:
                e(f"witness {w.get('id')!r}: unknown sector {w.get('sector')!r}")
            if w.get("session") not in sessions:
                e(f"witness {w.get('id')!r}: unknown session {w.get('session')!r}")
        units, last = {}, 0
        for q in d["questions"]:
            n = q.get("n")
            where = f"question {n}"
            if not isinstance(n, int) or n <= last:
                e(f"{where}: numbers must be whole numbers in ascending order")
                continue
            last = n
            units[n] = q
            if q.get("session") not in sessions:
                e(f"{where}: unknown session {q.get('session')!r}")
            if not isinstance(q.get("words"), int) or q["words"] <= 0:
                e(f"{where}: words must be a positive number")
            for t in q.get("themes") or []:
                if t not in themes:
                    e(f"{where}: unknown theme {t!r}")
            if not q.get("who"):
                e(f"{where}: nobody answers it")
            for w in q.get("who") or []:
                if w not in people:
                    e(f"{where}: unknown witness {w!r}")
                elif people[w].get("session") != q.get("session"):
                    warns.append(f"{where}: {w} is listed in another session")

        def unit_of(p):
            m = QREF.match(p.get("ref") or "")
            if not m:
                e(f"point {p.get('id')!r}: ref must start with a question number, like Q12")
                return None
            q = units.get(int(m.group(1)))
            if not q:
                e(f"point {p.get('id')!r}: no question {m.group(1)}")
                return None
            if p.get("who") not in (q.get("who") or []):
                e(f"point {p.get('id')!r}: {p.get('who')!r} is not listed as answering Q{q['n']}")
            return q
    else:
        cfe = {c.get("n") for c in d["cfe"]}
        people = {s["id"]: s for s in d["submissions"] if s.get("id")}
        ids(d["submissions"], "submission")
        for s in d["submissions"]:
            where = f"submission {s.get('id')!r}"
            if not s.get("name"):
                e(f"{where}: no name")
            if s.get("sector") not in sectors:
                e(f"{where}: unknown sector {s.get('sector')!r}")
            if not isinstance(s.get("words"), int) or s["words"] <= 0:
                e(f"{where}: words must be a positive number")
            if s.get("date") and not DATE.match(s["date"]):
                e(f"{where}: date is not YYYY-MM-DD")
            for n in s.get("cfe") or []:
                if n not in cfe:
                    e(f"{where}: unknown call-for-evidence question {n!r}")
            for t in s.get("themes") or []:
                if t not in themes:
                    e(f"{where}: unknown theme {t!r}")

        def unit_of(p):
            return people.get(p.get("who"))

    for p in d["points"]:
        where = f"point {p.get('id')!r}"
        if p.get("theme") not in themes:
            e(f"{where}: unknown theme {p.get('theme')!r}")
        if p.get("who") not in people:
            e(f"{where}: unknown {'witness' if kind == 'oral' else 'submission'} {p.get('who')!r}")
            continue
        if not (p.get("text") or "").strip():
            e(f"{where}: no text")
        if p.get("claim") is not None or p.get("stance") is not None:
            if p.get("claim") not in claims:
                e(f"{where}: unknown claim {p.get('claim')!r}")
            if p.get("stance") not in STANCES:
                e(f"{where}: stance must be one of {', '.join(STANCES)}")
        u = unit_of(p)
        if u and p.get("theme") not in (u.get("themes") or []):
            warns.append(f"{where}: theme {p.get('theme')!r} is not among the themes of {p.get('ref') if kind == 'oral' else p.get('who')}")
    for f in d.get("figures") or []:
        if f.get("who") not in people:
            e(f"figure {f.get('value')!r}: unknown source {f.get('who')!r}")
        if f.get("theme") and f["theme"] not in themes:
            e(f"figure {f.get('value')!r}: unknown theme {f['theme']!r}")
    ids(d.get("drafts") or [], "draft")
    for r in d.get("drafts") or []:
        where = f"draft {r.get('id')!r}"
        if r.get("kind") not in ("con", "rec"):
            e(f"{where}: kind must be 'con' or 'rec'")
        if r.get("theme") not in themes:
            e(f"{where}: unknown theme {r.get('theme')!r}")
        if not (r.get("text") or "").strip():
            e(f"{where}: no text")
        for k in ("basis", "against"):
            for pid in r.get(k) or []:
                if pid not in points:
                    e(f"{where}: unknown point {pid!r} in {k}")
    for u in d.get("followups") or []:
        if u.get("theme") and u["theme"] not in themes:
            e(f"follow-up {u.get('text', '')[:40]!r}: unknown theme {u['theme']!r}")
    return errs, warns


def summary(d):
    if d["kind"] == "oral":
        return (f"{len(d['sessions'])} sessions, {len(d['questions'])} questions, {len(d['witnesses'])} witnesses, "
                f"{len(d['points'])} points, {len(d.get('drafts') or [])} drafts")
    return (f"{len(d['submissions'])} submissions, {len(d['points'])} points, "
            f"{len(d.get('drafts') or [])} drafts")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", default="site")
    ap.add_argument("--src", default=os.path.join(HERE, "evidence_explorers"), help="folder of data files")
    ap.add_argument("--check", action="store_true", help="validate only, write nothing")
    ap.add_argument("files", nargs="*", help="with --check: data files to validate instead of --src")
    a = ap.parse_args()

    paths = a.files if (a.check and a.files) else sorted(glob.glob(os.path.join(a.src, "*.json")))
    if not paths:
        print(f"No data files in {a.src}.")
        return
    good, failed = [], 0
    for path in paths:
        name = os.path.splitext(os.path.basename(path))[0]
        try:
            with open(path, encoding="utf-8") as f:
                d = json.load(f)
        except (OSError, ValueError) as ex:
            print(f"{name}: cannot read: {ex}", file=sys.stderr)
            failed += 1
            continue
        errs, warns = validate(d)
        if not a.files and not SLUG.match(name):
            errs.insert(0, f"bad file name {name!r}: use lower-case letters, digits and hyphens")
        for w in warns:
            print(f"{name}: warning: {w}", file=sys.stderr)
        for x in errs:
            print(f"{name}: {x}", file=sys.stderr)
        if errs:
            failed += 1
        else:
            print(f"{name}: OK, {d['kind']} evidence: {summary(d)}")
            good.append((name, d))
    if failed:
        sys.exit(f"{failed} data file(s) failed validation: nothing written.")
    if a.check:
        return

    with open(os.path.join(HERE, "evidence_explorer_template.html"), encoding="utf-8") as f:
        tpl = f.read()
    for name, d in good:
        dest = os.path.join(a.out, name)
        os.makedirs(dest, exist_ok=True)
        blob = json.dumps(d, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
        label = "Oral evidence" if d["kind"] == "oral" else "Written evidence"
        title = ("Sample: " if d.get("sample") else "") + f"{d['inquiry']['title']}: {label.lower()} explorer"
        page = (tpl.replace("__TITLE__", html.escape(title))
                   .replace("__FONTS__", "../recommendations/fonts/")
                   .replace("__ROOT__", "../")
                   .replace("/*__DATA__*/null", blob))
        with open(os.path.join(dest, "index.html"), "w", encoding="utf-8") as f:
            f.write(page)
        with open(os.path.join(dest, "data.json"), "w", encoding="utf-8") as f:
            json.dump(d, f, ensure_ascii=False, indent=1)
        print(f"Wrote {dest}/ (index.html and data.json)")


if __name__ == "__main__":
    main()
