import numpy as np, json, sys, time
from layer2b import run, measure
from fit3 import bis
w = sys.argv[1]; N = 4000; t0 = time.time()
p = dict(b_med_wk=1.0, b_sg=1.0, e_in=0.03, x_f=0.09, x_s=0.018)
M = lambda **kw: measure(run(N, 1, w, **{**p, **kw}))
for rd in range(3):
    p['e_in'] = bis(lambda x: M(e_in=x)['revolving'], 0.47, 0.001, 0.2, it=9, geo=True)
    p['x_f'] = bis(lambda x: -M(x_f=x)['age12'], -0.61, 0.02, 0.9, it=8, geo=True)
    p['x_s'] = bis(lambda x: -M(x_s=x)['age60'], -0.21, 0.001, 0.2, it=8, geo=True)
    p['b_med_wk'] = bis(lambda x: -M(b_med_wk=x)['lack_dip'], -0.48, 0.02, 40.0, it=9, geo=True)
    d = 1 if M(b_sg=2.5)['lack_both'] > M(b_sg=0.3)['lack_both'] else -1
    p['b_sg'] = bis(lambda x: d * M(b_sg=x)['lack_both'], d * 0.65, 0.1, 3.0, it=8)
    m = M()
    print(rd, {k: round(v, 4) for k, v in p.items()}, '|', {k: round(float(m[k]), 3) for k in ('revolving', 'age12', 'age60', 'lack_dip', 'lack_both')},
          round(time.time() - t0), 's', flush=True)
json.dump(p, open(f'fit_l2b_{w}.json', 'w'))
