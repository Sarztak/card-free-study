"""Joint fit of layer 2 behaviour to six card-data targets at once (Nelder-Mead on transformed parameters).
Common random numbers (fixed seed 1) make the objective deterministic. Fitting seed 1; evaluations use other seeds."""
import json, sys, time, numpy as np
from scipy.optimize import minimize
from layer2b import run, measure
w = sys.argv[1]; N = 4000; t0 = time.time()
p0 = json.load(open(f'fit_l2d_{w}.json'))
if 'cover_q' not in p0: p0.update(cover_q=0.67, e_in=0.025)   # switch to the chance form (37)
TG = dict(minonly=0.1015, revolving=0.47, age12=0.61, age60=0.21, lack_both=0.65, dpd_acct=0.0166)
def unpack(th):
    sig = lambda x: 1 / (1 + np.exp(-x))
    return dict(p0, fr_mu=float(sig(th[0])), e_in=float(np.exp(th[1])), x_f=float(np.exp(th[2])), x_s=float(np.exp(th[3])),
                b_med_wk=float(np.exp(th[4])), cover_q=float(sig(th[5])))
logit = lambda x: np.log(x / (1 - x))
th0 = [logit(min(max(p0['fr_mu'], .02), .9)), np.log(p0['e_in']), np.log(p0['x_f']), np.log(p0['x_s']), np.log(p0['b_med_wk']),
       logit(min(max(p0['cover_q'], 0.02), 0.98))]
best = [1e9, None, None]; n = [0]
def obj(th):
    p = unpack(th); m = measure(run(N, 1, w, **p)); n[0] += 1
    err = sum(((m[k] - v) / v) ** 2 for k, v in TG.items())
    if err < best[0]: best[:] = [err, p, {k: round(float(m[k]), 4) for k in TG}]
    if n[0] % 20 == 0: print(w, n[0], 'best err %.4f' % best[0], best[2], round(time.time() - t0), 's', flush=True)
    return err
res = minimize(obj, th0, method='Nelder-Mead', options=dict(maxfev=260, xatol=0.02, fatol=1e-4, initial_simplex=None))
print('FINAL', w, 'err %.4f' % best[0], {k: round(v, 4) for k, v in best[1].items() if k in ('fr_mu', 'e_in', 'x_f', 'x_s', 'b_med_wk', 'cover_q')}, best[2], flush=True)
json.dump(best[1], open(f'fit_l2d_{w}.json', 'w'))
