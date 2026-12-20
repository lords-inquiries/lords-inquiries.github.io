#!/usr/bin/env python3
"""List the Lords Science and Technology Committee's reports and Government responses, and save
the text of each document. Standard library plus pdftotext (poppler-utils) for PDFs."""
import base64, html, json, os, re, subprocess, sys, tempfile, time, urllib.error, urllib.parse, urllib.request
from html.parser import HTMLParser

API = "https://committees-api.parliament.uk/api"
CID = 193
HERE = os.path.dirname(os.path.abspath(__file__))
UA = {"User-Agent": "Mozilla/5.0 (compatible; lords-inquiries research)", "Accept": "*/*"}


def log(*a):
    print(*a, file=sys.stderr, flush=True)


def get(url, tries=4, timeout=90):
    last = None
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
                return r.read(), r.headers.get("Content-Type", ""), r.geturl()
        except urllib.error.HTTPError as e:
            if e.code in (400, 403, 404, 410):
                raise
            last = e
        except Exception as e:
            last = e
        time.sleep(4 * (i + 1))
    raise RuntimeError(f"{url}: {last}")


def api(path, **params):
    q = urllib.parse.urlencode(params, doseq=True)
    body, _, _ = get(f"{API}/{path}" + (f"?{q}" if q else ""))
    return json.loads(body)


def all_items(path, **params):
    out, skip = [], 0
    while True:
        d = api(path, **params, Take=100, Skip=skip)
        items = d.get("items") or []
        out += items
        skip += 100
        if not items or skip >= d.get("totalResults", 0):
            return out


class Text(HTMLParser):
    BLOCK = {"p", "div", "br", "li", "tr", "h1", "h2", "h3", "h4", "h5", "h6", "table", "blockquote", "section"}
    SKIP = {"script", "style", "head", "noscript"}

    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.out, self.skip = [], 0

    def handle_starttag(self, t, a):
        if t in self.SKIP:
            self.skip += 1
        elif t in self.BLOCK:
            self.out.append("\n")
        if t in ("b", "strong"):
            self.out.append("**")

    def handle_endtag(self, t):
        if t in self.SKIP and self.skip:
            self.skip -= 1
        elif t in self.BLOCK:
            self.out.append("\n")
        if t in ("b", "strong"):
            self.out.append("**")

    def handle_data(self, d):
        if not self.skip:
            self.out.append(d)


def html_text(raw):
    p = Text()
    p.feed(raw)
    t = "".join(p.out).replace("\xa0", " ")
    lines = [re.sub(r"[ \t]+", " ", l).strip() for l in t.split("\n")]
    return "\n".join(l for l in lines if l)


def pdf_text(data):
    with tempfile.NamedTemporaryFile(suffix=".pdf") as f:
        f.write(data)
        f.flush()
        return subprocess.run(["pdftotext", "-enc", "UTF-8", f.name, "-"], capture_output=True, check=True).stdout.decode("utf-8", "replace")


def docx_text(data):
    """Paragraph text of a Word file, bold marked with **, with automatic list numbers restored."""
    import io, zipfile
    from xml.etree import ElementTree as ET
    W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    z = zipfile.ZipFile(io.BytesIO(data))
    root = ET.fromstring(z.read("word/document.xml"))
    counters = {}
    out = []

    def on(rpr, tag):
        el = rpr.find(W + tag) if rpr is not None else None
        return el is not None and el.get(W + "val") not in ("0", "false")

    for para in root.iter(W + "p"):
        bits = []
        for run in para.iter(W + "r"):
            t = ""
            for el in run:
                if el.tag == W + "t":
                    t += el.text or ""
                elif el.tag == W + "tab":
                    t += " "
                elif el.tag in (W + "br", W + "cr"):
                    t += "\n"
            if not t:
                continue
            bold = on(run.find(W + "rPr"), "b")
            bits.append(f"**{t}**" if bold and t.strip() else t)
        text = "".join(bits).replace("****", "")
        num = para.find(f"{W}pPr/{W}numPr")
        if num is not None and text.strip():
            nid = (num.find(W + "numId").get(W + "val") if num.find(W + "numId") is not None else "?")
            lvl = int(num.find(W + "ilvl").get(W + "val")) if num.find(W + "ilvl") is not None else 0
            key = (nid, lvl)
            counters[key] = counters.get(key, 0) + 1
            for k in list(counters):
                if k[0] == nid and k[1] > lvl:
                    del counters[k]
            text = f"[list {nid}.{lvl} #{counters[key]}] " + text
        out.append(text)
    return "\n".join(out)


def to_text(data, ctype, url=""):
    if data[:5] == b"%PDF-" or "pdf" in ctype.lower():
        return pdf_text(data), "pdf"
    if data[:4] == b"PK\x03\x04":
        return docx_text(data), "docx"
    return html_text(data.decode("utf-8", "replace")), "html"


def fetch_publication(p):
    """Text of a publication: its attached documents through the API, or its content URL."""
    tried = []
    for d in p.get("documents") or []:
        doc_id = d.get("documentId") or d.get("id")
        fmts = [f.get("fileDataFormat") for f in (d.get("files") or [])]
        for fmt in [f for f in ("Html", "Pdf", "OriginalFormat") if f in fmts] or ["Pdf", "Html"]:
            url = f"{API}/Publications/{p['id']}/Document/{doc_id}/{fmt}"
            try:
                body, ctype, _ = get(url)
                if body[:1] == b"{":
                    j = json.loads(body)
                    body = base64.b64decode(j.get("data") or "")
                    ctype = j.get("contentType") or ("application/pdf" if body[:5] == b"%PDF-" else "text/html")
                text, kind = to_text(body, ctype)
                if len(text) > 500:
                    return text, f"api:{doc_id}:{fmt}:{kind}"
                tried.append(f"{url} short")
            except Exception as e:
                tried.append(f"{url} {e}")
    for key in ("additionalContentUrl", "additionalContentUrl2"):
        url = p.get(key)
        if not url:
            continue
        try:
            body, ctype, final = get(url)
            text, kind = to_text(body, ctype, final)
            if len(text) > 500:
                return text, f"url:{final}:{kind}"
            tried.append(f"{url} short")
        except Exception as e:
            tried.append(f"{url} {e}")
    return None, "; ".join(tried)[:600] or "no document or URL"


def main():
    os.makedirs(os.path.join(HERE, "data"), exist_ok=True)
    os.makedirs(os.path.join(HERE, "text"), exist_ok=True)
    pubs = all_items("Publications", CommitteeId=CID, PublicationTypeIds=[1, 2, 12], SortOrder="PublicationDateAscending")
    business = all_items("CommitteeBusiness", CommitteeId=CID)
    keep = ("id", "description", "publicationStartDate", "hlPaper", "hcNumber", "businesses", "governmentResponses",
            "responseToPublicationId", "additionalContentUrl", "additionalContentUrl2", "respondingDepartment", "documents", "type")
    inv = {"publications": [{k: p.get(k) for k in keep} for p in pubs],
           "business": [{k: b.get(k) for k in ("id", "title", "type", "openDate", "closeDate", "latestReport")} for b in business]}
    with open(os.path.join(HERE, "data", "inventory.json"), "w") as f:
        json.dump(inv, f, ensure_ascii=False, indent=1)
    log(f"{len(pubs)} publications (reports, special reports, Government responses); {len(business)} business items")

    logp = os.path.join(HERE, "data", "fetch_log.json")
    done = json.load(open(logp)) if os.path.exists(logp) else {}
    for p in pubs:
        key = str(p["id"])
        out = os.path.join(HERE, "text", f"{p['id']}.txt")
        if os.path.exists(out) and done.get(key, {}).get("ok"):
            with open(out, encoding="utf-8", errors="replace") as f:
                if not f.read(2).startswith("PK"):  # earlier runs saved Word files undecoded
                    continue
        text, how = fetch_publication(p)
        tname = (p.get("type") or {}).get("name")
        if text:
            with open(out, "w") as f:
                f.write(text)
        done[key] = {"ok": bool(text), "how": how, "chars": len(text or ""), "type": tname,
                     "date": (p.get("publicationStartDate") or "")[:10], "title": p.get("description")}
        log(f"{'OK ' if text else 'NO '} {key} {tname:20} {(p.get('publicationStartDate') or '')[:10]} {len(text or ''):>7} {how[:110]}")
    with open(logp, "w") as f:
        json.dump(done, f, ensure_ascii=False, indent=1)
    ok = sum(1 for v in done.values() if v["ok"])
    print(f"Fetched text for {ok} of {len(done)} publications")


if __name__ == "__main__":
    main()
