#!/usr/bin/env python3
"""Build /committees/: every House of Lords and joint committee at a glance.

For each committee: its chair, current inquiries (from the main site's data.json,
so nothing is fetched twice), the next public evidence session and the latest
report. Committees are grouped as set out in committees_groups.json.

Usage:
    python committees_build.py --data site/data.json --out site
    python committees_build.py --data /tmp/test-site/data.json --sample tests/committees_sample.json --out /tmp/test-committees

The page is the site's home page (<out>/index.html). Its data goes to
<out>/committees/data.json, and <out>/committees/ forwards to the home page.
"""
import argparse
import concurrent.futures as cf
import datetime as dt
import json
import os
import re
import sys

import build  # shared API helpers from the main page
import site_common

HERE = os.path.dirname(os.path.abspath(__file__))
UTC = dt.timezone.utc
EVENT_DAYS = 42  # how far ahead to look for public evidence sessions


def log(*a):
    print(*a, file=sys.stderr, flush=True)


# ---------- sources ----------

class Live:
    def committees(self, house):
        return build.get_all("Committees", {"House": house})

    def chair(self, cid):
        data = build.get_json(f"Committees/{cid}/Members", {"MembershipStatus": "Current", "Take": 100})
        for m in data.get("items") or []:
            info = m.get("memberInfo") or {}
            roles = m.get("roles") or []
            if info.get("isChair") or any(((r.get("role") or {}).get("isChair")) and not r.get("endDate") for r in roles):
                name = (info.get("displayAs") or m.get("name") or "").strip()
                if name and (info.get("house") or "").lower() == "commons":
                    name = re.sub(r"^(Mr|Mrs|Ms|Miss)\s+", "", name) + " MP"
                return name or None
        return None

    def latest_report(self, cid):
        data = build.get_json("Publications", {"CommitteeId": cid, "PublicationTypeIds": [1, 12],
                                               "SortOrder": "PublicationDateDescending", "Take": 1})
        items = data.get("items") or []
        return items[0] if items else None

    def last_transcript(self, bid):
        data = build.get_json("OralEvidence", {"CommitteeBusinessId": bid, "Take": 1})  # newest first
        items = data.get("items") or []
        return items[0] if items else None

    def events(self, house, start, end):
        out, skip = [], 0
        while skip < 1000:
            data = build.get_json("Events", {"House": house, "StartDateFrom": start, "StartDateTo": end, "Take": 100, "Skip": skip})
            items = data.get("items") or []
            out += items
            skip += 100
            if not items or skip >= data.get("totalResults", 0):
                break
        return out


class Sample:
    def __init__(self, path):
        with open(path) as f:
            self.d = json.load(f)

    def committees(self, house):
        return self.d["committees"].get(house, [])

    def chair(self, cid):
        return self.d.get("chairs", {}).get(str(cid))

    def latest_report(self, cid):
        return self.d.get("reports", {}).get(str(cid))

    def last_transcript(self, bid):
        return self.d.get("transcripts", {}).get(str(bid))

    def events(self, house, start, end):
        return self.d.get("events", {}).get(house, [])


# ---------- helpers ----------

def slug(name):
    s = name.lower().replace("&", "and")
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s or "committee"


def display_name(name):
    return re.sub(r"\s*\(Lords\)\s*$", "", (name or "").strip())


def types_of(c):
    return [t.get("name", "") for t in (c.get("committeeTypes") or []) if isinstance(t, dict)]


def fallback_group(c, house):
    types = " ".join(types_of(c)).lower()
    category = ((c.get("category") or {}).get("name") or "").lower()
    if "bill committee" in types or "legislative" in types or "legislation office" in types:
        return "joint"
    if house == "Joint":
        return "domestic" if category == "other" else "joint"
    if "investigative" in types:
        return "adhoc"
    return "domestic"


def report_title(s):
    return re.sub(r"^\s*([\w-]+\s+)?(special\s+)?report\s*[-–—:]\s*", "", s or "", flags=re.I).strip() or s


def public_session(ev):
    """Start time of the first public activity of an evidence session, or None."""
    kind = ((ev.get("eventType") or {}).get("name") or "").lower()
    acts = ev.get("activities") or []
    public = [a for a in acts if not a.get("isPrivate")]
    if "private" in kind and not public:
        return None
    if "oral evidence" not in kind and not public:
        return None
    starts = [a.get("startDate") for a in public if a.get("startDate")]
    return min(starts) if starts else ev.get("startDate")


# ---------- build ----------

def build_page_data(src, items, now, groups_cfg):
    today = now.date()
    committees = {}
    for house in ("Lords", "Joint"):
        for c in src.committees(house):
            end = build.parse_dt(c.get("endDate"))
            if end and end < now:
                continue
            c["_house"] = house
            committees[c["id"]] = c
    log(f"{len(committees)} current Lords and joint committees")

    # chairs and latest reports, in parallel
    def extra(cid):
        out = {}
        try:
            out["chair"] = src.chair(cid)
        except Exception as e:
            log(f"chair failed for {cid}: {e}")
        try:
            out["latest"] = src.latest_report(cid)
        except Exception as e:
            log(f"latest report failed for {cid}: {e}")
        return cid, out
    extras = {}
    with cf.ThreadPoolExecutor(max_workers=6) as pool:
        for cid, out in pool.map(extra, list(committees)):
            extras[cid] = out

    # next public evidence session per committee
    next_session, sessions_14 = {}, 0
    start, end = today.isoformat(), (today + dt.timedelta(days=EVENT_DAYS)).isoformat()
    seen = set()
    for house in ("Lords", "Joint"):
        try:
            evs = src.events(house, start, end)
        except Exception as e:
            log(f"events failed for {house}: {e}")
            continue
        for ev in evs:
            if ev.get("id") in seen or ev.get("cancelledDate"):
                continue
            seen.add(ev.get("id"))
            s = public_session(ev)
            when = build.parse_dt(s) if s else None
            if not when or when < now - dt.timedelta(hours=2):
                continue
            if when <= now + dt.timedelta(days=14):
                sessions_14 += 1
            topics = [b.get("title") for b in (ev.get("committeeBusinesses") or []) if b.get("title")]
            for c in ev.get("committees") or []:
                cid = c.get("id")
                if cid in committees and (cid not in next_session or when < build.from_utc(next_session[cid]["s"])):
                    next_session[cid] = {"s": build.iso(when), "t": " / ".join(topics) or None, "loc": ev.get("location")}
    log(f"{len(next_session)} committees have a public evidence session in the next {EVENT_DAYS} days")

    recent_session = {}  # inquiry id -> latest public evidence session already held (last 45 days)
    past_start = (today - dt.timedelta(days=45)).isoformat()
    for house in ("Lords", "Joint"):
        try:
            evs = src.events(house, past_start, today.isoformat())
        except Exception as e:
            log(f"past events failed for {house}: {e}")
            continue
        for ev in evs:
            if ev.get("cancelledDate"):
                continue
            s = public_session(ev)
            when = build.parse_dt(s) if s else None
            if not when or when > now:
                continue
            for b in ev.get("committeeBusinesses") or []:
                bid = b.get("id")
                if bid and (bid not in recent_session or when > recent_session[bid]):
                    recent_session[bid] = when

    # current inquiries from the main page's data
    by_committee = {}
    for it in items:
        for cid in [it["c"], *it.get("a", [])]:
            by_committee.setdefault(int(cid), []).append({k: it[k] for k in ("i", "t", "o", "d", "x", "r", "rd") if k in it})

    def needs_oral(x):
        # inquiries accepting written evidence (oral evidence often runs in parallel),
        # and those whose written evidence has closed but which have not yet reported
        is_open = x.get("d") == "none" or (x.get("d") and build.from_utc(x["d"]) > now)
        return bool(is_open or (x.get("x") and not x.get("r")))
    wanted = sorted({x["i"] for xs in by_committee.values() for x in xs if needs_oral(x)})

    def last_oral(bid):
        best, url = None, None
        try:
            t = src.last_transcript(bid)
        except Exception as e:
            log(f"transcripts failed for {bid}: {e}")
            t = None
        if t:
            best = build.parse_dt(t.get("activityStartDate") or t.get("meetingDate"))
            url = t.get("legacyHtmlUrl") or f"https://committees.parliament.uk/oralevidence/{t['id']}/html/"
        held = recent_session.get(bid)
        if held and (not best or held > best):  # held, transcript not yet published
            best, url = held, f"https://committees.parliament.uk/work/{bid}/"
        return bid, (best, url)
    oral = {}
    with cf.ThreadPoolExecutor(max_workers=6) as pool:
        for bid, (best, url) in pool.map(last_oral, wanted):
            if best:
                oral[bid] = {"lo": best.astimezone(build.LONDON).strftime("%Y-%m-%d"), "lou": url}
    for xs in by_committee.values():
        for x in xs:
            if needs_oral(x) and x["i"] in oral:
                x.update(oral[x["i"]])
    log(f"last oral evidence found for {len(oral)} of {len(wanted)} inquiries with an open call or closed written evidence")

    placed = {}
    for g in groups_cfg["groups"]:
        for cid in g["ids"]:
            placed[cid] = g["key"]
    hide_types = set(groups_cfg.get("hide_when_idle_types", []))

    out_groups = {g["key"]: {"key": g["key"], "title": g["title"], "blurb": g["blurb"], "collapsed": bool(g.get("collapsed")), "c": []}
                  for g in groups_cfg["groups"]}
    for cid, c in committees.items():
        key = placed.get(cid) or fallback_group(c, c["_house"])
        its = sorted(by_committee.get(cid, []), key=lambda x: x.get("o") or "", reverse=True)
        nxt = next_session.get(cid)
        is_bill_committee = bool(hide_types & set(types_of(c))) or bool(re.search(r"\bBill\b", c.get("name", "")))
        if is_bill_committee and not its and not nxt:
            continue  # bill committees only appear while they have something current
        ex = extras.get(cid, {})
        latest = ex.get("latest")
        parent = c.get("parentCommittee") or {}
        rec = {
            "id": cid,
            "n": display_name(c.get("name")),
            "url": f"https://committees.parliament.uk/committee/{cid}/{slug(c.get('name', ''))}/",
            "j": 1 if c["_house"] == "Joint" else 0,
            "chair": ex.get("chair"),
            "email": ((c.get("contact") or {}).get("email") or "").strip() or None,
            "sub": display_name(parent.get("name")) if parent.get("name") else None,
            "appt": build.day(c.get("dateLordsAppointed") or c.get("startDate")) if key == "adhoc" else None,
            "items": its,
            "next": nxt,
            "leg": 1 if any("legislat" in t.lower() or "bill committee" in t.lower() for t in types_of(c)) else 0,
        }
        if latest and (build.day(latest.get("publicationStartDate")) or "") >= (today - dt.timedelta(days=3 * 365)).isoformat():
            rec["latest"] = {"t": report_title(latest.get("description")), "d": build.day(latest.get("publicationStartDate")),
                             "url": latest.get("additionalContentUrl") or rec["url"] + "publications/"}
        out_groups[key]["c"].append(rec)

    for g in out_groups.values():
        # alphabetical, with a sub-committee straight after its parent
        g["c"].sort(key=lambda r: ((r["sub"] or r["n"]).lower(), bool(r["sub"]), r["n"].lower()))
    return {
        "generated": build.iso(now),
        "sessions14": sessions_14,
        "groups": [out_groups[g["key"]] for g in groups_cfg["groups"]],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", required=True, help="the main page's data.json (current inquiries)")
    ap.add_argument("--out", default="site", help="site root: the page becomes <out>/index.html")
    ap.add_argument("--sample")
    ap.add_argument("--now", help="pretend the current time is this ISO datetime (UTC), for testing")
    a = ap.parse_args()

    now = dt.datetime.fromisoformat(a.now.rstrip("Z")).replace(tzinfo=UTC) if a.now else dt.datetime.now(UTC).replace(microsecond=0)
    with open(a.data) as f:
        items = json.load(f)["items"]
    with open(os.path.join(HERE, "committees_groups.json")) as f:
        groups_cfg = json.load(f)
    data = build_page_data(Sample(a.sample) if a.sample else Live(), items, now, groups_cfg)

    shown = sum(len(g["c"]) for g in data["groups"])
    print(f"Committees page: {shown} committees; " + ", ".join(f"{g['key']} {len(g['c'])}" for g in data["groups"]))
    if shown < 10:
        sys.exit("Too few committees found: refusing to publish.")
    os.makedirs(os.path.join(a.out, "committees"), exist_ok=True)
    with open(os.path.join(HERE, "committees_template.html")) as f:
        tpl = f.read()
    blob = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    with open(os.path.join(a.out, "index.html"), "w") as f:
        page = (tpl.replace("<!--__HEAD__-->", site_common.head("home", "", build.SITE_URL))
                   .replace("/*__FONTS__*/", site_common.fonts("")).replace("/*__DATA__*/null", blob))
        f.write(site_common.prerender(page, build.SITE_URL))
    with open(os.path.join(a.out, "committees", "data.json"), "w") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    # The page used to live at /committees/: forward old links to the home page.
    with open(os.path.join(a.out, "committees", "index.html"), "w") as f:
        f.write(build.REDIRECT.format(title="Lords committees at a glance", to="../"))
    print(f"Wrote {a.out}/index.html, committees/data.json and the /committees/ forwarding page")


if __name__ == "__main__":
    main()
