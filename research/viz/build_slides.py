"""Write the five interactive slides at the end of the deck. Usage: build_slides.py SLIDES_DIR EXPLORER_URL blobs.json"""
import html, json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from build_explorer import data
H = os.path.dirname(os.path.abspath(__file__)); OUT, URL = sys.argv[1:3]; BLOB = json.load(open(sys.argv[3])); e = html.escape
ASK = ['publish', 'practice', 'policy', 'plan', 'research', 'money', 'body']; RESP = ['accept', 'partial', 'already', 'note', 'alt', 'none', 'reject']
codes = ''.join(f"{r[0]}{ASK.index(r[2])}{RESP.index(r[4])}{ {'done': 0, 'part': 1, 'accepted': 2}.get(r[6], 3) }" for r in data()['rows'])
assert len(codes) == 1040
emb = open(f'{H}/sorts_embed.html', encoding='utf-8').read().replace('__CODES__', codes).strip()
assert len(emb.encode()) < 16000, len(emb.encode())
foot = lambda s: f'<div class="foot"><p class="src">{e(s)}</p><div class="pg"></div></div>'
S = {'viz-sorts': f'''<section id="viz-sorts">
<p class="eyebrow">Interactive views</p>
<h2>260 recommendations, sorted four ways</h2>
<x-embed style="position:absolute;left:128px;top:270px;width:1664px;height:672px">{emb}</x-embed>
{foot('One square per recommendation, coloured by what had happened by December 2026. Plays by itself.')}
<aside>This slide plays by itself and loops: the same 260 squares regroup by report, by what was asked, by what the Government said and by what happened. The colours never change, so watch where the orange (nothing happened) collects: in asks for a new or reformed body, in refusals, and in the newest report, on forensic science, which has had least time. The next four slides are live: you can use them while presenting.</aside>
</section>
'''}
for sid, part, h2, alt, src, note in [
    ('viz-sort', 'sort', 'Sort them yourself, and read any one', 'Squares for 260 recommendations stacked by kind of ask and coloured by what happened. New or reformed bodies have the largest share that saw nothing.',
     'Paraphrases are ours; the tracker has the full wording for the seven reports since 2022.',
     'Live. The buttons regroup the squares; pointing at one, or tapping it, shows the recommendation, the response and what followed, with a link to the full text on the tracker. The search box picks out a topic: try hydrogen, noise or visa. Work already under way splits the six reports since August 2022 by whether the response named a scheme, strategy or Budget that could deliver the recommendation.'),
    ('viz-flow', 'flow', 'Follow any group from the ask to the outcome', 'Flow diagram of 260 recommendations from what was asked, to what the Government said, to what happened, to whether the problem has gone.',
     'Whether the problem has gone was judged only for recommendations done or in part, in the seven reports since 2022.',
     'Live. Pick any step to trace only the recommendations that went through it, in both directions. Good ones to try: Noted, will consider, where 21 of 46 saw nothing but 8 were done; Refused, where 15 of 21 saw nothing; and Solved, on the far right, to see how the 13 solved problems began: 6 had been accepted in whole or in part, and none refused.'),
    ('viz-clock', 'clock', 'Press play to see when action came', 'Four panels, one per report from 2022 to 2024, with a row for each recommendation and dots marking the first step and the step that brought it to its current status.',
     'Months after the Government response, from dates in the impact review’s notes; approximate.',
     'Live. Press Play, or drag the slider, to run the clock forward from the Government response. At the response, 13 of 104 recommendations were already where they are now; after one year, 40; after two, 56; by December 2026, 85. The column of dots at two and a quarter years in the S&T superpower panel is the Industrial Strategy and the spending decisions of June 2025. The grey area has not happened yet: the later reports have had less time.'),
    ('viz-like', 'like', 'Drafting one? See what happened to ones like it', 'A form describing a recommendation beside bars showing how the Government answered 34 past asks for a new or reformed body, what happened to them, and a list of them.',
     'A record of past recommendations, not a forecast. Size and money are coded only for the six reports since August 2022.',
     'Live. Describe a draft recommendation to see how similar ones were answered, what happened to them, and which they were. It opens on asks for a new or reformed body: 34 matches, 17 of which saw nothing. With fewer than ten matches it shows counts, not percentages: treat those as examples to read, not odds. Similar on paper is not the same as similar in politics.'),
]:
    S[sid] = f'''<section id="{sid}">
<p class="eyebrow">Interactive views</p>
<h2>{e(h2)}</h2>
<div class="live" data-artifact="{URL}#{part}" data-live style="position:absolute;left:128px;top:250px;width:1664px;height:704px">
<p class="lnk"><a href="{URL}">Open the interactive version</a></p>
<img src="{BLOB[part]}" alt="{e(alt)}">
</div>
{foot(src)}
<aside>{e(note)}</aside>
</section>
'''
for k, v in S.items():
    open(f'{OUT}/{k}.html', 'w', encoding='utf-8').write(v)
print({k: len(v.encode()) for k, v in S.items()}, len(emb.encode()))
