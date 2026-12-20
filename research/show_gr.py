import json,sys,re,os
slug=sys.argv[1]; lim=int(sys.argv[2]) if len(sys.argv)>2 else 650
MAIN='/tmp/main/reports'
p=f'coding/{slug}.json'
items=json.load(open(p)) if os.path.exists(p) else json.load(open(f'{MAIN}/{slug}.json'))['recs']
gr=json.load(open(f'coding/gr_{slug}.json'))
KW=re.compile(r"\b(accepts?|accepted|agrees?|agreed|welcomes?|do(es)? not (accept|agree|believe|consider|intend|plan)|not (appropriate|necessary|feasible)|no plans|reject\w*|disagree\w*|already|continues? to|will consider|keep (this |it )?under review|in principle|partially|in part|note[sd]?)\b",re.I)
for r in items:
    if r['kind']!='rec': continue
    g=gr[str(r['n'])]
    rep=g['reply']
    if g.get('shared_with'): rep='[SHARED with %s] '%g['shared_with']+gr[str(g['shared_with'][0])]['reply']
    rep=re.sub(r'\s+',' ',rep)
    kws=sorted(set(m.group(0).lower() for m in KW.finditer(rep)))
    print(f"## {r['n']} REC: {re.sub(r'\s+',' ',r['text'])[:230]}")
    print(f"   GR({len(rep.split())}w): {rep[:lim]}")
    print(f"   KW: {kws}")
