# Experiment B: what to pay when the monthly amount can't cover every minimum.
# Assumed for research only (not shown in app): late fee $30 first, $41 if another late on that card within 6 months;
# penalty APR 29.99% once a card is 60+ days late (2 missed minimums in a row), back to normal after 6 on-time months.
import random, itertools, statistics as st
random.seed(11)
LF1, LF2, PEN = 30, 41, .2999
def run(cards, budgets, short_policy, horizon=600):
    n=len(cards); bal=[c['bal'] for c in cards]; apr=[c['apr'] for c in cards]
    late=[0]*n; lastlate=[-99]*n; ontime=[0]*n; pen=[False]*n; past=[0]*n
    interest=fees=0; reports=0
    for m in range(horizon):
        B=budgets(m); mins=[min(cards[k]['min']+past[k], bal[k]) if bal[k]>0 else 0 for k in range(n)]
        pay=[0]*n
        if B >= sum(mins):
            left=B
            for k in range(n): pay[k]=mins[k]; left-=mins[k]
            for k in sorted(range(n), key=lambda k:-(PEN if pen[k] else apr[k])):
                if bal[k]>0 and left>0: p=min(left, bal[k]-pay[k]); pay[k]+=p; left-=p
        else:
            pay=short_policy(bal, mins, apr, pen, B)
        for k in range(n):
            if bal[k]<=0: continue
            met = pay[k] >= mins[k]-0.005
            if not met:
                fees += LF2 if m-lastlate[k] <= 6 else LF1
                lastlate[k]=m; late[k]+=1; ontime[k]=0; reports+=1; past[k]=mins[k]-pay[k]
                if late[k]>=2: pen[k]=True
            else:
                late[k]=0; ontime[k]+=1; past[k]=0
                if pen[k] and ontime[k]>=6: pen[k]=False
            bal[k]-=pay[k]
            r=(PEN if pen[k] else apr[k])/12; i=bal[k]*r; bal[k]+=i; interest+=i
            if bal[k] < 0.01: bal[k]=0
        if all(b<=0 for b in bal): return interest+fees, reports, m+1
    return float('inf'), reports, horizon
def leftover_to_rate(pay, bal, apr, pen, left, order):
    for k in order:
        if left<=0: break
        p=min(left, bal[k]-pay[k]); pay[k]+=p; left-=p
    return pay
def cover(order_fn):
    def pol(bal, mins, apr, pen, B):
        n=len(bal); pay=[0]*n; left=B
        for k in order_fn(bal, mins, apr, pen):
            if mins[k]>0 and mins[k]<=left: pay[k]=mins[k]; left-=mins[k]
        hi=sorted(range(n), key=lambda k:-(PEN if pen[k] else apr[k]))
        return leftover_to_rate(pay, bal, apr, pen, left, [k for k in hi if pay[k]>0]+[k for k in hi if pay[k]==0])
    return pol
smallest = cover(lambda b,m,a,p: sorted(range(len(b)), key=lambda k:m[k]))
highest_rate = cover(lambda b,m,a,p: sorted(range(len(b)), key=lambda k:-a[k]))
largest = cover(lambda b,m,a,p: sorted(range(len(b)), key=lambda k:-m[k]))
biggest_bal = cover(lambda b,m,a,p: sorted(range(len(b)), key=lambda k:-b[k]*(PEN-a[k])))
def prorata(bal, mins, apr, pen, B):
    s=sum(mins); return [B*mins[k]/s for k in range(len(bal))]
def all_to_rate(bal, mins, apr, pen, B):
    pay=[0]*len(bal); return leftover_to_rate(pay, bal, apr, pen, B, sorted(range(len(bal)), key=lambda k:-apr[k]))
def subset_policy(S):
    def pol(bal, mins, apr, pen, B):
        n=len(bal); pay=[0]*n; left=B
        for k in S:
            if mins[k]<=left: pay[k]=mins[k]; left-=mins[k]
        hi=sorted(range(n), key=lambda k:-(PEN if pen[k] else apr[k]))
        return leftover_to_rate(pay, bal, apr, pen, left, hi)
    return pol
POL={'Smallest minimums first':smallest,'Highest rate minimums first':highest_rate,'Largest minimums first':largest,'Protect biggest balances (penalty-rate risk)':biggest_bal,'Split pro-rata (all partial)':prorata,'All to highest rate, ignore minimums':all_to_rate}
res={k:[] for k in POL}; rep={k:[] for k in POL}; best_hits={k:0 for k in POL}; N=0
for t in range(500):
    n=random.randint(3,5); cards=[]
    for k in range(n):
        b=random.choice([600,1500,3000,5000,9000])*random.uniform(.7,1.3); apr=random.uniform(.15,.30)
        cards.append(dict(bal=b, apr=apr, min=max(25, b*apr/12+0.01*b)))
    smin=sum(c['min'] for c in cards); f=random.choice([.5,.7,.9]); k_short=random.choice([1,2,3,6])
    budgets=lambda m, smin=smin, f=f, k=k_short: smin*f if m<k else smin*1.4
    # oracle: best fixed subset of minimums to cover during shortfall (knows fees)
    best=float('inf')
    for r in range(n+1):
        for S in itertools.combinations(range(n), r):
            c,_,_=run([dict(x) for x in cards], budgets, subset_policy(list(S)))
            best=min(best,c)
    if best==float('inf'): continue
    N+=1
    for name,p in POL.items():
        c,rp,_=run([dict(x) for x in cards], budgets, p)
        res[name].append(c-best); rep[name].append(rp)
        if c-best < 1: best_hits[name]+=1
print('cases',N)
for name in POL:
    R=res[name]
    print(f"{name:45s} matches best {100*best_hits[name]/N:5.1f}% | extra cost vs best: mean ${st.mean(R):7.0f}, worst ${max(R):8.0f} | late reports per case {st.mean(rep[name]):.1f}")
