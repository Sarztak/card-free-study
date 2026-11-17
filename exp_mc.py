import numpy as np, itertools, statistics as st
from mc import *
rng=np.random.default_rng(3)
H=480; P=800
def rand_cards(n):
    cs=[]
    for k in range(n):
        b=rng.choice([800,2000,4000,7000])*rng.uniform(.7,1.3); a=rng.uniform(.18,.29)
        cs.append(dict(bal=b,apr=a,min=max(25,b*a/12+.01*b)))
    return cs
def det(cards,B,order,**kw):
    Bt=np.full((1,H),B); ch=np.zeros((1,H)); return simulate(cards,B,order,Bt,ch,**kw)
print('=== 1. How far the real date lands from the single-number forecast (static order, no re-planning) ===')
rows={s:[] for s in SCEN}
for t in range(80):
    n=int(rng.integers(2,5)); cards=rand_cards(n); B=sum(c['min'] for c in cards)*rng.uniform(1.3,2.5)
    orders=list(itertools.permutations(range(n)))
    best=min(orders,key=lambda o:det(cards,B,o)['cost'][0]); D=det(cards,B,best)['months'][0]
    for s in SCEN:
        Bt,ch=draw_budgets(B,s,P,H,rng); r=simulate(cards,B,best,Bt,ch)
        mo=r['months']; never=np.isnan(mo).mean(); mo=np.where(np.isnan(mo),H,mo)
        rows[s].append((D, np.percentile(mo,10)/D-1, np.percentile(mo,50)/D-1, np.percentile(mo,80)/D-1, np.percentile(mo,90)/D-1, never))
for s in SCEN:
    R=np.array(rows[s]); print(f"{s:9s} forecast {np.median(R[:,0]):.0f} mo (median) | real date vs forecast: P10 {100*np.median(R[:,1]):+.0f}%  P50 {100*np.median(R[:,2]):+.0f}%  P80 {100*np.median(R[:,3]):+.0f}%  P90 {100*np.median(R[:,4]):+.0f}% | never finishes {100*np.mean(R[:,5]):.1f}%")
print()
print('=== 2. Promo balance: rule vs chance of missing the deadline (re-computed every month) ===')
RULES=[('jit',0),('jit',1),('jit',2),('jit',3),('even',0),('even',1),('first',0)]
agg={s:{r:dict(miss=[],extra=[]) for r in RULES} for s in SCEN}
cnt=0
for t in range(60):
    n=int(rng.integers(2,4)); cards=rand_cards(n)
    P0=rng.choice([600,1200,2500])*rng.uniform(.8,1.2); total=int(rng.choice([12,18])); el=int(rng.integers(0,total-6))
    pbal=P0*rng.uniform(.6,1); promo=dict(bal=pbal,apr=.2699,min=max(25,.03*pbal),left=total-el,shadow=P0*.2699/12*el)
    smin=sum(c['min'] for c in cards)+promo['min']; B=smin*rng.uniform(1.4,2.4); cap=B-smin
    # keep cases where the deadline is reachable in a steady world with a 1-month margin
    if det(cards,B,['P']+list(range(n)),promo=promo,promo_rule=('none',0),cap_planned=cap)['missed'][0]: continue
    order=list(range(n)); order.sort(key=lambda k:-cards[k]['apr'])
    cnt+=1
    for s in SCEN:
        Bt,ch=draw_budgets(B,s,P,H,rng); res={}
        for r in RULES:
            if r[0]=='first': res[r]=simulate(cards,B,['P']+order,Bt,ch,promo=promo,promo_rule=('none',0),cap_planned=cap)
            else: res[r]=simulate(cards,B,order+['P'],Bt,ch,promo=promo,promo_rule=r,cap_planned=cap)
        bestmean=min(res[r]['cost'].mean() for r in RULES)
        for r in RULES:
            agg[s][r]['miss'].append(res[r]['missed'].mean()); agg[s][r]['extra'].append(res[r]['cost'].mean()-bestmean)
print('cases',cnt)
for s in SCEN:
    print(s)
    for r in RULES:
        name={'jit':f'As late as possible, finish {r[1]} mo early','even':f'Equal share, finish {r[1]} mo early','first':'Promo first'}[r[0]]
        print(f"   {name:40s} chance of missing deadline {100*np.mean(agg[s][r]['miss']):5.1f}% (worst case {100*np.max(agg[s][r]['miss']):4.0f}%) | extra expected cost vs best rule ${np.mean(agg[s][r]['extra']):5.0f}")
print()
print('=== 3. Does the best order from the single-number forecast stay best when months vary? ===')
for s in SCEN:
    regret=[];same=0;tot=0
    for t in range(40):
        n=int(rng.integers(2,5)); cards=rand_cards(n); B=sum(c['min'] for c in cards)*rng.uniform(1.3,2.5)
        orders=list(itertools.permutations(range(n)))
        dbest=min(orders,key=lambda o:det(cards,B,o)['cost'][0])
        Bt,ch=draw_budgets(B,s,400,H,rng)
        exp={o:simulate(cards,B,o,Bt,ch)['cost'].mean() for o in orders}
        mbest=min(exp,key=exp.get); regret.append(exp[dbest]-exp[mbest]); same+=dbest==mbest; tot+=1
    print(f"{s:9s} same order {100*same/tot:.0f}% | extra expected cost of using the forecast's order: mean ${np.mean(regret):.0f}, worst ${np.max(regret):.0f}")
