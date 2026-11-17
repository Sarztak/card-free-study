import numpy as np, json, sys, time
from layer2 import run, measure
from fit3 import bis
w = sys.argv[1]; N = 4000; t0 = time.time()
p = dict(p_l=0.2, b_med_wk=3.0, b_sg=1.0, q_mu=0.4, q_k=2.0)
M = lambda **kw: measure(run(N, 1, w, **{**p, **kw}))
def sgn(name, lo, hi, tgt):
    return 1 if M(**{name: hi})[tgt] > M(**{name: lo})[tgt] else -1
for rd in range(3):
    d = sgn('q_mu', 0.1, 0.9, 'rev_late'); p['q_mu'] = bis(lambda x: d * M(q_mu=x)['rev_late'], d * 0.45, 0.02, 0.98, it=9)
    d = sgn('q_k', 0.3, 20, 'age60');      p['q_k'] = bis(lambda x: d * M(q_k=x)['age60'], d * 0.21, 0.2, 30.0, it=9, geo=True)
    tgt, key = (0.25, 'sspike') if w == 'middle' else (2.0, 'd_sspk')
    p['p_l'] = bis(lambda x: M(p_l=x)[key], tgt, 0.0, 0.9, it=8)
    p['b_med_wk'] = bis(lambda x: M(b_med_wk=x)['cash400'], 0.63, 0.02, 40.0, it=9, geo=True)
    d = sgn('b_sg', 0.3, 2.5, 'lack_both'); p['b_sg'] = bis(lambda x: d * M(b_sg=x)['lack_both'], d * 0.65, 0.1, 3.0, it=8)
    m = M(); print(rd, {k: round(v, 3) for k, v in p.items()}, '| rev', round(m['rev_late'], 3), 'age60', round(m['age60'], 3),
                   'cash400', round(m['cash400'], 3), 'lack_both', round(m['lack_both'], 3), key, round(m[key], 3), round(time.time() - t0), 's', flush=True)
json.dump(p, open(f'fit_l2_{w}.json', 'w'))
