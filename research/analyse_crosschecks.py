"""Figures added to the earlier slides from the closer look since 2022: owner vs vehicle, size and kind of ask, body asks within size, problem judgements, and how much action had come by a given month. Run from research/."""
import csv,json,collections,statistics
from scipy.stats import fisher_exact
r=list(csv.DictReader(open('data/recs.csv')))
P={'ageing':'AGE','catapults':'CAT','battery-strategy':'BAT','nature-based-solutions':'NBS','science-and-technology-superpower':'SUP','neglected-pollutants':'POL','long-duration-energy-storage':'LDES','engineering-biology':'EB','bleeding-to-death':'BLD','rebuilding-forensic-science':'FOR'}
size=json.load(open('coding/size_2022on.json')); veh=json.load(open('coding/vehicle_2022on.json'))
pat=json.load(open('coding/part_patterns.json'))['codes']; tm=json.load(open('coding/timing_2022_2024.json'))['codes']
for x in r: x['k']=P[x['report']]+x['n']
six=[x for x in r if x['k'] in size]
nothing=lambda x: x['later'] in ('none','rejected','back')
def rate(g,f): return f"{sum(f(x) for x in g)}/{len(g)} ({100*sum(f(x) for x in g)/len(g):.0f}%)" if g else '-'
print('SIX',len(six))
# 1 owner vs vehicle
for lab,f in [('owner',lambda x:x['who']=='1'),('vehicle',lambda x:veh[x['k']]==1),('dated',lambda x:x['dated_commitment']=='1')]:
    a=[x for x in six if f(x)]; b=[x for x in six if not f(x)]
    t=[[sum(nothing(x) for x in a),len(a)-sum(nothing(x) for x in a)],[sum(nothing(x) for x in b),len(b)-sum(nothing(x) for x in b)]]
    print(lab,'nothing',rate(a,nothing),'vs',rate(b,nothing),'p=%.3f'%fisher_exact(t)[1],' done',rate(a,lambda x:x['later']=='done'),'vs',rate(b,lambda x:x['later']=='done'))
o=[x for x in six if x['who']=='1']; print('owner & vehicle',sum(veh[x['k']] for x in o),len(o),'| no owner & vehicle',sum(veh[x['k']] for x in six if x['who']!='1'))
for w in ('1','0'):
  g=[x for x in six if x['who']==w]
  print(' owner',w,'veh',rate([x for x in g if veh[x['k']]],nothing),'noveh',rate([x for x in g if not veh[x['k']]],nothing))
# 2 asks by size
print('\nASK x size / money / done / nothing (six)')
for k in ['publish','research','plan','policy','practice','money','body']:
    g=[x for x in six if x['ask']==k]
    c=collections.Counter(size[x['k']]['size'] for x in g)
    print(f"{k:9}", len(g),'L',c['l'],'M',c['m'],'S',c['s'],'£',sum(size[x['k']]['money'] for x in g),'done',rate(g,lambda x:x['later']=='done'),'nothing',rate(g,nothing),'veh',sum(veh[x['k']] for x in g))
for s in 'sml':
    g=[x for x in six if size[x['k']]['size']==s]
    print('size',s,len(g),'done',rate(g,lambda x:x['later']=='done'),'nothing',rate(g,nothing),'accepted whole/part',rate(g,lambda x:x['stance'] in('accept','partial')))
L=[x for x in six if size[x['k']]['size']=='l']
print('large body',rate([x for x in L if x['ask']=='body'],nothing),'large other',rate([x for x in L if x['ask']!='body'],nothing))
nl=[x for x in six if size[x['k']]['size']!='l']
print('not-large body',rate([x for x in nl if x['ask']=='body'],nothing),'not-large other',rate([x for x in nl if x['ask']!='body'],nothing))
print('body refused six',rate([x for x in six if x['ask']=='body'],lambda x:x['stance']=='reject'))
# money asks
for m in (1,0):
    g=[x for x in six if size[x['k']]['money']==m]; print('money',m,len(g),'done',rate(g,lambda x:x['later']=='done'),'nothing',rate(g,nothing),'accepted',rate(g,lambda x:x['stance'] in('accept','partial')))
# 3 in principle -> pattern
print('\nPARTIAL stance in six:',len([x for x in six if x['stance']=='partial']), collections.Counter(x['later'] for x in six if x['stance']=='partial'))
print(' patterns for partial-stance & part:',collections.Counter(pat[x['k']] for x in six if x['stance']=='partial' and x['k'] in pat))
print(' patterns for accept & part:',collections.Counter(pat[x['k']] for x in six if x['stance']=='accept' and x['k'] in pat))
# 4 outcome among part all reports
print('\noutcome among later=part (all):',collections.Counter(x['outcome'] for x in r if x['later']=='part'))
print('outcome among done (all):',collections.Counter(x['outcome'] for x in r if x['later']=='done'))
print('outcome among done/part six:',collections.Counter(x['outcome'] for x in six if x['later'] in('done','part')))
# 5 timing: share visible by month m
T=[x for x in r if x['k'] in tm]
def m(v): return -1 if v=='B' else float(v)
cur=[m(tm[x['k']]['current']) for x in T]; first=[m(tm[x['k']]['first']) for x in T]
for mm in (8,10,12,21,24,36):
    print('by month',mm,'first step',sum(f<=mm for f in first),'current reached',sum(c<=mm for c in cur),'of',len(T))
# 6 timing by stance
print('\ncurrent months by stance (2022-24, done/part)')
for st in ['accept','partial','already','note','reject','alt','none']:
    g=[m(tm[x['k']]['current']) for x in T if x['stance']==st]
    if g: print(st,len(g),'in hand',sum(v<0 for v in g),'<=12',sum(0<=v<=12 for v in g),'13-24',sum(12<v<=24 for v in g),'>24',sum(v>24 for v in g))
print('timing done vs part')
for l in ('done','part'):
    g=[m(tm[x['k']]['current']) for x in T if x['later']==l]; print(l,len(g),'>12',sum(v>12 for v in g))
# months since response for recent reports
import datetime
for rep in ['engineering-biology','bleeding-to-death','rebuilding-forensic-science','long-duration-energy-storage']:
    g=next(x['gr_date'] for x in r if x['report']==rep); d=datetime.date.fromisoformat(g)
    print(rep,'months since response',round((datetime.date(2026,12,15)-d).days/30.4,1))
# vehicle by stance
print('\nvehicle by stance six')
for st in ['accept','partial','already','note']:
    g=[x for x in six if x['stance']==st]
    print(st,len(g),'veh',sum(veh[x['k']] for x in g),'nothing w veh',rate([x for x in g if veh[x['k']]],nothing),'w/o',rate([x for x in g if not veh[x['k']]],nothing))
# dated & vehicle
print('dated in six',sum(x['dated_commitment']=='1' for x in six),'of which vehicle',sum(x['dated_commitment']=='1' and veh[x['k']]==1 for x in six))
print('\n--- body vs other, nothing, stratified by size')
from statsmodels.stats.contingency_tables import StratifiedTable
import numpy as np
tabs=[]
for s in 'sml':
    g=[x for x in six if size[x['k']]['size']==s]
    b=[x for x in g if x['ask']=='body']; o=[x for x in g if x['ask']!='body']
    t=np.array([[sum(nothing(x) for x in b),len(b)-sum(nothing(x) for x in b)],[sum(nothing(x) for x in o),len(o)-sum(nothing(x) for x in o)]])
    print(s,t.tolist()); tabs.append(t)
st=StratifiedTable([t+0.5 if (t==0).any() else t for t in tabs]); print('CMH p=%.3f OR=%.2f'%(st.test_null_odds().pvalue, st.oddsratio_pooled))
st2=StratifiedTable(tabs); print('CMH raw p=%.3f'%st2.test_null_odds().pvalue)
# done in full: large vs not, money vs not p values
for lab,f in [('large',lambda x:size[x['k']]['size']=='l'),('money',lambda x:size[x['k']]['money']==1)]:
    a=[x for x in six if f(x)]; b=[x for x in six if not f(x)]
    t=[[sum(x['later']=='done' for x in a),len(a)-sum(x['later']=='done' for x in a)],[sum(x['later']=='done' for x in b),len(b)-sum(x['later']=='done' for x in b)]]
    print(lab,t,'p=%.3f'%fisher_exact(t)[1])
# noted vs accepted timing >24 among movers
a=[m(tm[x['k']]['current']) for x in T if x['stance']=='note']; b=[m(tm[x['k']]['current']) for x in T if x['stance'] in ('accept',)]
t=[[sum(v>24 for v in a),len(a)-sum(v>24 for v in a)],[sum(v>24 for v in b),len(b)-sum(v>24 for v in b)]]; print('noted vs accepted >24',t,'p=%.3f'%fisher_exact(t)[1])
c=[m(tm[x['k']]['current']) for x in T if x['stance'] in ('accept','partial')]; print('accept+partial >24',sum(v>24 for v in c),len(c))
# judged outcome all done/part
g=[x for x in r if x['later'] in ('done','part') and x['outcome']]; print('judged',len(g),collections.Counter(x['outcome'] for x in g))
