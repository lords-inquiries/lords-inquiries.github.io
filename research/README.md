# Research: what happens to Lords Science and Technology Committee recommendations?

On the `research` branch only. Nothing here is built into or published on the website.

- `fetch.py` lists the committee's reports and Government responses from the UK Parliament
  Committees API (`data/inventory.json`), downloads each document and saves its text in `text/`
  (`data/fetch_log.json` records what was found). It runs on GitHub's servers through
  `.github/workflows/research.yml`, which commits the results back to this branch.
- Coding of recommendations, responses and later action follows the scheme in `impact_build.py`
  on the main branch, so the 248 recommendations already coded there stay comparable.

## How the analysis is built

Run in this order (Python 3 with pandas, scipy and statsmodels):

1. `extract_recs.py` pulls the summary of conclusions and recommendations out of the three 2021
   reports; `italics.py` (run on GitHub) measures how much of each item is in italics, which is how
   the committee marks a recommendation. Output: `coding/<report>.json`.
2. `segment_gr.py` splits each Government response into the reply to each quoted recommendation
   (`coding/gr_<report>.json`). Four responses answer by theme and were coded by reading them whole.
3. `coding/stance.json` holds the hand codes for what each response said (see `CODEBOOK.md`);
   `coding/asks_2021.json` and `coding/later_2021.json` hold the kind of ask, SMART markers and later
   action for the 2021 reports, with sources. The other eight reports use the impact review's codes
   from the main branch (`reports/` and `impact/`, read from a checkout at `MAIN_DIR`).
4. `build_dataset.py` joins everything into `data/recs.csv` (one row per recommendation answered).
5. `analyse.py` runs the tests and writes `data/results.json`; `check_coding.py` compares the hand
   codes with a simple keyword rule (`data/coding_check.json`).
6. `analyse_recent.py` takes a closer look at the six reports since 2022: what "done in part" meant,
   the size of each ask, whether it needed new money, and whether the response named a vehicle for it
   (`coding/part_patterns.json`, `size_2022on.json`, `vehicle_2022on.json`, `done_routes.json`), and
   writes `data/results_recent.json`.

## Interactive views (`viz/`)

`viz/build_explorer.py OUT` builds the recommendations explorer, one self-contained page with four views (sort, flow, clock, like), from the coded data and `viz/explorer_template.html`. `viz/build_slides.py SLIDES_DIR EXPLORER_URL blobs.json` writes the five slides at the end of the deck: `viz/sorts_embed.html`, which plays by itself, and four that show the explorer's views live, with a still picture (`blobs.json` gives each picture's address) for viewers who can't load them. Rebuild both if any code changes.
