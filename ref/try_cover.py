import json, sys, numpy as np
from concurrent.futures import ProcessPoolExecutor
import layer2b
P = json.load(open('fit_l2d_middle.json'))
def one(kw):
    r = layer2b.run(4000, 1, 'middle', **{**P, **kw}); m = layer2b.measure(r); W = layer2b.WARM
    roll = r['n_l2'][:, W+1:].sum() / max(r['n_l1'][:, W:-1].sum(), 1)
    return kw, {k: round(float(m[k]), 4) for k in ('revolving', 'minonly', 'dpd_acct', 'age12', 'age60', 'lack_both')}, round(float(roll), 3)
cases = [dict(cover_q=q, fr_km=20.0, e_in=e) for e in (0.025, 0.03) for q in (0.6, 0.67)]
with ProcessPoolExecutor(2) as ex:
    for kw, m, roll in ex.map(one, cases): print(kw, m, 'roll 1->2 late:', roll, flush=True)
