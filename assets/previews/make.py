#!/usr/bin/env python3
"""Draw the link-preview images of the site's main pages (1200 by 630 pixels, beside this file).

Each is a small picture of its page: the committees' cards, the list of inquiries, the reports' four stages,
the drawings from the report presentations, the one-slide summaries. There are no counts or dates on them, because
the sites that show previews keep an image for weeks.

    python assets/previews/make.py            # all of them; needs Chrome
    python assets/previews/make.py home       # one of them

The report and letter presentations have their own images (reports/*.og.png and letters/*.og.png).
"""
import functools
import glob
import http.server
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(HERE))
sys.path.insert(0, ROOT)

CSS = """
@font-face{font-family:"Libre Franklin";src:url(/fonts/libre-franklin-latin-wght-normal.woff2) format("woff2");font-weight:100 900}
@font-face{font-family:"Source Serif 4";src:url(/fonts/source-serif-4-latin-opsz-normal.woff2) format("woff2");font-weight:200 900}
@font-face{font-family:"Archivo";src:url(/recommendations/fonts/archivo-latin-wdth-normal.woff2) format("woff2");font-weight:100 900;font-stretch:62% 125%}
*{box-sizing:border-box}
body{margin:0;width:1200px;height:630px;overflow:hidden;position:relative;font:400 28px/1.4 "Libre Franklin",sans-serif;background:#8E1325;color:#fff}
body::after{content:"";position:absolute;left:0;right:0;bottom:0;height:12px;background:#C9A227}
h1{font:600 78px/1.02 "Source Serif 4",serif;margin:0;letter-spacing:-.01em}
.t{position:absolute;left:64px;top:0;bottom:12px;width:478px;display:flex;flex-direction:column;justify-content:center;gap:26px}
.t p{margin:0;color:#F6DFE3;font-size:29px;line-height:1.36}
.r{position:absolute;left:600px;top:0;right:0;bottom:12px;overflow:hidden}
b{display:block;height:11px;border-radius:3px;background:#1B1517}
i{display:block;height:8px;border-radius:3px;background:#C9BDC1}
"""


def home():
    cards = []
    for k in range(12):
        hot = k == 4
        rows = "".join(f'<i style="width:{w}%;margin-top:15px"></i><u style="width:{c}px{";background:#A3172B" if hot and j == 0 else ""}"></u>'
                       for j, (w, c) in enumerate(((82 - 7 * (k % 4), 74), (64 + 9 * (k % 3), 58))[:2 - (k % 5 == 3)]))
        cards.append(f'<div class="c{" hot" if hot else ""}"><b style="width:{58 + 11 * (k % 4)}%;height:14px"></b>{rows}</div>')
    return ("""<style>.g{position:absolute;left:0;top:-58px;width:690px;display:grid;grid-template-columns:repeat(3,1fr);gap:18px}
.c{height:166px;background:#FBF7F8;border-top:7px solid #D9CCD0;border-radius:8px;padding:22px 20px}.c.hot{border-top-color:#D4485B;box-shadow:0 0 0 5px #C9A227}
u{display:block;height:17px;margin-top:9px;border-radius:99px;background:#EBDADD}</style>
<div class="t"><h1>Lords committees at a glance</h1><p>What every select committee is working on now</p></div><div class="r"><div class="g">""" + "".join(cards) + "</div></div>")


def inquiries():
    chip = {"o": ("Accepting evidence", "#A3172B", "#fff"), "w": ("Under way", "#F3E6E8", "#1B1517"), "r": ("Report published", "#EFE7CF", "#1B1517")}
    rows = []
    for w, w2, s in ((70, 44, "o"), (54, 58, "o"), (76, 38, "o"), (62, 50, "w"), (48, 62, "w"), (72, 42, "r"), (58, 54, "w"), (66, 40, "r")):
        t, bg, fg = chip[s]
        rows.append(f'<div class="w"><div><b style="width:{w}%"></b><i style="width:{w2}%;margin-top:13px"></i></div><span style="background:{bg};color:{fg}">{t}</span></div>')
    return ("""<style>h1{font-size:64px;line-height:1.04}.p{position:absolute;left:0;top:44px;width:600px;background:#fff;border-radius:10px 0 0 0;padding:14px 0 0 36px}
.w{display:grid;grid-template-columns:1fr 268px;align-items:center;height:78px;border-bottom:2px solid #E6DFE1}
.w span{justify-self:start;font-weight:600;font-size:22px;line-height:1;padding:9px 15px;border-radius:99px;white-space:nowrap}</style>
<div class="t"><h1>Open House of Lords inquiries and calls for evidence</h1><p>On one page, with the time left to respond</p></div><div class="r"><div class="p">""" + "".join(rows) + "</div></div>")


def science_and_technology():
    names = ("Evidence", "Report", "Response", "Debate")
    rows = []
    for w, done, sched in ((66, 2, 0), (78, 3, 1), (54, 4, 0), (70, 4, 0), (60, 4, 0)):
        boxes = "".join(f'<span class="{"d" if j < done else "s" if j == done and sched else ""}">{n}</span>' for j, n in enumerate(names))
        rows.append(f'<div class="w"><b style="width:{w}%;height:13px"></b><div class="k">{boxes}</div></div>')
    return ("""<style>h1{font-size:66px;line-height:1.03}.p{position:absolute;left:0;top:44px;width:660px;height:600px;background:#fff;border-radius:10px 0 0 0;padding:6px 0 0 36px}
.w{padding:22px 0 20px;border-bottom:2px solid #E6DFE1}.k{display:grid;grid-template-columns:repeat(4,1fr);gap:9px;margin-top:16px;width:588px}
.k span{background:#F1EEEF;color:#8A7E82;border:2px solid transparent;border-radius:6px;font-weight:600;font-size:21px;padding:9px 12px 8px}
.k .d{background:#F7E4E7;border-color:#ECC7CD;color:#8E1325}.k .s{background:#E3F3E6;border-color:#B9E0C2;color:#1D6B35}</style>
<div class="t"><h1>Science and Technology Committee: reports tracker</h1><p>From evidence to debate in the Lords</p></div><div class="r"><div class="p">""" + "".join(rows) + "</div></div>")


def recommendations():
    import st_build
    tiles = []
    for path in glob.glob(os.path.join(ROOT, "reports", "*.json")):
        with open(path, encoding="utf-8") as f:
            d = json.load(f)
        c = {**st_build.CARD_DEFAULT, **(d.get("card") or {})}
        tiles.append((d["published"], f'<div style="background:{c["bg"]}"><svg viewBox="0 0 480 212" preserveAspectRatio="xMidYMid meet">{st_build.MOTIFS[c["motif"]](d["recs"], c)}</svg></div>'))
    tiles.sort(reverse=True)
    return ("""<style>.t{width:366px}h1{font-size:76px}.r{left:480px;display:grid;grid-template:repeat(4,minmax(0,1fr))/1fr 1fr;bottom:0;z-index:1}
.r div{display:flex;align-items:center;justify-content:center;min-height:0;padding:12px 22px}.r svg{width:100%;height:100%;min-height:0}</style>
<div class="t"><h1>The reports, visualised</h1><p>From the Lords Science and Technology Committee</p></div><div class="r">""" + "".join(t for _, t in tiles) + "</div>")


def summaries():
    with open(os.path.join(SITE, "recommendations", "summaries", "order.txt"), encoding="utf-8") as f:
        slugs = f.read().split()
    slides = "".join(f'<img src="/shots/{s}.png" alt="">' for s in reversed(slugs))
    return ("""<style>body{background:#D3D8DC;color:#17202A}body::after{background:#17202A}.t{width:350px}h1{font:750 84px/.98 "Archivo";font-stretch:72%;letter-spacing:-.01em}.t p{color:#3F4A55}
.r{left:440px}.g{position:absolute;left:0;top:-46px;width:800px;display:grid;grid-template-columns:1fr 1fr;gap:20px}
img{display:block;width:100%;border-radius:4px;box-shadow:0 8px 24px rgba(23,32,42,.26)}</style>
<div class="t"><h1>The reports, one slide each</h1><p>From the Lords Science and Technology Committee</p></div><div class="r"><div class="g">""" + slides + "</div></div>")


PANELS = {"home": home, "inquiries": inquiries, "science-and-technology": science_and_technology,
          "recommendations": recommendations, "summaries": summaries}


def main():
    global SITE
    want = sys.argv[1:] or list(PANELS)
    chrome = next(c for c in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser") if shutil.which(c))
    with tempfile.TemporaryDirectory() as SITE:
        import site_common
        site_common.copy_assets(SITE)
        subprocess.run([sys.executable, os.path.join(ROOT, "recs_build.py"), "--out", os.path.join(SITE, "recommendations")], check=True, stdout=subprocess.DEVNULL)
        handler = functools.partial(type("Quiet", (http.server.SimpleHTTPRequestHandler,), {"log_message": lambda *a: None}), directory=SITE)
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        base = f"http://127.0.0.1:{server.server_port}/"

        def shoot(url, out, w, h):
            subprocess.run([chrome, "--headless=new", "--no-sandbox", "--disable-gpu", "--disable-background-networking", "--no-first-run", "--hide-scrollbars", f"--window-size={w},{h}",
                            "--virtual-time-budget=8000", f"--screenshot={out}", url], check=True, capture_output=True, timeout=120)
        if "summaries" in want:
            os.makedirs(os.path.join(SITE, "shots"))
            with open(os.path.join(SITE, "recommendations", "summaries", "order.txt"), encoding="utf-8") as f:
                for slug in f.read().split():
                    shoot(f"{base}recommendations/{slug}/summary/?bare", os.path.join(SITE, "shots", slug + ".png"), 1440, 810)
        for name in want:
            with open(os.path.join(SITE, name + ".html"), "w", encoding="utf-8") as f:
                f.write(f'<!DOCTYPE html><html lang="en-GB"><meta charset="utf-8"><style>{CSS}</style><body>{PANELS[name]()}</body></html>')
            shoot(f"{base}{name}.html", os.path.join(HERE, name + ".png"), 1200, 630)
            print(name + ".png", os.path.getsize(os.path.join(HERE, name + ".png")))


if __name__ == "__main__":
    main()
