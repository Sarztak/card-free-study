# Monte Carlo of card payoff under realistic month-to-month volatility.
# Shock model (per month, relative to the planned monthly amount B), calibrated loosely to JPMorgan Chase Institute:
#   income dip about once every 9 months; spending spike about once every 4 months; small month-to-month noise.
import numpy as np, itertools
SCEN = {
 'steady':   dict(noise=.05, p_dip=0.0,   dip=(0.0,0.0), p_spike=1/12, spike_med=.3, spike_sig=.6, to_card=.5),
 'typical':  dict(noise=.10, p_dip=1/9,   dip=(.3,1.0),  p_spike=1/4,  spike_med=.5, spike_sig=.8, to_card=.5),
 'volatile': dict(noise=.20, p_dip=1/5,   dip=(.5,1.0),  p_spike=1/3,  spike_med=.8, spike_sig=.9, to_card=.6),
}
def draw_budgets(B, scen, paths, months, rng):
    s=SCEN[scen]
    Bt = B*(1+s['noise']*rng.standard_normal((paths,months)))
    dip = rng.random((paths,months))<s['p_dip']
    Bt = np.where(dip, Bt*(1-rng.uniform(*s['dip'],(paths,months))) if s['p_dip']>0 else Bt, Bt)
    spike = rng.random((paths,months))<s['p_spike']
    size = B*s['spike_med']*np.exp(s['spike_sig']*rng.standard_normal((paths,months)))*spike
    from_budget = np.minimum(size, np.maximum(Bt,0))
    Bt = np.maximum(Bt - from_budget, 0)
    rest = size - from_budget
    charged = rest*(rng.random((paths,months))<s['to_card'])   # part of an emergency that goes on a card
    return Bt, charged
def simulate(cards, B, order, Bt, charged, promo=None, promo_rule=None, cap_planned=None, horizon=None):
    paths, months = Bt.shape; n=len(cards)
    bal=np.tile(np.array([c['bal'] for c in cards],float),(paths,1)); apr=np.array([c['apr'] for c in cards])/12
    mins=np.array([c['min'] for c in cards],float)
    cost=np.zeros(paths); done=np.full(paths,np.nan)
    if promo: pb=np.full(paths,promo['bal']); shadow=np.full(paths,promo['shadow']); missed=np.zeros(paths,bool)
    for m in range(months):
        left=Bt[:,m].copy()
        pay=np.minimum(np.minimum(mins,bal), left[:,None]*0+np.inf)
        # minimums (largest first if short)
        pay=np.zeros_like(bal)
        for k in np.argsort(-mins):
            p=np.minimum(np.minimum(mins[k],bal[:,k]), left); pay[:,k]=p; left-=p
        if promo:
            pmin=np.minimum(np.minimum(promo['min'],pb),left); left-=pmin; pb-=pmin
            ml=promo['left']-m
            if promo_rule[0]=='jit':
                tgt=ml-promo_rule[1]
                need=np.where(tgt>=1, np.maximum(0,pb-(tgt-1)*cap_planned), pb) if ml>0 else pb*0
            elif promo_rule[0]=='even':
                tgt=max(ml-promo_rule[1],1); need=pb/tgt if ml>0 else pb*0
            else: need=pb*0
            x=np.minimum(np.minimum(need,pb),left); pb-=x; left-=x
        for k in order:
            if k=='P':
                if promo: x=np.minimum(pb,left); pb-=x; left-=x
                continue
            x=np.minimum(left, bal[:,k]-pay[:,k]); pay[:,k]+=x; left-=x
        if promo and order[-1]!='P':
            x=np.minimum(pb,left); pb-=x; left-=x       # leftover after all regular cards
        bal-=pay
        # emergency charges land on the first card still carrying a balance (or the first card)
        tgt_card=np.argmax(bal>0.01,axis=1); bal[np.arange(paths),tgt_card]+=charged[:,m]
        i=bal*apr; bal+=i; cost+=i.sum(1)
        bal[bal<0.01]=0
        if promo:
            ml=promo['left']-m
            if ml>0: shadow+=pb*promo['apr']/12
            if ml==1:
                hit=pb>0.01; cost+=np.where(hit,shadow,0); pb=np.where(hit,pb+shadow,pb); missed|=hit
            if ml<=0: ip=pb*promo['apr']/12; pb+=ip; cost+=ip
            pb[pb<0.01]=0
            alldone=(bal.sum(1)<=0)&(pb<=0)
        else: alldone=bal.sum(1)<=0
        newly=alldone&np.isnan(done); done[newly]=m+1
        if alldone.all(): break
    out=dict(cost=cost, months=done)
    if promo: out['missed']=missed
    return out
