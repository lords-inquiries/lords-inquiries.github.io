#!/usr/bin/env python3
"""Test the hypotheses on data/recs.csv and write data/results.json.

Outcomes
  positive   the Government response accepted the recommendation in whole or in part (accept, partial)
  accept     accepted outright
  reject     explicitly rejected
  acted      later action: done or done in part (impact review statuses done, part)
  done       later action: done

Tests: Fisher's exact test on the 2x2 table; Cochran-Mantel-Haenszel test stratified by report (so a
difference that is only a difference between reports does not count); logistic regression with
report fixed effects and all markers together.
"""
import json, os, warnings
import numpy as np
import pandas as pd
from scipy import stats
import statsmodels.formula.api as smf
from statsmodels.stats.contingency_tables import StratifiedTable

warnings.filterwarnings("ignore")
HERE = os.path.dirname(os.path.abspath(__file__))
d = pd.read_csv(os.path.join(HERE, "data", "recs.csv"))
d["positive"] = d.stance.isin(["accept", "partial"]).astype(int)
d["accept"] = (d.stance == "accept").astype(int)
d["reject"] = (d.stance == "reject").astype(int)
d["deflect"] = d.stance.isin(["already", "note", "alt", "none"]).astype(int)
d["acted"] = d.later.isin(["done", "part"]).astype(int)
d["done"] = (d.later == "done").astype(int)
d["days"] = (pd.to_datetime(d.gr_date) - pd.to_datetime(d.report_date)).dt.days
d["bodymoney"] = d.ask.isin(["body", "money"]).astype(int)
d["publish"] = (d.ask == "publish").astype(int)
R = {"n": len(d), "reports": int(d.report.nunique())}


def rate(s):
    return round(float(s.mean()) * 100, 1)


def wilson(k, n, z=1.96):
    if n == 0:
        return [None, None]
    p = k / n
    den = 1 + z * z / n
    c = (p + z * z / (2 * n)) / den
    h = z * np.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return [round((c - h) * 100, 1), round((c + h) * 100, 1)]


def compare(flag, outcome, data=d):
    """Outcome rate with and without the marker, Fisher's exact test and the report-stratified CMH test."""
    a = data[data[flag] == 1][outcome]; b = data[data[flag] == 0][outcome]
    table = [[int(a.sum()), int(len(a) - a.sum())], [int(b.sum()), int(len(b) - b.sum())]]
    _, p_f = stats.fisher_exact(table)
    tabs = []
    for _, g in data.groupby("report"):
        t = np.array([[((g[flag] == 1) & (g[outcome] == 1)).sum(), ((g[flag] == 1) & (g[outcome] == 0)).sum()],
                      [((g[flag] == 0) & (g[outcome] == 1)).sum(), ((g[flag] == 0) & (g[outcome] == 0)).sum()]])
        if t[0].sum() and t[1].sum():
            tabs.append(t)
    try:
        st = StratifiedTable(tabs)
        p_cmh = float(st.test_null_odds(correction=True).pvalue); or_mh = float(st.oddsratio_pooled)
    except Exception:
        p_cmh, or_mh = None, None
    return {"with": {"n": len(a), "k": int(a.sum()), "pct": rate(a), "ci": wilson(int(a.sum()), len(a))},
            "without": {"n": len(b), "k": int(b.sum()), "pct": rate(b), "ci": wilson(int(b.sum()), len(b))},
            "p_fisher": round(float(p_f), 4), "p_cmh": None if p_cmh is None else round(p_cmh, 4),
            "or_mh": None if or_mh is None else round(or_mh, 2)}


# --- overall pictures
R["stance_counts"] = d.stance.value_counts().to_dict()
R["later_counts"] = d.later.value_counts().to_dict()
R["stance_by_report"] = pd.crosstab(d.report, d.stance).to_dict(orient="index")
R["later_by_stance"] = pd.crosstab(d.stance, d.later).to_dict(orient="index")

# --- H1/H2: SMART markers
R["markers"] = {}
for flag in ["who", "due", "num"]:
    R["markers"][flag] = {o: compare(flag, o) for o in ["positive", "accept", "reject", "acted", "done"]}
    R["markers"][flag]["n_with"] = int(d[flag].sum())

# --- H3: kind of ask
by_ask = d.groupby("ask").agg(n=("n", "size"), positive=("positive", "mean"), accept=("accept", "mean"),
                              reject=("reject", "mean"), deflect=("deflect", "mean"),
                              acted=("acted", "mean"), done=("done", "mean"))
R["by_ask"] = {k: {c: (int(v[c]) if c == "n" else round(float(v[c]) * 100, 1)) for c in by_ask.columns}
               for k, v in by_ask.iterrows()}
chi = {}
for o in ["positive", "reject", "acted", "done"]:
    ct = pd.crosstab(d.ask, d[o]); c2, p, dof, _ = stats.chi2_contingency(ct)
    chi[o] = {"chi2": round(float(c2), 2), "dof": int(dof), "p": round(float(p), 4)}
R["by_ask_chi2"] = chi
sub = d[d.ask.isin(["body", "money", "publish"])].copy()
R["bodymoney_vs_publish"] = {o: compare("publish", o, sub) for o in ["positive", "accept", "reject", "acted", "done"]}

# --- multivariable models with report fixed effects
models = {}
for o in ["positive", "reject", "acted", "done"]:
    try:
        m = smf.logit(f"{o} ~ who + due + C(ask, Treatment('policy')) + np.log(words) + C(report)", data=d).fit(disp=0, maxiter=200)
        keep = [k for k in m.params.index if not k.startswith("C(report)") and k != "Intercept"]
        models[o] = {k: {"or": round(float(np.exp(m.params[k])), 2), "p": round(float(m.pvalues[k]), 4)} for k in keep}
        models[o]["_n"] = int(m.nobs); models[o]["_pseudo_r2"] = round(float(m.prsquared), 3)
    except Exception as e:
        models[o] = {"error": str(e)[:200]}
R["models"] = models

# --- H4: what gets explicitly rejected
rej = d[d.reject == 1]
R["rejected"] = {"n": int(len(rej)), "by_ask": rej.ask.value_counts().to_dict(), "by_report": rej.report.value_counts().to_dict(),
                 "items": rej[["report", "n", "ask", "stance_note", "later", "gov_label"]].to_dict(orient="records")}
R["not_taken_up_by_ask"] = d.groupby("ask").apply(lambda g: rate(g.stance.isin(["reject", "alt", "note", "none"]))).to_dict()

# --- H5: response quality and timing
rep = d.groupby("report").agg(report_date=("report_date", "first"), gr_date=("gr_date", "first"), days=("days", "first"),
                              n=("n", "size"), gr_format=("gr_format", "first"),
                              explicit=("stance", lambda s: rate(s.isin(["accept", "partial", "reject"]))),
                              positive=("positive", "mean"), none_or_note=("stance", lambda s: rate(s.isin(["note", "none"]))),
                              dated=("dated_commitment", "mean"), acted=("acted", "mean"), done=("done", "mean"))
rep["positive"] = (rep.positive * 100).round(1); rep["dated"] = (rep.dated * 100).round(1)
rep["acted"] = (rep.acted * 100).round(1); rep["done"] = (rep.done * 100).round(1)
R["by_report"] = rep.reset_index().to_dict(orient="records")
R["within_two_months"] = int((rep.days <= 62).sum())
R["format"] = {f: {"n": int(len(g)), "explicit": rate(g.stance.isin(["accept", "partial", "reject"])),
                   "none": rate(g.stance == "none"), "acted": rate(g.acted)} for f, g in d.groupby("gr_format")}
# does what the response says predict what happens?
R["stance_to_action"] = {s: {"n": int(len(g)), "acted": rate(g.acted), "done": rate(g.done),
                             "nothing": rate(g.later.isin(["none", "rejected", "back"])), "promised_only": rate(g.later == "accepted")}
                         for s, g in d.groupby("stance")}
pos = d[d.positive == 1]
R["accepted_then_nothing"] = {"n_positive": int(len(pos)), "nothing": int(pos.later.isin(["none", "rejected", "back"]).sum()),
                              "promised_only": int((pos.later == "accepted").sum()),
                              "partial_then_nothing": int(((pos.stance == "partial") & pos.later.isin(["none", "rejected", "back"])).sum()),
                              "n_partial": int((pos.stance == "partial").sum())}
R["dated_commitment"] = {o: compare("dated_commitment", o) for o in ["acted", "done"]}
R["dated_commitment"]["n"] = int(d.dated_commitment.sum())
R["already_then"] = {"n": int((d.stance == "already").sum()), "done": int(((d.stance == "already") & (d.later == "done")).sum()),
                     "part": int(((d.stance == "already") & (d.later == "part")).sum())}
# rank correlation between response delay and the share accepted, across reports
rho, p = stats.spearmanr(rep.days, rep.positive)
R["delay_vs_positive"] = {"rho": round(float(rho), 2), "p": round(float(p), 3)}
# the Government's own labels against our reading (Bleeding to death)
lab = d[d.gov_label.notna() & (d.gov_label != "")]
R["labels"] = pd.crosstab(lab.gov_label, lab.stance).to_dict(orient="index")

json.dump(R, open(os.path.join(HERE, "data", "results.json"), "w"), indent=1, default=str)
print(json.dumps({k: R[k] for k in ["stance_counts", "later_counts", "by_ask", "by_ask_chi2", "within_two_months",
                                    "format", "stance_to_action", "accepted_then_nothing", "already_then",
                                    "delay_vs_positive", "labels"]}, indent=1, default=str))
