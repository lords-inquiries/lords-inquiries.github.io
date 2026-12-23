#!/usr/bin/env python3
"""Offline tests for the whole site. Nothing here needs the internet or anything beyond Python.

    python -m unittest discover tests

They answer three questions:
  1. Are the hand-kept files sound, and do they agree with each other?
  2. Does every page still build from the sample data, with its links pointing at pages that exist?
  3. When Parliament's data goes wrong, does the build refuse to publish instead of publishing nonsense?

None of them depends on today's date, so only a change to the repository can make one fail. Things that
go out of date with time (a response that is due, a reading that needs another look) are in site_check.py.
"""
import datetime as dt
import functools
import glob
import html.parser
import http.server
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import unittest
import urllib.parse

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
NOW = "2026-11-25T23:30:00Z"


def rel(*p):
    return os.path.join(ROOT, *p)


def load(*p):
    with open(rel(*p), encoding="utf-8") as f:
        return json.load(f)


def slugs(folder):
    return sorted(os.path.splitext(os.path.basename(p))[0] for p in glob.glob(rel(folder, "*.json")))


def squash(s):
    return re.sub(r"[^a-z0-9]", "", (s or "").lower())


def run(*args):
    return subprocess.run([sys.executable, *args], cwd=ROOT, capture_output=True, text=True, timeout=300)


class HandKeptFiles(unittest.TestCase):
    """The files people edit."""

    def test_every_json_file_can_be_read(self):
        for p in glob.glob(rel("**", "*.json"), recursive=True):
            with self.subTest(file=os.path.relpath(p, ROOT)):
                with open(p, encoding="utf-8") as f:
                    json.load(f)

    def test_each_report_has_all_its_files(self):
        import impact_build
        for s in slugs("reports"):
            with self.subTest(report=s):
                for ending in ("deck.html", "summary.html", "og.png"):
                    self.assertTrue(os.path.exists(rel("reports", f"{s}.{ending}")), f"reports/{s}.{ending} is missing")
                self.assertTrue(os.path.exists(rel("impact", f"{s}.json")), f"impact/{s}.json is missing")
                self.assertIn(s, impact_build.SHORT, f"add a short name for {s} to SHORT in impact_build.py")

    def test_dates_kept_in_two_places_agree(self):
        """A moved response deadline is in st_overrides.json and in the report's own file; a scheduled
        debate is in st_overrides.json and in impact/. Change both together."""
        reports = {squash(load("reports", f"{s}.json")["title"]): s for s in slugs("reports")}
        for o in load("st_overrides.json").get("reports", []):
            s = reports.get(squash(o["title"]))
            if not s:
                continue
            with self.subTest(report=s):
                if o.get("response_due"):
                    self.assertEqual(o["response_due"]["date"], load("reports", f"{s}.json").get("gr_due"),
                                     f"the response deadline in st_overrides.json and in reports/{s}.json (gr_due) differ")
                if o.get("debate"):
                    dt.date.fromisoformat(o["debate"]["date"])
                    imp = load("impact", f"{s}.json")
                    if not imp.get("debate"):
                        self.assertEqual(o["debate"]["date"], imp.get("debate_scheduled"),
                                         f"the debate date in st_overrides.json and in impact/{s}.json (debate_scheduled) differ")

    def test_letters_and_their_presentations_match(self):
        linked = {m.group(1) for e in load("st_letters_sessions.json")["letters"]
                  for m in [re.match(r"\.\./letters/([^/#]+)/", e.get("viz") or "")] if m}
        self.assertEqual(linked, set(slugs("letters")),
                         "each presentation in letters/ needs a letter in st_letters_sessions.json that links to it, and the reverse")

    def test_a_response_and_awaiting_are_not_both_recorded(self):
        for s in slugs("reports"):
            with self.subTest(report=s):
                if load("reports", f"{s}.json").get("gr"):
                    self.assertFalse(load("impact", f"{s}.json").get("awaiting"),
                                     f"reports/{s}.json has a Government response, but impact/{s}.json is still awaiting one")

    def test_the_builders_own_checks_pass(self):
        for script in ("recs_build.py", "impact_build.py", "letters_build.py", "evidence_explorer_build.py", "thesis_build.py"):
            with self.subTest(script=script):
                r = run(script, "--check")
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


class Links(html.parser.HTMLParser):
    def __init__(self):
        super().__init__()
        self.found = []

    def handle_starttag(self, tag, attrs):
        for k, v in attrs:
            if k in ("href", "src") and v:
                self.found.append(v)


class TheWholeSite(unittest.TestCase):
    """Builds every page from the sample data into a temporary folder, laid out as it is published."""

    @classmethod
    def setUpClass(cls):
        cls.tmp = tempfile.mkdtemp()
        s = cls.site = os.path.join(cls.tmp, "site")
        steps = [
            ("build.py", "--sample", "tests/sample.json", "--now", NOW, "--out", s),
            ("committees_build.py", "--data", f"{s}/data.json", "--sample", "tests/committees_sample.json", "--now", NOW, "--out", s),
            ("st_build.py", "--sample", "tests/st_sample.json", "--data", f"{s}/data.json", "--out", f"{s}/science-and-technology"),
            ("recs_build.py", "--out", f"{s}/recommendations"),
            ("letters_build.py", "--out", f"{s}/letters"),
            ("impact_build.py", "--out", f"{s}/science-and-tech-impact"),
            ("thesis_build.py", "--out", f"{s}/thesis"),
        ]
        cls.runs = {a[0]: run(*a) for a in steps}

    @classmethod
    def tearDownClass(cls):
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def page(self, *p):
        with open(os.path.join(self.site, *p, "index.html"), encoding="utf-8") as f:
            return f.read()

    def test_every_step_succeeds(self):
        for name, r in self.runs.items():
            with self.subTest(step=name):
                self.assertEqual(r.returncode, 0, r.stdout[-2000:] + r.stderr[-2000:])

    def test_nothing_is_left_unfilled(self):
        """Templates mark their gaps like <!--__HEAD__--> or __ROOT__."""
        for p in glob.glob(os.path.join(self.site, "**", "*.html"), recursive=True):
            with open(p, encoding="utf-8") as f:
                left = re.findall(r"<!--__[A-Z_]+__-->|/\*__[A-Z_]+__\*/|\b__(?:ROOT|REPO|DATA|HEAD)__", f.read())
            with self.subTest(page=os.path.relpath(p, self.site)):
                self.assertEqual(left, [])

    def test_every_report_is_on_the_gallery_and_the_impact_page(self):
        gallery, impact = self.page("recommendations"), self.page("science-and-tech-impact")
        for s in slugs("reports"):
            with self.subTest(report=s):
                self.assertIn(f'href="{s}/', gallery.replace("./", ""))
                self.assertIn(f'id="{s}"', impact)

    def test_the_tracker_has_its_reports_and_inquiry(self):
        with open(os.path.join(self.site, "science-and-technology", "data.json"), encoding="utf-8") as f:
            d = json.load(f)
        self.assertGreaterEqual(len(d["reports"]), 3)
        self.assertEqual(len(d["current"]), 1)
        self.assertTrue(d["current"][0]["about"], "the current inquiry has lost its description")
        self.assertTrue(d["events"], "the evidence sessions have gone (the build carries on without them if they fail)")
        with_links = [r for r in d["reports"] if r.get("viz")]
        self.assertTrue(with_links, "no report on the tracker links to its presentation")
        for r in with_links:
            self.assertTrue(os.path.exists(os.path.join(self.site, "science-and-technology", r["viz"], "index.html")), r["viz"])

    def test_the_calendar_is_well_formed(self):
        with open(os.path.join(self.site, "science-and-technology", "sessions.ics"), encoding="utf-8", newline="") as f:
            ics = f.read()
        self.assertTrue(ics.startswith("BEGIN:VCALENDAR\r\n") and ics.endswith("END:VCALENDAR\r\n"))
        self.assertEqual(ics.count("BEGIN:VEVENT"), ics.count("END:VEVENT"))
        self.assertTrue(all(len(line.encode("utf-8")) <= 75 for line in ics.split("\r\n")), "a calendar line is too long")

    def test_links_between_pages_work(self):
        """Every link written into a page that points inside the site leads to a file. The search index
        and the PDFs are made by the workflow, not by these scripts, so they are left out."""
        made_elsewhere = re.compile(r"evidence-index/|\.pdf$|thomas-hornigold")
        broken = set()
        for p in glob.glob(os.path.join(self.site, "**", "*.html"), recursive=True):
            with open(p, encoding="utf-8") as f:
                text = re.sub(r"<script\b.*?</script>", "", f.read(), flags=re.S)
            parser = Links()
            parser.feed(text)
            for u in parser.found:
                u = u.replace("https://lords-inquiries.github.io/", "/") if u.startswith("https://lords-inquiries") else u
                parts = urllib.parse.urlsplit(u)
                if parts.scheme or parts.netloc or not parts.path or made_elsewhere.search(parts.path):
                    continue
                path = urllib.parse.unquote(parts.path)
                target = os.path.join(self.site, path.lstrip("/")) if path.startswith("/") else os.path.join(os.path.dirname(p), path)
                if os.path.isdir(target):
                    target = os.path.join(target, "index.html")
                if not os.path.exists(target):
                    broken.add(f"{os.path.relpath(p, self.site)} -> {u}")
        self.assertEqual(sorted(broken), [])


class WhenParliamentsDataGoesWrong(unittest.TestCase):
    """The API can be down, or answer with almost nothing. The build must stop, not publish an empty page."""

    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.tmp, True)

    def emptied(self, sample):
        def empty(x):
            return {k: empty(v) for k, v in x.items()} if isinstance(x, dict) else [] if isinstance(x, list) else x
        path = os.path.join(self.tmp, "empty.json")
        with open(path, "w", encoding="utf-8") as f:
            json.dump(empty(load("tests", sample)), f)
        return path

    def test_the_tracker_refuses(self):
        out = os.path.join(self.tmp, "st")
        r = run("st_build.py", "--sample", self.emptied("st_sample.json"), "--out", out)
        self.assertNotEqual(r.returncode, 0)
        self.assertFalse(os.path.exists(os.path.join(out, "index.html")))

    def test_the_main_page_refuses(self):
        out = os.path.join(self.tmp, "main")
        r = run("build.py", "--sample", self.emptied("sample.json"), "--now", NOW, "--out", out)
        self.assertNotEqual(r.returncode, 0)
        self.assertFalse(os.path.exists(os.path.join(out, "data.json")))


class Quiet(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass


class TheHealthCheck(unittest.TestCase):
    """site_check.py itself."""

    def test_it_notices_a_missing_page(self):
        import site_check
        with tempfile.TemporaryDirectory() as d:
            self.assertIn("science-and-technology/index.html", site_check.missing_pages(d))

    def test_it_puts_back_yesterdays_copy(self):
        import site_check
        with tempfile.TemporaryDirectory() as live, tempfile.TemporaryDirectory() as built:
            os.makedirs(os.path.join(live, "science-and-technology"))
            with open(os.path.join(live, "science-and-technology", "index.html"), "w") as f:
                f.write("yesterday " * 50)
            server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), functools.partial(Quiet, directory=live))
            threading.Thread(target=server.serve_forever, daemon=True).start()
            try:
                back, lost = site_check.restore(built, ["science-and-technology/index.html", "feed.xml"],
                                                f"http://127.0.0.1:{server.server_port}/")
            finally:
                server.shutdown()
                server.server_close()
            self.assertEqual((back, lost), (["science-and-technology/index.html"], ["feed.xml"]))
            with open(os.path.join(built, "science-and-technology", "index.html")) as f:
                self.assertTrue(f.read().startswith("yesterday"))

    def test_it_notices_the_morning_trigger_stopping(self):
        import site_check
        day = dt.date(2027, 3, 10)
        self.assertIsNone(site_check.stopped(day - dt.timedelta(days=1), day))
        self.assertIn("4 March 2027", site_check.stopped(dt.date(2027, 3, 4), day))

    def test_it_lists_an_overdue_response(self):
        import site_check
        s = next((s for s in slugs("reports") if not load("reports", f"{s}.json").get("gr")), None)
        if not s:
            self.skipTest("every report has its response")
        due = dt.date.fromisoformat(load("reports", f"{s}.json")["gr_due"])
        now = " ".join(site_check.to_do(due + dt.timedelta(days=10))["now"])
        self.assertIn("10 days late", now)


if __name__ == "__main__":
    unittest.main()
