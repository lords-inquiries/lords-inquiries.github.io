#!/usr/bin/env python3
"""For each report, measure how much of each summary item is set in italics (the committee's own
marking of recommendations), from the official PDF. Needs PyMuPDF (pip install pymupdf)."""
import base64, json, os, re, sys, urllib.request
import fitz  # PyMuPDF

API = "https://committees-api.parliament.uk/api"
HERE = os.path.dirname(os.path.abspath(__file__))
DEBUG = 0
UA = {"User-Agent": "Mozilla/5.0 (compatible; lords-inquiries research)"}


def pdf_bytes(pub_id, doc_id):
    url = f"{API}/Publications/{pub_id}/Document/{doc_id}/OriginalFormat"
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=120) as r:
        body = r.read()
    if body[:1] == b"{":
        body = base64.b64decode(json.loads(body)["data"])
    return body


def italic_by_item(pdf):
    doc = fitz.open(stream=pdf, filetype="pdf")
    started, items, cur = False, {}, None
    expect = 1
    for page in doc:
        for block in page.get_text("dict")["blocks"]:
            for line in block.get("lines", []):
                spans = line["spans"]
                text = "".join(s["text"] for s in spans).strip()
                if not started:
                    if "SUMMARY OF CONCLUSIONS" in text:  # the capitalised heading, not the contents entry
                        started = True
                        print("  summary starts on page", page.number + 1, file=sys.stderr)
                    continue
                if text.upper().startswith("APPENDIX 1"):
                    return items
                m = re.match(r"^(\d{1,3})\.(\s|$)", text)
                if m and int(m.group(1)) == expect:
                    cur = expect
                    items[cur] = [0, 0]
                    expect += 1
                    spans = [dict(s, text=s["text"][len(m.group(0)):] if i == 0 else s["text"]) for i, s in enumerate(spans)]
                if cur is None:
                    continue
                if cur and cur <= 3 and DEBUG < 12:
                    print("  ", cur, [(sp["font"], sp["flags"], sp["text"][:40]) for sp in spans][:3], file=sys.stderr)
                    globals()["DEBUG"] += 1
                for s in spans:
                    n = len(s["text"].strip())
                    if not n or re.fullmatch(r"\(Paragraphs? [^)]*\)?", s["text"].strip()):
                        continue
                    italic = bool(s["flags"] & 2) or "italic" in s["font"].lower() or "oblique" in s["font"].lower()
                    items[cur][1] += n
                    if italic:
                        items[cur][0] += n
    return items


def main():
    fetch_log = json.load(open(os.path.join(HERE, "data", "fetch_log.json")))
    out = {}
    for pub_id in sys.argv[1:]:
        how = fetch_log[pub_id]["how"]          # e.g. api:79148:OriginalFormat:pdf
        doc_id = how.split(":")[1]
        items = italic_by_item(pdf_bytes(pub_id, doc_id))
        out[pub_id] = {n: round(i / t, 3) if t else None for n, (i, t) in items.items()}
        print(pub_id, len(items), "items;", sum(1 for v in out[pub_id].values() if v and v > 0.2), "mostly or partly italic")
    json.dump(out, open(os.path.join(HERE, "data", "italics.json"), "w"), indent=1)


if __name__ == "__main__":
    main()
