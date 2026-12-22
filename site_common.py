#!/usr/bin/env python3
"""Shared by the page builders: titles, descriptions and preview images for the site's main pages, the
typefaces they use, and a copy of each page's lists for readers without JavaScript.

    head(key, prefix)         the tags in a page's <head>: title, description, link preview and icon
    preview(key)              only the link-preview image, for a page with its own title and description
    fonts(prefix)             the @font-face rules for Libre Franklin and Source Serif 4 (assets/fonts/)
    prerender(page, url)      the page with its lists already written in (see prerender.js)
    copy_assets(root)         assets/ copied into the built site: /fonts/, /previews/ and /icon.svg

The preview images are drawn by assets/previews/make.py, run by hand, and committed.
Standard library only; prerender() also needs Node, and leaves the page as it is if there is none.
"""
import html
import os
import shutil
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SITE_URL = "https://lords-inquiries.github.io/"

# page: (path, title, description, preview image, what the image shows)
PAGES = {
    "home": ("", "Lords committees at a glance",
             "What every House of Lords select committee is working on: current inquiries, open calls for evidence, "
             "the next public evidence session and the latest report. Updated daily.",
             "home.png", "Lords committees at a glance, beside a grid of cards, one for each committee"),
    "inquiries": ("inquiries/", "Open House of Lords inquiries and calls for evidence",
                  "Every current inquiry by a House of Lords committee on one page, with the open calls for evidence "
                  "first and the time left to respond. Updated daily.",
                  "inquiries.png", "Open House of Lords inquiries and calls for evidence, beside a list of inquiries and their stages"),
    "science-and-technology": ("science-and-technology/", "Lords Science and Technology Committee: reports tracker",
                               "Interactive guides to the House of Lords Science and Technology Committee’s reports, and every report "
                               "since 2016 with its evidence, the Government’s response and the Lords debate. Updated daily.",
                               "science-and-technology.png", "The committee’s reports tracker, showing each report’s four stages from evidence to debate"),
    "recommendations": ("recommendations/", "Lords Science and Technology Committee: the reports, visualised",
                        "Interactive presentations of the House of Lords Science and Technology Committee’s reports and letters: "
                        "the evidence, what the committee concluded and what it asked for.",
                        "recommendations.png", "The reports, visualised, beside the drawing from each report’s presentation"),
    "summaries": ("recommendations/summaries/", "", "", "summaries.png", "The reports, one slide each, beside a wall of the slides"),
}
LATIN = ("U+0000-00FF,U+0131,U+0152-0153,U+02BB-02BC,U+02C6,U+02DA,U+02DC,U+0304,U+0308,U+0329,U+2000-206F,U+20AC,"
         "U+2122,U+2191,U+2193,U+2212,U+2215,U+FEFF,U+FFFD")
LATIN_EXT = ("U+0100-02BA,U+02BD-02C5,U+02C7-02CC,U+02CE-02D7,U+02DD-02FF,U+1D00-1DBF,U+1E00-1E9F,U+1EF2-1EFF,U+2020,"
             "U+20A0-20AB,U+20AD-20C0,U+2113,U+2C60-2C7F,U+A720-A7FF")


def log(*a):
    print(*a, file=sys.stderr, flush=True)


def fonts(prefix):
    """@font-face rules for the main pages' two typefaces; prefix is the way to the site's root."""
    out = []
    for family, name, weight in (("Libre Franklin", "libre-franklin-{}-wght-normal", "100 900"),
                                 ("Source Serif 4", "source-serif-4-{}-opsz-normal", "200 900")):
        for sub, rng in (("latin-ext", LATIN_EXT), ("latin", LATIN)):
            out.append(f'@font-face{{font-family:"{family}";src:url({prefix}fonts/{name.format(sub)}.woff2) format("woff2");'
                       f"font-weight:{weight};font-style:normal;font-display:swap;unicode-range:{rng}}}")
    return "\n".join(out)


def preview(key, site_url=SITE_URL):
    """The link-preview image for a page whose title and description are its own."""
    _, _, _, image, alt = PAGES[key]
    e = html.escape
    return (f'<meta property="og:image" content="{e(site_url)}previews/{image}">\n'
            '<meta property="og:image:width" content="1200">\n<meta property="og:image:height" content="630">\n'
            f'<meta property="og:image:alt" content="{e(alt)}">\n'
            '<meta name="twitter:card" content="summary_large_image">')


def head(key, prefix, site_url=SITE_URL, title=None, desc=None):
    """Title, description, link preview and icon for one of the main pages."""
    path, t, d, _, _ = PAGES[key]
    t, d, e = title or t, desc or d, html.escape
    return (f'<title>{e(t)}</title>\n<meta name="description" content="{e(d)}">\n'
            f'<link rel="canonical" href="{e(site_url + path)}">\n'
            f'<link rel="icon" href="{prefix}icon.svg" type="image/svg+xml">\n'
            '<meta property="og:type" content="website">\n'
            f'<meta property="og:title" content="{e(t)}">\n<meta property="og:description" content="{e(d)}">\n'
            f'<meta property="og:url" content="{e(site_url + path)}">\n' + preview(key, site_url))


def prerender(page, url):
    """Run the page's own script outside a browser and write what it draws into the page. If that fails,
    the page is returned as it was: it still works for everyone whose browser runs scripts."""
    node = shutil.which("node")
    if not node:
        log(f"{url}: no Node here, so the lists are not written into the page")
        return page
    try:
        r = subprocess.run([node, os.path.join(HERE, "prerender.js"), url], input=page.encode("utf-8"),
                           capture_output=True, timeout=90)
        out = r.stdout.decode("utf-8")
        if r.returncode == 0 and out.rstrip().endswith("</html>") and len(out) > len(page):
            log(f"{url}: {r.stderr.decode('utf-8').strip()}")
            return out
        log(f"{url}: the lists could not be written into the page: {r.stderr.decode('utf-8', 'replace').strip()[:400]}")
    except Exception as ex:
        log(f"{url}: the lists could not be written into the page: {ex}")
    return page


def copy_assets(root):
    """The typefaces, preview images and icon, into the built site."""
    for folder, ext in (("fonts", (".woff2", ".txt")), ("previews", (".png",))):
        dest = os.path.join(root, folder)
        os.makedirs(dest, exist_ok=True)
        for name in sorted(os.listdir(os.path.join(HERE, "assets", folder))):
            if name.endswith(ext):
                shutil.copy(os.path.join(HERE, "assets", folder, name), dest)
    shutil.copy(os.path.join(HERE, "assets", "icon.svg"), root)
