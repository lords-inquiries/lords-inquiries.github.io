#!/usr/bin/env python3
"""The site's health check: what needs a person, and whether every page was built.

    python site_check.py                         what needs doing now, and what is coming up
    python site_check.py --live                  the same, and compare with the live site
    python site_check.py --site site --restore   (used by the workflow) put back yesterday's copy of any
                                                 page that failed to build, and note which
    python site_check.py --report                (used by the workflow) fail if anything was put back,
                                                 or if the 6:05am trigger has stopped, so that
                                                 GitHub sends an email

Standard library only. See HANDOVER.md for what to do about each item.
"""
import argparse
import datetime as dt
import glob
import json
import os
import re
import subprocess
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
LIVE = "https://lords-inquiries.github.io/"
REVIEW_DAYS = 90      # how old a reading of what followed a report may get before it needs another look
SOON_DAYS = 45        # how far ahead to list what is coming
PAUSE_DAYS = 60       # GitHub pauses scheduled runs in a public repository after this long with no commits
TRIGGER_DAYS = 2      # how many days may pass without the 6:05am run before it counts as stopped
RUNS = "https://api.github.com/repos/lords-inquiries/lords-inquiries.github.io/actions/runs?event=workflow_dispatch&per_page=1"
SEARCH = "science-and-technology/evidence-index/pagefind.js"
NOTE = os.path.join(os.environ.get("RUNNER_TEMP", "/tmp"), "site-check-problems.json")


def load(*p):
    with open(os.path.join(HERE, *p), encoding="utf-8") as f:
        return json.load(f)


def slugs(folder):
    return sorted(os.path.splitext(os.path.basename(p))[0] for p in glob.glob(os.path.join(HERE, folder, "*.json")))


def squash(s):
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def nice(d):
    return f"{d.day} {d.strftime('%B %Y')}"


def q(t):
    """A title in quote marks, unless it already starts with one."""
    return t if t.startswith("“") else f"“{t}”"


def days(n):
    return f"{n} day" if n == 1 else f"{n} days"


# ---------- what needs a person ----------

def last_commit():
    """The date of the last commit made by a person or an assistant, or None if git can't say."""
    try:
        out = subprocess.run(["git", "log", "-1", "--format=%cs"], cwd=HERE, capture_output=True, text=True, timeout=20)
        return dt.date.fromisoformat(out.stdout.strip())
    except Exception:
        return None


def trigger_stopped(today):
    """A sentence if cron-job.org has stopped starting the morning run, else None. Its access token lapses
    after a year at most, and nothing else would say so: GitHub's own schedule still runs, but hours late.
    If GitHub can't be asked, this says nothing."""
    try:
        head = {"User-Agent": "lords-inquiries/1.0", "Accept": "application/vnd.github+json"}
        if os.environ.get("GH_TOKEN"):
            head["Authorization"] = "Bearer " + os.environ["GH_TOKEN"]
        with urllib.request.urlopen(urllib.request.Request(RUNS, headers=head), timeout=30) as r:
            last = dt.date.fromisoformat(json.load(r)["workflow_runs"][0]["created_at"][:10])
    except Exception as e:
        print(f"The morning trigger could not be checked: {e}", file=sys.stderr)
        return None
    return stopped(last, today)


def stopped(last, today):
    if (today - last).days <= TRIGGER_DAYS:
        return None
    return (f"The 6:05am update has not been started since {nice(last)}. The cron-job.org job has stopped, most likely because "
            "its access token has expired. HANDOVER.md, under “The 6:05am update”, says who to contact.")


def to_do(today, live=None):
    now, soon = [], []

    def dated(d, late, ahead):
        gap = (d - today).days
        if gap < 0:
            now.append(late(-gap))
        elif gap <= SOON_DAYS:
            soon.append((d, ahead))

    oldest = []
    for s in slugs("reports"):
        rep = load("reports", f"{s}.json")
        imp = load("impact", f"{s}.json") if os.path.exists(os.path.join(HERE, "impact", f"{s}.json")) else {}
        t = rep["title"]
        if not rep.get("gr") and rep.get("gr_due"):
            due = dt.date.fromisoformat(rep["gr_due"])
            dated(due, lambda n, t=t, due=due: f"The Government's response to {q(t)} was due on {nice(due)} and is {days(n)} late, or has arrived and is not recorded yet.",
                  f"{nice(due)}: Government response due on {q(t)}.")
        if imp.get("debate_scheduled") and not imp.get("debate"):
            deb = dt.date.fromisoformat(imp["debate_scheduled"])
            dated(deb, lambda n, t=t, deb=deb: f"The Lords debate on {q(t)} was on {nice(deb)}: add what was asked and what the Minister said to impact/, then delete the debate from st_overrides.json.",
                  f"{nice(deb)}: Lords debate on {q(t)}.")
        if imp.get("as_of") and not imp.get("awaiting"):
            age = (today - dt.date.fromisoformat(imp["as_of"])).days
            if age > REVIEW_DAYS:
                oldest.append((age, t))
    if oldest:
        now.append(f"Readings of what followed a report that are more than {REVIEW_DAYS} days old: "
                   + "; ".join(q(t) for _, t in sorted(oldest, reverse=True)) + ".")

    # links that only work for the person who made them
    for p in glob.glob(os.path.join(HERE, "*.py")) + glob.glob(os.path.join(HERE, "*.html")) + glob.glob(os.path.join(HERE, "reports", "*.html")):
        if os.path.basename(p) == "site_check.py":
            continue
        with open(p, encoding="utf-8") as f:
            for u in sorted(set(re.findall(r"https://claude\.ai/[^\"'\s)]+", f.read()))):
                now.append(f"{os.path.relpath(p, HERE)} links to {u}. Open it in a private browser window: if it asks you to sign in, visitors can't see it either.")

    c = last_commit()
    if c:
        idle = (today - c).days
        if idle >= PAUSE_DAYS - 15:
            now.append(f"Nobody has changed the repository for {days(idle)}. After {PAUSE_DAYS}, GitHub pauses the daily updates.")

    if live:
        have = {squash(load("reports", f"{s}.json")["title"]) for s in slugs("reports")}
        for r in live.get("reports", []):
            if (r.get("d") or "") >= "2026-11-01" and r.get("kind") == "Report" and squash(r["t"]) not in have:
                now.append(f"{q(r['t'])} was published on {r['d']} and has no presentation or reading yet.")
        for s in slugs("reports"):
            rep = load("reports", f"{s}.json")
            hit = next((r for r in live.get("reports", []) if squash(r["t"]) == squash(rep["title"])), None)
            if hit and hit.get("gr") and not rep.get("gr"):
                now.append(f"The Government has responded to {q(rep['title'])}: record it in reports/{s}.json and give each recommendation a reading in impact/{s}.json.")
        for x in live.get("current", []):
            if not x.get("about"):
                now.append(f"The inquiry {q(x['t'])} has no description: add one to st_overrides.json.")
        made = live.get("generated")
        if made and (today - dt.date.fromisoformat(made[:10])).days > 1:
            now.append(f"The live site was last updated on {made[:10]}. It should update every day.")
    return {"now": now, "soon": [x for _, x in sorted(soon)]}


# ---------- was everything built? ----------

def key_pages():
    pages = ["index.html", "inquiries/index.html", "data.json", "feed.xml",
             "science-and-technology/index.html", "science-and-technology/data.json", "science-and-technology/sessions.ics",
             "recommendations/index.html", "science-and-tech-impact/index.html", "thesis/index.html"]
    for s in slugs("reports"):
        pages += [f"recommendations/{s}/index.html", f"recommendations/{s}/explore/index.html"]
    return pages + [f"letters/{s}/index.html" for s in slugs("letters")]


def missing_pages(site):
    out = []
    for p in key_pages():
        path = os.path.join(site, p)
        if not os.path.exists(path) or os.path.getsize(path) < 200:
            out.append(p)
    return out


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "lords-inquiries/1.0"})
    with urllib.request.urlopen(req, timeout=40) as r:
        return r.read()


def restore(site, gone, base=LIVE):
    """Copy missing pages from the live site, so that visitors see yesterday's instead of an error."""
    back, lost = [], []
    for p in gone:
        try:
            body = fetch(base + re.sub(r"(^|/)index\.html$", r"\1", p))
            if len(body) < 200:
                raise ValueError("almost empty")
            os.makedirs(os.path.dirname(os.path.join(site, p)) or ".", exist_ok=True)
            with open(os.path.join(site, p), "wb") as f:
                f.write(body)
            back.append(p)
        except Exception as e:
            print(f"could not put back {p}: {e}", file=sys.stderr)
            lost.append(p)
    return back, lost


def summary(text):
    print(text)
    path = os.environ.get("GITHUB_STEP_SUMMARY")
    if path:
        with open(path, "a", encoding="utf-8") as f:
            f.write(text + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--today", help="pretend it is this date (YYYY-MM-DD)")
    ap.add_argument("--live", action="store_true", help="compare with the live site too")
    ap.add_argument("--site", help="check that a built site has all its pages")
    ap.add_argument("--restore", action="store_true", help="with --site: put back missing pages from the live site")
    ap.add_argument("--report", action="store_true", help="fail if an earlier --site run found anything missing")
    a = ap.parse_args()

    if a.report:
        if not os.path.exists(NOTE):
            summary("## The check of the built site did not run\n\nLook at the step \"Put back yesterday's copy\" further up this log.")
            sys.exit(1)
        with open(NOTE, encoding="utf-8") as f:
            problems = json.load(f)
        halted = trigger_stopped(dt.datetime.now(dt.timezone.utc).date())
        if not (problems.get("back") or problems.get("lost") or halted):
            print("Every page was built, and the morning trigger is working.")
            return
        lines = ["## Part of the site did not build today"] if problems.get("back") or problems.get("lost") else []
        if problems["back"]:
            lines.append("Visitors are seeing yesterday's copy of: " + ", ".join(problems["back"]) + ".")
        if problems["lost"]:
            lines.append("Missing from the live site: " + ", ".join(problems["lost"]) + ".")
        if lines:
            lines.append("Look for the step with an error further up this log. HANDOVER.md says what to do.")
        if halted:
            lines += ["## The morning trigger has stopped", halted]
        summary("\n\n".join(lines))
        sys.exit(1)

    if a.site:
        gone = missing_pages(a.site)
        back, lost = restore(a.site, gone) if a.restore and gone else ([], gone)
        # The evidence search is hundreds of files made together, so it can't be put back, only reported.
        if not os.path.exists(os.path.join(a.site, SEARCH)):
            lost = lost + ["the evidence search"]
        with open(NOTE, "w", encoding="utf-8") as f:
            json.dump({"back": back, "lost": lost}, f)
        print(f"{len(key_pages()) - len(gone)} of {len(key_pages())} main pages built" + (f"; put back {len(back)}, still missing: {', '.join(lost) or 'nothing'}" if gone or lost else ""))
        return

    today = dt.date.fromisoformat(a.today) if a.today else dt.date.today()
    live = None
    if a.live:
        try:
            live = json.loads(fetch(LIVE + "science-and-technology/data.json"))
        except Exception as e:
            print(f"The live site could not be read: {e}", file=sys.stderr)
    r = to_do(today, live)
    halted = trigger_stopped(today) if a.live else None
    if halted:
        r["now"].insert(0, halted)
    text = [f"## What needs a person ({nice(today)})", ""]
    text += [f"- {x}" for x in r["now"]] or ["Nothing just now."]
    text += ["", f"## In the next {SOON_DAYS} days", ""]
    text += [f"- {x}" for x in r["soon"]] or ["Nothing scheduled."]
    summary("\n".join(text))


if __name__ == "__main__":
    main()
