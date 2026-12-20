#!/usr/bin/env python3
"""Pull the numbered conclusions and recommendations out of a report's
'Summary of conclusions and recommendations' (text from fetch.py)."""
import json, re, sys

REC = re.compile(r"\b(we recommend|recommend that|should|must|we urge|urge the|we call on|calls? on the|need(s)? to|it is essential that|ought to|we ask)\b", re.I)


def extract(path):
    lines = open(path).read().split("\n")
    start = max(i for i, l in enumerate(lines) if l.strip().upper() == "SUMMARY OF CONCLUSIONS AND RECOMMENDATIONS")
    end = next(i for i in range(start, len(lines)) if lines[i].strip().upper().startswith("APPENDIX 1"))
    body = lines[start + 1:end]
    items, cur, heading, pending_heading = [], None, None, []
    for l in body:
        s = l.strip()
        if not s or re.fullmatch(r"\d{1,3}", s) and cur and cur["done"]:
            pass
        m = re.match(r"(\d{1,3})\.(?:\s+(.*))?$", s)
        if m and (cur is None or cur["done"]) and int(m.group(1)) == len(items) + 1:
            if pending_heading:
                heading = " ".join(pending_heading)
                pending_heading = []
            cur = {"n": int(m.group(1)), "heading": heading, "lines": [], "done": False}
            items.append(cur)
            rest = (m.group(2) or "").strip()
            if rest:
                cur["lines"].append(rest)
                if re.search(r"\(Paragraphs? [\d.–\-, and]+\)\s*$", rest):
                    cur["done"] = True
            continue
        if cur and not cur["done"]:
            if s:
                cur["lines"].append(s)
            if re.search(r"\(Paragraphs? [\d.–\-, and]+\)\s*$", " ".join(cur["lines"][-3:])):
                cur["done"] = True
        elif s and not re.match(r"^(Below is a list|\(recommendations appear)", s, re.I) and not re.fullmatch(r"\d{1,3}", s):
            pending_heading.append(s)
    out = []
    for it in items:
        text = re.sub(r"\s+", " ", " ".join(it["lines"])).replace("- ", "-").strip()
        para = re.search(r"\((Paragraphs? [^)]+)\)\s*$", text)
        text = re.sub(r"\s*\(Paragraphs? [^)]+\)\s*$", "", text)
        out.append({"n": it["n"], "heading": it["heading"], "para": para.group(1) if para else None,
                    "kind": "rec" if REC.search(text) else "con", "text": text})
    return out


if __name__ == "__main__":
    src, dest = sys.argv[1], sys.argv[2]
    recs = extract(src)
    nums = [r["n"] for r in recs]
    assert nums == list(range(1, len(nums) + 1)), f"numbering gap: {nums}"
    json.dump(recs, open(dest, "w"), ensure_ascii=False, indent=1)
    print(f"{dest}: {len(recs)} items, {sum(r['kind']=='rec' for r in recs)} recommendations")
