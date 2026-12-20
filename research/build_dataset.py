#!/usr/bin/env python3
"""Join everything into data/recs.csv: one row per recommendation with a Government response."""
import csv, json, os, re
HERE = os.path.dirname(os.path.abspath(__file__))
MAIN = os.environ.get("MAIN_DIR", "/tmp/main")
from segment_gr import REPORTS

inv = json.load(open(os.path.join(HERE, "data", "inventory.json")))
pubs = {p["id"]: p for p in inv["publications"]}
stance = json.load(open(os.path.join(HERE, "coding", "stance.json")))
asks21 = json.load(open(os.path.join(HERE, "coding", "asks_2021.json")))
later21 = json.load(open(os.path.join(HERE, "coding", "later_2021.json")))
THEMATIC = {"battery-strategy", "neglected-pollutants", "long-duration-energy-storage", "rebuilding-forensic-science"}
LABELLED = {"bleeding-to-death"}
rows = []
for slug, (rep_id, gr_ids) in REPORTS.items():
    rdate = pubs[rep_id]["publicationStartDate"][:10]
    gdate = pubs[gr_ids[0]]["publicationStartDate"][:10]
    p = os.path.join(HERE, "coding", f"{slug}.json")
    if os.path.exists(p):
        items = json.load(open(p)); a_src = asks21[slug]; l_src = later21[slug]; new = True
    else:
        items = json.load(open(os.path.join(MAIN, "reports", f"{slug}.json")))["recs"]
        imp = json.load(open(os.path.join(MAIN, "impact", f"{slug}.json")))["recs"]
        a_src = {n: v.get("a") for n, v in imp.items()}; l_src = imp; new = False
    for r in items:
        if r["kind"] != "rec":
            continue
        n = str(r["n"]); a = a_src.get(n) or {}; l = l_src.get(n) or {}; s = stance[slug][n]
        text = re.sub(r"\s+", " ", r["text"]).strip()
        rows.append({
            "report": slug, "n": int(n), "report_date": rdate, "gr_date": gdate,
            "gr_format": "theme" if slug in THEMATIC else "rec",
            "ask": a.get("k", ""), "who": int(bool(a.get("who"))), "due": int(bool(a.get("due"))), "num": int(bool(a.get("num"))),
            "words": len(text.split()),
            "stance": s["st"], "dated_commitment": int(bool(s.get("dt"))), "gov_label": s.get("lab", ""),
            "later": l.get("s", ""), "outcome": (l.get("o") or {}).get("v", ""),
            "later_source": "this study" if new else "impact review", "later_conf": l.get("conf", ""),
            "stance_note": s["why"], "later_note": l.get("w", ""), "text": text,
        })
out = os.path.join(HERE, "data", "recs.csv")
with open(out, "w", newline="") as f:
    w = csv.DictWriter(f, fieldnames=list(rows[0])); w.writeheader(); w.writerows(rows)
print(len(rows), "rows ->", out)
