"""Refit layer 2 behaviour per world after the layer 1 fix (same targets as 9.5 + 9.6). Fitting seed 1; evaluations use other seeds."""
import json, sys, time
from layer2b import run, measure
from fit3 import bis
w = sys.argv[1]; N = 4000; t0 = time.time()
p = json.load(open(f'fit_l2d_{w}.json'))
M = lambda **kw: measure(run(N, 1, w, **{**p, **kw}))
for rd in range(4):
    p['fr_mu'] = bis(lambda x: -M(fr_mu=x)['minonly'], -0.1015, 0.02, 0.8, it=8, geo=True)
    p['e_in'] = bis(lambda x: M(e_in=x)['revolving'], 0.47, 0.001, 0.2, it=9, geo=True)
    p['x_f'] = bis(lambda x: -M(x_f=x)['age12'], -0.61, 0.005, 0.9, it=8, geo=True)
    p['x_s'] = bis(lambda x: -M(x_s=x)['age60'], -0.21, 0.0005, 0.2, it=8, geo=True)
    p['b_med_wk'] = bis(lambda x: -M(b_med_wk=x)['lack_both'], -0.65, 0.02, 40.0, it=9, geo=True)
    p['min_priority'] = bis(lambda x: -M(min_priority=x)['dpd_acct'], -0.0166, 0.0, 0.999, it=8)
    m = M(); print(w, rd, {k: round(v, 4) for k, v in p.items()}, '|', {k: round(float(m[k]), 4) for k in
          ('minonly', 'revolving', 'age12', 'age60', 'lack_both', 'dpd_acct', 'dpd_bal')}, round(time.time() - t0), 's', flush=True)
json.dump(p, open(f'fit_l2d_{w}.json', 'w'))
