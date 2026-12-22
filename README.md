# Open House of Lords inquiries and calls for evidence

A free, unofficial website listing every current inquiry run by a House of Lords select committee (plus joint committees with Lords members), with open calls for evidence at the top, each with a countdown to its deadline.

**Live site:** https://lords-inquiries.github.io/

## How it works

- `build.py` queries the public [UK Parliament Committees API](https://committees-api.parliament.uk) for every Lords and joint committee, collects their open committee business, and keeps inquiries plus anything with an open written-evidence period. One-off and regular evidence sessions are left out.
- It writes a static site to `site/`: `index.html` (the page), `data.json` (the data, for reuse) and `feed.xml` (an RSS feed of open calls).
- A GitHub Actions workflow (`.github/workflows/update.yml`) runs every morning, rebuilds the site and publishes it with GitHub Pages. A job at [cron-job.org](https://cron-job.org) starts it at 6:05am UK time; GitHub's own schedule (three slots) is the back-up, because it often runs hours late. If the API returns suspiciously little data, the build stops and yesterday's site stays up.
- The three main pages (the home page, `/inquiries/` and `/science-and-technology/`) keep their data in one script, which draws their lists in the browser. The build runs the same script with Node (`prerender.js`) and writes the lists into the page, so they can be read with JavaScript off and by search engines. If there is no Node, or it fails, the build log says so and the page is published without them; browsers still draw it.
- `site_common.py` holds what those pages share: each page's title, description and link-preview image, and the typefaces (Libre Franklin and Source Serif 4, SIL Open Font License, in `assets/fonts/`), so nothing is loaded from other sites. The preview images are in `assets/previews/`; `python assets/previews/make.py` redraws them (it needs Chrome).

No dependencies beyond the Python 3.9+ standard library, and optionally Node.

## Report recommendation explorers

`recs_build.py` turns each report in `reports/` into two linked pages:

- `/recommendations/<name>/`: the report in brief, a scrolling slide presentation of its central finding, priorities and main recommendations (from `reports/<name>.deck.html`). The reports tracker links here from its row for the report and, unless the report's JSON turns it off, from a card at the top of the page.
- `/recommendations/<name>/explore/`: the explorer, with a map of the report where every numbered paragraph is a band, highlighting by who is asked to act, topic or priority, a diagram of who is asked to act, and the full text section by section.

`/recommendations/` is a gallery of them all: a card for each report and a smaller one for each policy letter, and a search across every report's numbered conclusions and recommendations (`gallery_template.html`; the text it searches is in `all.json`, loaded when someone uses it). A new report or letter gets its card automatically.

Reports so far:

- [Innovation in the NHS: Personalised Medicine and AI—lost opportunities?](https://lords-inquiries.github.io/recommendations/innovation-in-the-nhs/) (HL Paper 93, 2026–27)
- [Rebuilding forensic science for criminal justice: an urgent need](https://lords-inquiries.github.io/recommendations/rebuilding-forensic-science/) (HL Paper 256, 2024–26)
- [Bleeding to death: the science and technology growth emergency](https://lords-inquiries.github.io/recommendations/bleeding-to-death/) (HL Paper 192, 2024–26)
- [Don’t fail to scale: seizing the opportunity of engineering biology](https://lords-inquiries.github.io/recommendations/engineering-biology/) (HL Paper 55, 2024–26)
- [Long-duration energy storage: get on with it](https://lords-inquiries.github.io/recommendations/long-duration-energy-storage/) (HL Paper 68, 2023–24)
- [The neglected pollutants: the effects of artificial light and noise on human health](https://lords-inquiries.github.io/recommendations/neglected-pollutants/) (HL Paper 232, 2022–23)
- [“Science and technology superpower”: more than a slogan?](https://lords-inquiries.github.io/recommendations/science-and-technology-superpower/) (HL Paper 47, 2022–23)
- [Nature-based solutions: rhetoric or reality?](https://lords-inquiries.github.io/recommendations/nature-based-solutions/) (HL Paper 147, 2021–22)

Each `reports/<name>.json` is transcribed from the report's summary of conclusions and recommendations and checked against the paragraphs in the body of the report, which also gives whether each is a conclusion (bold) or a recommendation (bold italic), its page, and the page of every paragraph. Who is asked to act, the topics and the grouping under the committee's headline priorities are read from the wording by hand. Optional fields in the JSON set report-specific wording in the explorer (`priorities_label`, `priorities_note`, `priority_phrase`, `priorities_short`, `finding_note`, and `gr` once the Government has responded). `lead`, a list of the lead departments, is shown in the explorer and replaces the API's responding department on the reports tracker. The presentation's figures and quotes come from the report, with paragraph numbers, except that the second halves of the science and technology superpower, neglected pollutants and nature-based solutions presentations, on what followed each report, link their own sources (the neglected pollutants one also charts Defra’s published noise exposure data); the status of each recommendation, there, in the explorers and on the last slide of the Bleeding to Death presentation, is read from `impact/<name>.json`, so change it in that file; the long-duration energy storage maps use Natural Earth outlines (public domain). `card` sets the report's card, or is `false` for no card (the tracker's row still links to the presentation); with `"tracker": false` in it, the card is in the gallery but not among the few at the top of the tracker: `motif` (`drops`, `caverns`, `helix` or `peaks`, drawn from the numbered paragraphs as the presentation draws them; anything else gets plain bands) and the presentation's colours (`bg`, `fg`, `mute`, `hi`, and optionally `rr`/`rc` for recommendations and conclusions, `glass`, and `link` if `hi` is too dark for small text). `reports/<name>.og.png` is the link-preview image. `reports/<name>.summary.html` is the report on one slide, and `reports/<name>.summary.pdf` a printed copy that the workflow refreshes. The Bleeding to Death presentation also prints as a handout, one slide a page: open it with `?paper`, or use the browser's print command; the workflow saves it as `slides.pdf`. `python recs_build.py --check` validates the files. The typefaces (Archivo, Newsreader; SIL Open Font License) are in `recs_assets/fonts/`. Old links to the explorer at the report's own address are redirected to `explore/`.

## Running it yourself

```bash
python build.py                    # live data -> site/
python build.py --sample tests/sample.json --now 2026-11-25T23:30:00Z --out /tmp/site   # offline test
python recs_build.py --out site/recommendations   # report presentations and explorers
python -m unittest discover tests  # offline tests of the data files and every page
python site_check.py --live        # what needs a person, and what is coming up
```

The workflow runs the tests first, so a change that breaks something is not published. If one page fails to build on the day, `site_check.py` puts back yesterday's copy from the live site and the run is marked as failed. **[HANDOVER.md](HANDOVER.md)** is the guide to looking after the site.

To refresh the site straight away, open the **Actions** tab, choose **Update site**, then **Run workflow**.

## Notes

- Committees sometimes keep older inquiries marked as current after reporting; the site follows Parliament's own status.
- API dates are UK local time; the site shows deadlines in UK time.
- This is not an official Parliament service. Always check the committee's own page before submitting evidence.

## Science and Technology Committee tracker

`st_build.py` builds `/science-and-technology/`: the committee's reports with links to evidence, Government responses and Lords debates (found in Hansard), plus upcoming evidence sessions and a subscribable calendar (`sessions.ics`). The page starts with "The reports in brief": a card for each report with a presentation in `reports/`, unless its card sets `"tracker": false`, newest first and in that presentation's colours and motif, and a link to the gallery of all of them. Below it, one line names the committee's current inquiry and says how long is left to respond; it opens to what the inquiry asks, each public evidence session so far with its witnesses, transcripts and recording, and the next session. It comes from the main page's `data.json` (`--data`) and the Committees API, and disappears once the committee has reported.

`st_overrides.json` holds what the APIs don't have. For a current inquiry, that is a sentence or two on what it asks, taken from the committee's own announcement, with links to the announcement and the call for evidence: a new inquiry needs a new entry, and until it has one the page shows its title, dates and sessions. For a report, it is a Lords debate that has been scheduled (its box shows the date in light green, marked "Scheduled", until Hansard has a debate on the report on or after that date) or a Government response deadline that has moved. The file explains its format; the build log says when an entry no longer matches or is no longer needed.

`st_letters_sessions.json` (**beta**) is a hand-picked list behind two sections near the bottom of the tracker: the committee's policy letters to ministers since 2021, each with the evidence behind it, the letter and the Government's reply, and its one-off evidence sessions since 2021 (Secretaries of State, the leaders of science bodies, single topics), each linking to its transcript. Edit it directly: `"show": false` keeps an entry in the file but off the page, and the file explains the other fields. On live builds the log looks up every letter, response and transcript in the Committees API and lists any whose document or date doesn't match.

`letters_build.py` (**trial**) builds a short presentation for a policy letter from `letters/<slug>.json`, at `/letters/<slug>/`: why the committee wrote, what it heard, what the letter asked or recommended (in its own bold and italic wording) and how the Government's reply answered each point. All letters share `letter_template.html`; a letter in `st_letters_sessions.json` links to its presentation with `"viz"`. Letters are not on the shelf of reports in brief, but have their own shelf in the gallery at `/recommendations/`, where `/letters/` forwards to. There are six so far: clinical academics, maths education, nature-based solutions at COP26, people and skills, science visas and vaccine resilience. The maths education letter asks questions; the others set `"asks"` to name what they ask for or recommend, and label each one.

`evidence_build.py` (**beta**) builds a full-text search of the committee's oral and written evidence since 2016. Document text is cached between runs with the Actions cache, and [Pagefind](https://pagefind.app) builds a static search index; only the index is published, and results link to the official documents.

## Committees at a glance

`committees_build.py` builds the home page (`/`): every Lords and joint committee with its chair, current inquiries (from the main page's `data.json`), next public evidence session and latest report. Which group each committee sits in (sessional, international, ad hoc, joint and legislative, domestic) is set in `committees_groups.json`; committees not listed there are placed by type.

## Site structure

- `/` the committees dashboard (`committees_build.py`); its data is at `/committees/data.json`, and `/committees/` forwards to `/`.
- `/inquiries/` open inquiries and calls for evidence (`build.py`); its data and RSS feed stay at `/data.json` and `/feed.xml`.
- `/science-and-technology/` the Science and Technology Committee's current inquiry and reports tracker (`st_build.py`).
- `/recommendations/` the gallery of report and letter presentations, with a search (`recs_build.py`); each report's presentation, explorer and one-slide summary are below it, and `/recommendations/summaries/` is a slideshow of the summaries.
- `/letters/<slug>/` the policy letter presentations (`letters_build.py`).
- `/fonts/`, `/previews/` and `/icon.svg` the main pages' typefaces, link-preview images and icon, copied from `assets/` by `build.py`.
