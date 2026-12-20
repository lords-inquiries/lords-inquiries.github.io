#!/usr/bin/env python3
"""Split each Government response into the reply to each conclusion and recommendation.

Responses usually quote each paragraph of the report's summary and then reply to it. We find each
quoted paragraph by matching its opening words (then its closing words) in the response text, and
take the reply to be everything from the end of that quote to the start of the next quote found.
Departments number things differently, so we match on text, never on numbers.

Writes coding/gr_<slug>.json: {n: {"found": bool, "reply": text, "shared_with": [n...]}}.

  python3 segment_gr.py            # all reports with a response
"""
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
MAIN = os.environ.get("MAIN_REPORTS", "/tmp/main/reports")  # reports/*.json from the main branch

# slug: (report publication id, [response publication ids, main one first])
REPORTS = {
    "ageing": (4286, [5115]),
    "catapults": (4578, [5374]),
    "battery-strategy": (6975, [7490]),
    "nature-based-solutions": (8646, [21945]),
    "science-and-technology-superpower": (23309, [34236]),
    "neglected-pollutants": (40937, [42401]),
    "long-duration-energy-storage": (43779, [44802]),
    "engineering-biology": (46241, [47093, 47094]),
    "bleeding-to-death": (50053, [51379, 51380]),
    "rebuilding-forensic-science": (51712, [52720]),
}


def items_for(slug):
    p = os.path.join(HERE, "coding", f"{slug}.json")
    if os.path.exists(p):
        return [{"n": r["n"], "kind": r["kind"], "text": r["text"]} for r in json.load(open(p))]
    rep = json.load(open(os.path.join(MAIN, f"{slug}.json")))
    return [{"n": r["n"], "kind": r["kind"], "text": r["text"]} for r in rep["recs"]]


def norm_with_map(s):
    """Lowercased letters and digits only, with a map from each kept character back to s."""
    out, idx = [], []
    for i, ch in enumerate(s):
        c = ch.lower()
        if c.isalnum():
            out.append(c)
            idx.append(i)
    return "".join(out), idx


def norm(s):
    return "".join(c.lower() for c in s if c.isalnum())


def find(hay, needle, start=0):
    """Position of needle in hay, trying shorter and later slices of the needle if it is not found whole."""
    for size in (90, 60, 40, 28):
        for off in (0, 20, 45, 80, 120):
            frag = needle[off:off + size]
            if len(frag) < min(size, 24):
                continue
            pos = hay.find(frag, start)
            if pos >= 0:
                return max(pos - off, start), size, off
    return -1, 0, 0


def clean(reply):
    """Drop the tail of the quote, footnote links, bare footnote numbers and page furniture."""
    reply = re.sub(r"^[^\n]{0,40}?\(Paras?(graphs?)? [^)]*\)", "", reply, count=1)
    reply = re.sub(r"^\s*\(?P?(ara|aragraphs?|aras?)\s*[\d.&,\s–\-and]*\)\s*\d{0,2}\.?", "", reply)
    reply = re.sub(r"^\s*[\)\].,;:]*", "", reply)
    keep = []
    for line in reply.splitlines():
        t = line.strip()
        if re.fullmatch(r"(https?://\S+|www\.\S+|\d{1,3}|Page \d+ of \d+|\d{1,3}\s+https?://\S+)", t):
            continue
        keep.append(line)
    return "\n".join(keep).strip()


def segment(slug):
    rep_id, gr_ids = REPORTS[slug]
    text = open(os.path.join(HERE, "text", f"{gr_ids[0]}.txt"), encoding="utf-8").read()
    text = text.replace("**", "")
    hay, idx = norm_with_map(text)
    items = items_for(slug)
    located = []
    for it in items:
        nd = norm(re.sub(r"\(Paragraphs? [^)]*\)\s*$", "", it["text"]))
        pos, size, off = find(hay, nd)
        if pos < 0:
            continue
        # end of the quote: look for its last words after the start
        tail = nd[-40:]
        end = hay.find(tail, pos)
        if end < 0 or end - pos > len(nd) * 1.6 + 200:
            end = pos + len(nd)
        else:
            end += len(tail)
        located.append((pos, end, it["n"]))
    located.sort()
    out = {}
    for i, (pos, end, n) in enumerate(located):
        nxt = located[i + 1][0] if i + 1 < len(located) else len(hay)
        a = idx[min(end, len(idx) - 1)] + 1
        b = idx[nxt] if nxt < len(idx) else len(text)
        reply = clean(text[a:b])
        out[n] = {"found": True, "reply": reply}
    # quotes grouped together and answered once: give the following reply to the empty ones
    order = [n for _, _, n in located]
    for i, n in enumerate(order):
        if len(re.sub(r"\W", "", out[n]["reply"])) < 40:
            j = i + 1
            while j < len(order) and len(re.sub(r"\W", "", out[order[j]]["reply"])) < 40:
                j += 1
            if j < len(order):
                out[n]["shared_with"] = [order[j]]
    for it in items:
        out.setdefault(it["n"], {"found": False, "reply": ""})
    kinds = {it["n"]: it["kind"] for it in items}
    found_recs = sum(1 for n, v in out.items() if v["found"] and kinds[n] == "rec")
    n_recs = sum(1 for k in kinds.values() if k == "rec")
    print(f"{slug}: located {sum(v['found'] for v in out.values())}/{len(items)} items, {found_recs}/{n_recs} recommendations")
    json.dump({str(k): out[k] for k in sorted(out)}, open(os.path.join(HERE, "coding", f"gr_{slug}.json"), "w"),
              ensure_ascii=False, indent=1)


if __name__ == "__main__":
    for s in (sys.argv[1:] or REPORTS):
        segment(s)
