"""Closer look at the six reports since Nature-based solutions (2022 to 2026).

Reads data/recs.csv and three hand-coded files in coding/:
  part_patterns.json   what "done in part" meant for each of the 102 such recommendations
  size_2022on.json     size of the change asked for (s, m, l) and whether it needs big new money
  vehicle_2022on.json  whether the response named work already under way that could deliver it

Writes data/results_recent.json. Definitions are in CODEBOOK.md.
"""
import json
import os

import pandas as pd
from scipy import stats
from statsmodels.stats.contingency_tables import StratifiedTable

HERE = os.path.dirname(os.path.abspath(__file__))
SHORT = {
    "science-and-technology-superpower": "SUP",
    "neglected-pollutants": "POL",
    "long-duration-energy-storage": "LDES",
    "engineering-biology": "EB",
    "bleeding-to-death": "BLD",
    "rebuilding-forensic-science": "FOR",
}


def load():
    d = pd.read_csv(os.path.join(HERE, "data", "recs.csv"))
    p = d[d.report.isin(SHORT)].copy()
    p["id"] = [SHORT[r] + str(n) for r, n in zip(p.report, p.n)]
    size = json.load(open(os.path.join(HERE, "coding", "size_2022on.json")))
    veh = json.load(open(os.path.join(HERE, "coding", "vehicle_2022on.json")))
    pat = json.load(open(os.path.join(HERE, "coding", "part_patterns.json")))
    assert set(size) == set(p.id) == set(veh)
    p["size"] = p.id.map(lambda k: size[k]["size"])
    p["money"] = p.id.map(lambda k: size[k]["money"])
    p["vehicle"] = p.id.map(veh)
    p["pattern"] = p.id.map(pat["codes"])
    assert set(p[p.later == "part"].id) == set(pat["codes"])
    p["done"] = (p.later == "done").astype(int)
    p["acted"] = p.later.isin(["done", "part"]).astype(int)
    p["nothing"] = p.later.isin(["none", "rejected", "back"]).astype(int)
    return p, pat["patterns"]


def pct(x):
    return round(100 * float(x), 1)


def cmh(p, var, outcome):
    tabs = []
    for _, g in p.groupby("report"):
        t = pd.crosstab(g[var], g[outcome]).reindex(index=[0, 1], columns=[0, 1], fill_value=0).values
        if (t.sum(0) > 0).all() and (t.sum(1) > 0).all():
            tabs.append(t)
    st = StratifiedTable(tabs)
    return {"or": round(st.oddsratio_pooled, 2), "p": round(st.test_null_odds().pvalue, 4)}


def main():
    p, names = load()
    out = {"n": len(p)}

    # later status by report
    order = ["done", "part", "accepted", "none", "rejected", "back"]
    out["by_report"] = {
        SHORT[r]: {s: int((g.later == s).sum()) for s in order} | {"n": len(g)}
        for r, g in p.groupby("report")
    }

    # what "done in part" meant
    part = p[p.later == "part"]
    out["part_patterns"] = {
        k: {
            "name": names[k],
            "n": int((part.pattern == k).sum()),
            "outcome_not": int(((part.pattern == k) & (part.outcome == "not")).sum()),
            "by_ask": part[part.pattern == k].ask.value_counts().to_dict(),
        }
        for k in sorted(names)
    }
    out["part_outcome"] = part.outcome.value_counts().to_dict()

    # what the 25 done in full have in common, against the other 160
    dn, rest = p[p.done == 1], p[p.done == 0]

    def share(df, cond):
        c = cond(df)
        return {"k": int(c.sum()), "n": len(df), "pct": pct(c.mean())}

    feats = {
        "vehicle_named": lambda x: x.vehicle == 1,
        "small_or_medium": lambda x: x["size"].isin(["s", "m"]),
        "no_big_new_money": lambda x: x.money == 0,
        "accepted_outright": lambda x: x.stance == "accept",
        "not_accepted_in_response": lambda x: x.stance.isin(["note", "already", "alt"]),
        "only_noted": lambda x: x.stance == "note",
        "dated_commitment": lambda x: x.dated_commitment == 1,
    }
    out["done_vs_rest"] = {k: {"done": share(dn, f), "rest": share(rest, f)} for k, f in feats.items()}
    out["done_by_ask"] = dn.ask.value_counts().to_dict()

    # the vehicle test
    veh = {}
    for v, g in p.groupby("vehicle"):
        veh[str(v)] = {"n": len(g)} | {s: int((g.later == s).sum()) for s in order}
    out["vehicle"] = veh
    out["vehicle_tests"] = {
        o: {"fisher_p": round(stats.fisher_exact(pd.crosstab(p.vehicle, p[o]).values)[1], 4)} | {"cmh": cmh(p, "vehicle", o)}
        for o in ["done", "acted", "nothing"]
    }
    nr = p[p.stance != "reject"]
    out["vehicle_excl_refusals"] = {
        str(v): {"n": len(g), "nothing_pct": pct(g.nothing.mean()), "acted_pct": pct(g.acted.mean())}
        for v, g in nr.groupby("vehicle")
    }
    out["vehicle_within_stance"] = {
        st: {str(v): {"n": len(h), "acted_pct": pct(h.acted.mean()), "done_pct": pct(h.done.mean())} for v, h in g.groupby("vehicle")}
        for st, g in p[p.stance.isin(["accept", "partial", "already", "note"])].groupby("stance")
    }

    # size and money
    for col in ["size", "money"]:
        out[f"by_{col}"] = {
            str(k): {"n": len(g), "accepted_outright_pct": pct((g.stance == "accept").mean()),
                     "done_pct": pct(g.done.mean()), "acted_pct": pct(g.acted.mean()), "nothing_pct": pct(g.nothing.mean())}
            for k, g in p.groupby(col)
        }
    out["money_tests"] = {o: round(stats.fisher_exact(pd.crosstab(p.money, p[o]).values)[1], 4) for o in ["done", "nothing"]}
    out["money_accept_p"] = round(stats.fisher_exact(pd.crosstab(p.money, p.stance.isin(["accept", "partial"])).values)[1], 4)

    with open(os.path.join(HERE, "data", "results_recent.json"), "w") as f:
        json.dump(out, f, indent=1)
    print(json.dumps({k: out[k] for k in ["part_patterns", "done_vs_rest", "vehicle", "vehicle_tests"]}, indent=1))


if __name__ == "__main__":
    main()
