# Looking after this site

This guide is for whoever keeps the site going. You don't need to be able to code. The [README](README.md) covers how it is built.

The site is free and unofficial. It shows Lords inquiries and calls for evidence, and tracks the Science and Technology Committee's reports. Parliament doesn't run it.

**If you do nothing, it carries on.** Just after 6am every day it fetches Parliament's public data and rebuilds itself. New inquiries, deadlines, evidence sessions, reports, Government responses and most Lords debates appear on their own. What won't happen on its own is anything that needs reading or judgement: descriptions, presentations, and the record of what followed each recommendation.

## Your monthly check (five minutes)

1. Open the repository's **Actions** tab and choose the latest **Update site** run. A green tick means every page was built.
2. On that run's page, read **What needs a person**. It lists what is overdue and what is coming in the next 45 days.
3. Do those jobs using the table below.

## The 6:05am update

The site updates because a job at [cron-job.org](https://cron-job.org) tells GitHub to rebuild it at 6:05am UK time every day. GitHub has its own schedule too, but it often runs many hours late, so it is only the back-up.

**The cron job is in Thomas's account. If it stops, email him at [thomasa2z@hotmail.com](mailto:thomasa2z@hotmail.com) and he will fix it.**

- **How you'll know:** the site's “Updated” time is in the afternoon or evening instead of just after 6am. After two missed mornings, the daily run also gets a red cross that says the morning trigger has stopped.
- **The likely cause:** the job uses a GitHub access token that expires after a year at most. It was made in late November 2026, so expect this by late November 2027 if it hasn't been renewed.
- **In the meantime:** open **Actions**, choose **Update site**, then **Run workflow**. The site refreshes within about 45 minutes, usually much sooner.

<details>
<summary>How the job is set up, if you ever need to make a new one</summary>

1. On GitHub, make a [fine-grained access token](https://github.com/settings/personal-access-tokens/new). Set the resource owner to `lords-inquiries`, the repository to `lords-inquiries.github.io` only, and the repository permission **Actions** to **Read and write**. Give it nothing else, and never put it in this repository.
2. At cron-job.org, make a job that runs every day at 06:05, Europe/London, with this address:
   `https://api.github.com/repos/lords-inquiries/lords-inquiries.github.io/actions/workflows/update.yml/dispatches`
3. Set the request method to `POST` and the request body to `{"ref":"main"}`.
4. Add these headers: `Accept` = `application/vnd.github+json`; `Authorization` = `Bearer ` followed by the token; `X-GitHub-Api-Version` = `2022-11-28`; `Content-Type` = `application/json`; `User-Agent` = `lords-inquiries-cron`.
5. Choose **Test run**. A response of 204 means it worked. A 403 means the token lacks the Actions permission or is waiting for the organisation's approval.

</details>

## What needs a person, and where it goes

| When this happens | Edit this | Size of job |
| --- | --- | --- |
| The committee launches an inquiry | `st_overrides.json`: add an entry under `inquiries`, using only the committee's own announcement | 10 minutes |
| A response deadline moves | `st_overrides.json` **and** `gr_due` in `reports/<name>.json` | 5 minutes |
| A Lords debate on a report is scheduled | `st_overrides.json` **and** `debate_scheduled` in `impact/<name>.json` | 5 minutes |
| That debate has been held | `impact/<name>.json`: fill in `debate` from Hansard, then delete the entry from `st_overrides.json` | 2 hours |
| The Government responds to a report | `reports/<name>.json`: add `gr`. `impact/<name>.json`: remove `awaiting` and give every recommendation a status, a note and a source. `impact_codes.json`: add the response | A day |
| The committee sends a policy letter, or gets a reply | `st_letters_sessions.json` | 10 minutes |
| The committee publishes a report | Nothing, if you only want it listed. A presentation needs new files in `reports/` and `impact/`, and a short name in `SHORT` in `impact_build.py` | A day or more |
| A reading is over 90 days old | `impact/<name>.json`: check for news, then change `as_of` | An hour a report |

Times are estimates for someone new to the site. An existing entry in each file is the best guide to the format, and most files explain their fields at the top.

## How to make a change

**By hand.** Open the file on GitHub, select the pencil, edit, then **Commit changes**. The tests run first. If you've broken something, a red cross appears and visitors keep seeing the last good version. If all is well, the site updates within about 45 minutes, usually much sooner.

**With an AI assistant.** This is how the site was made. Give the assistant access to this repository and ask in plain words, for example:

> The Government has responded to HL Paper 93. Read HANDOVER.md and the docstring of impact_build.py. Record the response, then draft a status, a note and a source for each recommendation, and list the ones you are least sure of. Run the tests. Don't publish until I've checked it.

Check each status against the Government's own words before you publish.

## The judgements behind "what followed"

The statuses are a reading of the public record, not a measurement. Three rules keep them fair:

- **Cite something public** for every status. If you find nothing, use "No sign found". Don't guess.
- **"Done" means the change happened**, not that it was promised. Promises have their own status.
- **Don't claim the report caused it.** The page says so at the start, and the notes should keep to that.

## If something goes wrong

| What you see | What to do |
| --- | --- |
| A red cross after someone's edit | Open the run and find the failed test, which says what is wrong. To undo the edit, open the commit and choose **Revert** |
| A red cross on a morning run, and the site looks normal | Usually Parliament's data was down. The next run often fixes it. If it lasts two days, Parliament may have changed its data, and a script will need updating |
| "Visitors are seeing yesterday's copy of…" | One page didn't build. The run's log has the error |
| The site updates in the afternoon, or a run says “The morning trigger has stopped” | The cron job has stopped. Email [thomasa2z@hotmail.com](mailto:thomasa2z@hotmail.com), as explained under “The 6:05am update” |
| The “Updated” date on the site is old and there are no recent runs | In **Actions**, choose **Update site**, then **Enable workflow** if it is offered, then **Run workflow**. If it doesn't update the next morning, email Thomas |
| Someone says a status is wrong | Check their source. If they're right, correct `impact/<name>.json` and say what changed in the note |

To run the tests and the check yourself, with Python installed:

```bash
python -m unittest discover tests
python site_check.py --live
```

## Handing over

- [ ] Give the new person a GitHub account with the **Owner** role in the `lords-inquiries` organisation. Keep two owners at all times.
- [ ] Ask them to make any small edit to the `schedule` lines in `.github/workflows/update.yml`. GitHub emails failures to whoever last changed those lines.
- [ ] Decide who runs the 6:05am job. If it is changing hands, set up and test a new one before the old one is switched off.
- [ ] Check that every link works for someone who isn't signed in to anything.
- [ ] Do one job from the table together.
- [ ] Only then remove the previous person's access.

## Closing it down

If nobody wants to keep the site, please don't leave it going out of date. Stop the job at cron-job.org, turn off **Update site** in the Actions tab, and replace the home page with a note saying when it stopped and linking to [committees.parliament.uk](https://committees.parliament.uk/committees/).
