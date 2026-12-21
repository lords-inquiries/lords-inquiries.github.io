# Codebook: Government responses to the Science and Technology Committee

Coded by one coder (Claude, an AI model) from each response's text, one recommendation at a time (conclusions are not coded).
The unit is a recommendation as the committee marked it: the italic paragraphs of the report's
summary of conclusions and recommendations.

## Stance in the Government response (`st`)

Code what the response says about this recommendation's specific ask, not the topic in general.

| code | meaning | typical wording |
|---|---|---|
| `accept` | Agrees, or commits to take the action asked (or a materially equivalent one) as something new | "We agree", "accepts", "will publish …" |
| `partial` | Accepts part of it, or accepts the aim but not the means, or commits to part of the action | "accept in principle", "agree with the aim, but …", a different body to do the job |
| `alt` | Does not take up the ask and offers a different route instead, without saying no (a different body, a different scheme) | "will be overseen by X" when Y was asked for |
| `already` | Says the ask is already met or covered by existing work, with no new commitment of substance | "already implemented", "is already doing this", "existing programmes …" |
| `note` | Neither accepts nor rejects, and does not claim it is already met: notes it, will consider it or keep it under review, or describes loosely related work | "notes", "will consider", "keep under review" |
| `reject` | Says no, disagrees, says it is not appropriate or necessary, or that it has no plans to | "do not agree", "do not support", "no plans to" |
| `none` | The response does not engage with this recommendation's specific ask at all, even if a grouped section nominally covers it | |

Where one part is accepted and another refused, the code is `partial`, unless the refused part is the main ask, in which case it is `reject`.

Explicit acceptance wording ("we agree", "we accept") is coded `accept` even when the response adds that the work is already under way.

## Dated commitment (`dt`)

`true` when the response commits to a new action with a specific time ("this summer", "by the
end of 2021", "in 2025"). "In due course" or "in the coming months" do not count.

## Response format

Each response is also coded as answering recommendation by recommendation, or by theme. In a
response by theme, each recommendation is coded from what the theme's section says about it.

## Later action

The existing impact review's statuses (`done`, `part`, `accepted`, `none`, `rejected`, `back`)
are used as they stand for the eight reports it covers. The three 2021 reports are traced the same
way, with sources.

## Kind of ask and SMART markers

As in the impact review (`impact_build.py` on the main branch): `a.k` is one of publish, research,
plan, policy, money, practice, body; `who` is true when a specific body other than "the
Government" is named to act; `due` when there is a deadline; `num` when there is a number to hit.

## Caveats

One coder, so codes for a sample will be re-checked against a simple keyword rule, and
disagreements reported. Lords committees publish responses some time after receiving them, so
response dates are publication dates.

## Closer look at the six reports since 2022 (`analyse_recent.py`)

These codes cover only the 185 recommendations in Superpower (2022), Neglected pollutants (2023), Long-duration energy storage (2024), Engineering biology (2025), Bleeding to death (2025) and Rebuilding forensic science (2026). One coder (Claude, an AI model) coded them, so treat them as a reading, not a measurement.

### What "done in part" meant (`coding/part_patterns.json`)

Each of the 102 recommendations whose later status is `part` gets one main pattern:

- **A Under way or late**: a step was taken (commissioned, consulted on, promised in a bill, a review started), or delivery is well behind the pace asked, but the thing asked for is not there yet.
- **B Less than asked**: the thing exists, but smaller, narrower or less specific than asked: a pilot, one department or sector, less money, departments instead of named people.
- **C Some parts of a bundle**: the recommendation held several asks and only some were met.
- **D A different route**: the aim was pursued through a different mechanism from the one recommended.
- **E Broad ask, some movement**: the recommendation was too general to be done in full; there is relevant activity.

### Size and money (`coding/size_2022on.json`)

Coded from the recommendation text alone, before looking at what happened.

- `size`: `s` small (publish or clarify something, one process change in one body); `m` medium (a new scheme or a policy change within existing structures); `l` large (a new body or structure, change across government or the economy, or a major policy shift).
- `money`: 1 if doing what was asked would need significant new public money (a new fund, programme or body with a budget); 0 otherwise.

### Vehicle named in the response (`coding/vehicle_2022on.json`)

1 if the response pointed to specific work already under way or scheduled that would deliver at least part of the ask: a scheme being designed, a strategy or plan in preparation, legislation or regulations, a Budget or Spending Review, or a formal review. 0 for general agreement, existing activity described in general terms, "will consider" or "will explore", and refusals. For an `alt` answer, 1 if the alternative was itself under way.

### How the 25 done in full were delivered (`coding/done_routes.json`)

`named_in_response` (vehicle named in the response), `later_or_unnamed_vehicle` (a strategy or scheme the response did not name, often one that came later) or `small_and_direct` (small enough to do directly).

### When later action came (`coding/timing_2022_2024.json`)

For the 85 recommendations done or done in part in Nature-based solutions, Superpower, Neglected pollutants and Long-duration energy storage, months after the Government response of: `first`, the first concrete step after the response that the impact review's notes record; and `current`, the step that brought the recommendation to its current status. `B` means the step was already in hand at or before the response. Dates come from the notes and are approximate (a bare year counts as mid-year). Used to test whether the two-month response window comes too soon for action.

### Short paraphrases (`coding/gists.json`)

A short paraphrase of each of the 260 recommendations, keyed by report prefix and paragraph number (AGE, CAT, BAT, NBS, SUP, POL, LDES, EB, BLD, RFS; the other coding files use FOR for the forensic report). Written to fit one line of the deck's appendix tables; the report has the full wording.
