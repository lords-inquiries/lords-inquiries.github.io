# Research: what happens to Lords Science and Technology Committee recommendations?

Work in progress on the `research` branch. Nothing here is built into or published on the website.

- `fetch.py` lists the committee's reports and Government responses from the UK Parliament
  Committees API (`data/inventory.json`), downloads each document and saves its text in `text/`
  (`data/fetch_log.json` records what was found). It runs on GitHub's servers through
  `.github/workflows/research.yml`, which commits the results back to this branch.
- Coding of recommendations, responses and later action follows the scheme in `impact_build.py`
  on the main branch, so the 248 recommendations already coded there stay comparable.
