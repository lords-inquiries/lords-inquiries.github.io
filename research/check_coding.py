#!/usr/bin/env python3
"""Robustness: compare the hand codes with a crude keyword rule on the same reply text (responses that
answer recommendation by recommendation only). Reports raw agreement and Cohen's kappa on four groups."""
import json, os, re
import pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__))
d = pd.read_csv(os.path.join(HERE, "data", "recs.csv"))
d = d[d.gr_format == "rec"]
NO = re.compile(r"\b(do(es)? not (agree|accept|support|commit|think|intend|plan)|disagree|not (currently )?in a position to accept|no (current )?plans|not (feasible|appropriate|necessary)|not normally shared|not subject to|does not (ringfence|set targets))", re.I)
YES = re.compile(r"\b(agrees?|accepts?|welcomes? the (committee'?s? )?recommendation|support and agree|we will|will (publish|work|set|launch|introduce|establish|create))\b", re.I)
ALREADY = re.compile(r"\b(already|is (currently )?(doing|delivering)|continues? to)\b", re.I)
def rule(reply):
    head = reply[:700]
    if NO.search(reply): return "no"
    if YES.search(head): return "yes"
    if ALREADY.search(head): return "already"
    return "neither"
GROUP = {"accept": "yes", "partial": "yes", "already": "already", "note": "neither", "none": "neither", "reject": "no", "alt": "no"}
rows = []
for slug, g in d.groupby("report"):
    gr = json.load(open(os.path.join(HERE, "coding", f"gr_{slug}.json")))
    for _, r in g.iterrows():
        x = gr[str(r.n)]; key = str((x.get("shared_with") or [r.n])[0])
        rows.append((GROUP[r.stance], rule(re.sub(r"\s+", " ", gr[key]["reply"]))))
t = pd.DataFrame(rows, columns=["hand", "rule"])
ct = pd.crosstab(t.hand, t.rule)
po = (t.hand == t.rule).mean()
pe = sum((t.hand == k).mean() * (t.rule == k).mean() for k in set(t.hand) | set(t.rule))
kappa = (po - pe) / (1 - pe)
print(ct); print(f"agreement {po:.1%}, kappa {kappa:.2f}, n={len(t)}")
json.dump({"n": len(t), "agreement": round(po * 100, 1), "kappa": round(kappa, 2), "table": ct.to_dict()},
          open(os.path.join(HERE, "data", "coding_check.json"), "w"), indent=1)
