import json,sys,re,os
slug=sys.argv[1]; only=set(sys.argv[2].split(',')) if len(sys.argv)>2 and sys.argv[2] else None
MAIN='/tmp/main/reports'
p=f'coding/{slug}.json'
items=json.load(open(p)) if os.path.exists(p) else json.load(open(f'{MAIN}/{slug}.json'))['recs']
gr=json.load(open(f'coding/gr_{slug}.json'))
ST=re.compile(r"\b(will|accepts?|accepted|agrees?|agreed|do(es)? not|not (appropriate|necessary|feasible|possible)|no plans|reject\w*|disagree\w*|already|in principle|partially|in part|notes?|consider|review|recommendation)\b",re.I)
seen=set()
for r in items:
    if r['kind']!='rec' or (only and str(r['n']) not in only): continue
    g=gr[str(r['n'])]; key=str(g.get('shared_with',[r['n']])[0])
    rep=re.sub(r'\s+',' ',gr[key]['reply'])
    rep=re.sub(r'^.{0,30}?Government response\s*','',rep)
    sents=re.split(r'(?<=[.!?])\s+(?=[A-Z‘“(])',rep)
    print(f"## {r['n']} REC: {re.sub(r'\s+',' ',r['text'])[:200]}")
    if key in seen and key!=str(r['n']): print(f"   (same reply as {key})"); continue
    seen.add(key)
    keep=[s for i,s in enumerate(sents) if i<2 or ST.search(s)]
    out=' | '.join(s[:260] for s in keep)
    print(f"   GR({len(rep.split())}w,{len(sents)}s): {out[:1500]}")
