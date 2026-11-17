# Experiment C: where a deferred-interest promo balance goes in the payment order.
import random, itertools, statistics as st
random.seed(5)
def run(cards, promo, budgets, policy, horizon=600):
    # cards: regular cards (bal, apr, min). promo: dict(bal, apr, min, left=months to deadline, shadow=interest accrued so far)
    n=len(cards); bal=[c['bal'] for c in cards]; pb=promo['bal']; shadow=promo['shadow']; left=promo['left']; papr=promo['apr']
    interest=0; lump=0; missed=False
    for m in range(horizon):
        B=budgets(m); mins=[min(c['min'],bal[k]) if bal[k]>0 else 0 for k,c in enumerate(cards)]
        pmin=min(promo['min'], pb) if pb>0 else 0
        avail=B-sum(mins)-pmin
        if avail < -0.01: avail=0  # shortfalls not studied here
        months_left = left-m
        extra_promo = policy['promo_extra'](pb-pmin, months_left, avail, m) if pb>0 else 0
        extra_promo=max(0,min(extra_promo, avail, pb-pmin)); avail-=extra_promo
        pay=list(mins)
        order=policy['order']
        for k in order:
            if k=='P':
                if pb>0 and avail>0:
                    p=min(avail, pb-pmin-extra_promo); extra_promo+=p; avail-=p
            elif bal[k]>0 and avail>0:
                p=min(avail, bal[k]-pay[k]); pay[k]+=p; avail-=p
        for k in range(n):
            if bal[k]>0:
                bal[k]-=pay[k]; i=bal[k]*cards[k]['apr']/12; bal[k]+=i; interest+=i
                if bal[k]<0.01: bal[k]=0
        if pb>0:
            pb-=pmin+extra_promo
            if pb<0.01: pb=0
            if months_left>0: shadow+=pb*papr/12
            if months_left==1 and pb>0:   # deadline passes with money still owed
                lump=shadow; pb+=shadow; missed=True
            if months_left<=0 and pb>0:
                i=pb*papr/12; pb+=i; interest+=i
        if all(b<=0 for b in bal) and pb<=0: return interest+lump, missed, m+1
    return float('inf'), missed, horizon
even  = lambda rest, ml, avail, m: rest/ml if ml>0 else rest
none  = lambda rest, ml, avail, m: 0
def jit_factory(cap_guess):
    # pay as late as possible: only what can't fit in the remaining months
    return lambda rest, ml, avail, m: max(0, rest-(ml-1)*cap_guess) if ml>0 else rest
stats={}
def add(name, c, miss):
    s=stats.setdefault(name, dict(c=[], miss=0, m=[])); s['c'].append(c); s['miss']+=miss; s['m'].append(miss)
N=0
for t in range(400):
    n=random.randint(2,4); cards=[]
    for k in range(n):
        b=random.choice([800,2000,4000,7000])*random.uniform(.7,1.3); a=random.uniform(.18,.29)
        cards.append(dict(bal=b, apr=a, min=max(25, b*a/12+0.01*b)))
    P0=random.choice([600,1200,2500])*random.uniform(.8,1.2); total=random.choice([6,12,18]); elapsed=random.randint(0,total-3)
    pbal=P0*random.uniform(.6,1.0); papr=.2699
    promo=dict(bal=pbal, apr=papr, min=max(25,.03*pbal), left=total-elapsed, shadow=P0*papr/12*elapsed)
    smin=sum(c['min'] for c in cards)+promo['min']; base=smin*random.uniform(1.3,2.2)
    shock=random.randint(0, max(0,promo['left']-1))
    for scen, budgets in [('steady', lambda m, base=base: base), ('one bad month', lambda m, base=base, smin=smin, s=shock: smin if m==s else base)]:
        cap=base-smin
        orders=[list(o) for o in itertools.permutations(list(range(n))+['P'])]
        def best_over_orders(promo_extra):
            return min(run(cards, promo, budgets, dict(order=o, promo_extra=promo_extra)) for o in orders)
        r=best_over_orders(none); add(scen+' | Promo as a 0% card in the order', r[0], r[1])
        r=best_over_orders(even); add(scen+' | Even share each month to deadline', r[0], r[1])
        r=best_over_orders(jit_factory(cap)); add(scen+' | As late as possible', r[0], r[1])
        r=best_over_orders(jit_factory(cap*0.7)); add(scen+' | As late as possible, 30% margin', r[0], r[1])
        r=min(run(cards, promo, budgets, dict(order=['P']+[o for o in oo if o!='P'], promo_extra=none)) for oo in orders); add(scen+' | Promo first', r[0], r[1])
    N+=1
feas=[not stats['steady | Promo first']['m'][i] for i in range(N)]
print('cases', N, 'deadline reachable at all', sum(feas))
for scen in ['steady','one bad month']:
    names=[k for k in stats if k.startswith(scen)]
    bestc=[min(stats[k]['c'][i] for k in names) for i in range(N)]
    for k in names:
        idx=[i for i in range(N) if feas[i]]
        ex=[stats[k]['c'][i]-bestc[i] for i in idx]; ms=sum(stats[k]['m'][i] for i in idx)
        print(f"{k:55s} extra vs best: mean ${st.mean(ex):6.0f} worst ${max(ex):6.0f} | missed a reachable deadline {100*ms/len(idx):4.1f}%")
