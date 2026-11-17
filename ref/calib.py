import numpy as np, sys
from world2 import *
def run(w, N=3000, seed=0):
    rng = np.random.default_rng(seed); res = {True: [], False: []}; all_ = []
    for i in range(N):
        p = draw_person(rng, w); L = draw_life(p, 3, rng, w)
        D = sum(c.balance for c in p.cards)
        interest = sum(c.balance * (0 if c.promo else c.apr) / 12 for c in p.cards) * 3
        reduction = L['pay'].sum() - interest - L['charge'].sum()
        planned = 3 * p.stated
        res[p.naive].append((reduction, planned)); all_.append((reduction, planned))
    f = lambda xs: sum(a for a, b in xs) / sum(b for a, b in xs)
    return f(all_), f(res[True]), f(res[False])
w = dict(W)
for on, osd in [(3.0, .4), (2.5, .4), (3.5, .4)]:
    for so in [1.3, 1.1]:
        w['o_naive'] = (on, osd); w['o_soph'] = (so, .3)
        a, n, s = run(w)
        print(f"naive optimism {on}, sophisticated {so}: cents of debt reduction per planned dollar over 90 days: all {100*a:.0f}c, naive {100*n:.0f}c, sophisticated {100*s:.0f}c")
print("Kuchler & Pagel target: all 25–30c, naive 13–18c, sophisticated 52–55c")
