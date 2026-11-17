"""Income-only fit per world (layer 1 checks income only). Spending/cash checks moved to layer 2."""
import numpy as np, json, sys, time
from layer1c import simulate, measure, POVERTY
from fit3 import bis
N = 5000; P = dict(p_l=0.0, b_med_wk=4.0, b_sg=0.8, fix_iters=0)
def M(w, sw, mask=None, seed=1):
    r = simulate(N, seed, w, sw, **P)
    if mask == 'poor': return measure(r, mask=r['poor'])
    return measure(r)
w = sys.argv[1]; t0 = time.time()
if w == 'calm':
    sw = json.load(open('fit3_calm.json'))['sw']          # unchanged: SHED types + dips; low-income mult fitted to SIPP 0.33
elif w == 'rough':     # everyone like Diaries below poverty: 3.6 spikes, 3.4 dips a year, average CV 0.55
    sw = dict(ps=0.2, pd=0.2, sn=0.1)
    for _ in range(3):
        f = lambda s: {**s, 'ps_poor': s['ps'], 'pd_poor': s['pd'], 'sn_poor': s['sn']}
        sw['sn'] = bis(lambda x: M(w, f({**sw, 'sn': x}))['s_cvmean'], 0.55, 0.0, 0.6)
        sw['ps'] = bis(lambda x: M(w, f({**sw, 'ps': x}))['d_spk'], 3.6, 0.0, 0.45)
        sw['pd'] = bis(lambda x: M(w, f({**sw, 'pd': x}))['d_dip'], 3.4, 0.0, 0.45)
        print(sw, flush=True)
    sw = f(sw)
else:                  # middle: JPMC for everyone (spikes 22%, dips 11%, median CV 0.38); poor households use rough
    ro = json.load(open('fit4_rough.json'))
    sw = dict(ps=0.09, pd=0.08, sn=0.1, ps_poor=ro['ps'], pd_poor=ro['pd'], sn_poor=ro['sn'])
    for _ in range(3):
        sw['sn'] = bis(lambda x: M(w, {**sw, 'sn': x})['cv_inc'], 0.38, 0.0, 0.6)
        sw['ps'] = bis(lambda x: M(w, {**sw, 'ps': x})['ispike'], 0.22, 0.0, 0.45)
        sw['pd'] = bis(lambda x: M(w, {**sw, 'pd': x})['dip'], 0.11, 0.0, 0.45)
        print(sw, flush=True)
json.dump(sw, open(f'fit4_{w}.json', 'w')); print(w, 'done', round(time.time() - t0), 's')
