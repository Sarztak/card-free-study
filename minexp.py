import random, itertools, statistics as st
random.seed(7)
FORMS=[lambda b,i:max(25,i+0.01*b), lambda b,i:max(25,0.02*b), lambda b,i:max(35,0.03*b)]
def sim(cards, B, order, minrule, cap=600):
    # cards: list of dict bal, apr, form(index), min0
    bal=[c['bal'] for c in cards]; n=len(cards); tot=0; done=[None]*n
    for m in range(1,cap+1):
        ints=[bal[k]*cards[k]['apr']/12 for k in range(n)]
        mins=[0]*n
        for k in range(n):
            if bal[k]<=0: continue
            if minrule=='true': mn=FORMS[cards[k]['form']](bal[k],ints[k])
            elif minrule=='const': mn=cards[k]['min0']
            else: mn=max(25, cards[k]['min0']/cards[k]['bal']*bal[k])
            mins[k]=min(mn, bal[k]+ints[k])
        left=B; pay=[0]*n
        for k in range(n):
            p=min(mins[k],left); pay[k]=p; left-=p
        for k in order:
            if bal[k]>0 and left>0:
                p=min(left, bal[k]+ints[k]-pay[k]); pay[k]+=p; left-=p
        for k in range(n):
            if bal[k]>0:
                bal[k]=bal[k]+ints[k]-pay[k]; tot+=ints[k]
                if bal[k]<=0.005: bal[k]=0; done[k]=m
        if all(b<=0 for b in bal): return m,tot,done
    return None,tot,done
def best(cards,B,rule):
    res=[]
    for o in itertools.permutations(range(len(cards))):
        m,t,_=sim(cards,B,o,rule)
        if m: res.append((t,m,o))
    return min(res) if res else None
rows=[]
for trial in range(400):
    n=random.randint(2,5); cards=[]
    for k in range(n):
        b=random.choice([500,1200,2500,4000,7000,12000])*random.uniform(.7,1.3)
        apr=random.uniform(.15,.30); f=random.randrange(3)
        i=b*apr/12; cards.append(dict(bal=b,apr=apr,form=f,min0=FORMS[f](b,i)))
    smin=sum(c['min0'] for c in cards); B=smin*random.uniform(1.1,2.5)
    tb=best(cards,B,'true')
    if not tb: continue
    row={}
    for rule in ['const','prop']:
        fb=best(cards,B,rule)
        if not fb: row[rule]=None; continue
        # forecast error: forecast months vs true months under same chosen order
        mt,tt,_=sim(cards,B,fb[2],'true')
        row[rule]=dict(month_err=fb[1]-tb[1], int_err=fb[0]-tb[0], same_order=fb[2]==tb[2], first_card_same=fb[2][0]==tb[2][0], regret=tt-tb[0], months=tb[1])
    rows.append(row)
for rule in ['const','prop']:
    R=[r[rule] for r in rows if r.get(rule)]
    print(rule, 'n',len(R),
      'date err (mo) median',st.median([r['month_err'] for r in R]),'p90',sorted(r['month_err'] for r in R)[int(.9*len(R))],'min',min(r['month_err'] for r in R),'max',max(r['month_err'] for r in R),
      '| interest err median $',round(st.median([r['int_err'] for r in R])),
      '| same first card',round(100*sum(r['first_card_same'] for r in R)/len(R)),'%',
      '| regret $ max',round(max(r['regret'] for r in R)),'mean',round(st.mean([r['regret'] for r in R]),1))
print('true payoff months median',st.median([r['const']['months'] for r in rows if r.get('const')]))
