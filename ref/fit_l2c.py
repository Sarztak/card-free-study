import numpy as np, json, sys, time
from layer2b import run, measure
from fit3 import bis
w = sys.argv[1]; N = 4000; t0 = time.time()
p = dict(b_med_wk=1.9, b_sg=1.0, e_in=0.032, x_f=0.083, x_s=0.019, fr_mu=0.09)
M = lambda **kw: measure(run(N, 1, w, **{**p, **kw}))
for rd in range(4):
    p['fr_mu'] = bis(lambda x: -M(fr_mu=x)['minonly'], -0.1015, 0.02, 0.8, it=8, geo=True)
    p['e_in'] = bis(lambda x: M(e_in=x)['revolving'], 0.47, 0.001, 0.2, it=9, geo=True)
    p['x_f'] = bis(lambda x: -M(x_f=x)['age12'], -0.61, 0.005, 0.9, it=8, geo=True)
    p['x_s'] = bis(lambda x: -M(x_s=x)['age60'], -0.21, 0.0005, 0.2, it=8, geo=True)
    p['b_med_wk'] = bis(lambda x: -M(b_med_wk=x)['lack_both'], -0.65, 0.02, 40.0, it=9, geo=True)
    m = M()
    print(rd, {k: round(v, 4) for k, v in p.items()}, '|', {k: round(float(m[k]), 3) for k in ('minonly', 'revolving', 'age12', 'age60', 'lack_both', 'dpd_acct', 'dpd_bal')},
          round(time.time() - t0), 's', flush=True)
json.dump(p, open(f'fit_l2c_{w}.json', 'w'))
out = {}
for s in (0.05, 0.10, 0.15, 0.25):
    m = measure(run(20000, 7, w, **{**p, 's': s}))
    out[s] = {k: (float(v) if not isinstance(v, list) else v) for k, v in m.items()}
json.dump(dict(p=p, res=out), open(f'final_l2c_{w}_res.json', 'w'))
print('done', flush=True)
