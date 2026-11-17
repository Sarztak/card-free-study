import numpy as np
from world2 import *
def run(w, N=3000, seed=0):
    rng = np.random.default_rng(seed); rows = []
    for i in range(N):
        p = draw_person(rng, w); L = draw_life(p, 3, rng, w)
        interest = sum(c.balance * (0 if c.promo else c.apr) / 12 for c in p.cards) * 3
        rows.append((L['pay'].sum() - interest - L['charge'].sum(), 3 * p.stated, p.stated, p.naive))
    R = np.array(rows)
    f = lambda m: R[m, 0].sum() / R[m, 1].sum()
    nv = R[:, 3] == 1
    return f(np.ones(len(R), bool)), f(nv), f(~nv), np.median(R[:, 2]), R[:, 2].mean()
best = []
for sm in [0.10, 0.12, 0.15, 0.18]:
    for on in [1.6, 2.0, 2.5]:
        for so in [1.0, 1.15]:
            w = dict(W); w['s_median'] = sm; w['o_naive'] = (on, .4); w['o_soph'] = (so, .2)
            a, n, s, med, mean = run(w)
            print(f"s {sm:.2f} naive o {on} soph o {so}: per planned $ all {100*a:3.0f}c naive {100*n:3.0f}c soph {100*s:3.0f}c | stated/income median {med:.2f} mean {mean:.2f}")
print("targets: all 25–30c, naive 13–18c, soph 52–55c; stated/income median 0.16, mean 0.23 (K&P)")
