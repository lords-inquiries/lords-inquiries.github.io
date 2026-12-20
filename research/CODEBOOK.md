# Codebook: Government responses to the Science and Technology Committee

Coded by hand from each response's text, one recommendation at a time (conclusions are not coded).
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
