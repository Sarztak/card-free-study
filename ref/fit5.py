"""Income fit per world with spike-size spread. Data: spike/dip frequency, average spike size. Fitted: spread (tau) to CV."""
import numpy as np, json, sys, time
from layer1c import simulate, measure
from fit3 import bis
N = 5000; P = dict(p_l=0.0, b_med_wk=4.0, b_sg=0.8, fix_iters=0)
def M(w, sw, mask=None):
    r = simulate(N, 1, w, sw, **P)
    return measure(r, mask=r['poor']) if mask == 'poor' else measure(r)
w = sys.argv[1]; t0 = time.time()
if w == 'rough':   # Diaries below poverty: 3.6 spikes, 3.4 dips a year, spikes avg +55%, CV 0.55 (all vs annual average)
    sw = dict(ps=0.25, pd=0.25, sn=0.05, m=0.55, tau=0.8)
    f = lambda s: {**s, 'ps_poor': s['ps'], 'pd_poor': s['pd'], 'sn_poor': s['sn'], 'm_poor': s['m'], 'tau_poor': s['tau']}
    for _ in range(3):
        sw['tau'] = bis(lambda x: M(w, f({**sw, 'tau': x}))['s_cvmean'], 0.55, 0.0, 2.5, it=9)
        sw['ps'] = bis(lambda x: M(w, f({**sw, 'ps': x}))['d_spk'], 3.6, 0.0, 0.5, it=9)
        sw['pd'] = bis(lambda x: M(w, f({**sw, 'pd': x}))['d_dip'], 3.4, 0.0, 0.5, it=9)
        sw['m'] = bis(lambda x: M(w, f({**sw, 'm': x}))['spk_size'], 0.55, 0.26, 1.2, it=9)
        print(sw, flush=True)
    sw = f(sw)
else:              # middle: JPMC spikes 22%, dips 11%, average spike +51%, median CV 0.38; poor households use rough
    ro = json.load(open('fit5_rough.json'))
    sw = dict(ps=0.1, pd=0.09, sn=0.05, m=0.5, tau=0.8, ps_poor=ro['ps'], pd_poor=ro['pd'], sn_poor=ro['sn'],
              m_poor=ro['m'], tau_poor=ro['tau'])
    for _ in range(3):
        sw['tau'] = bis(lambda x: M(w, {**sw, 'tau': x})['cv_inc'], 0.38, 0.0, 2.5, it=9)
        sw['ps'] = bis(lambda x: M(w, {**sw, 'ps': x})['ispike'], 0.22, 0.0, 0.5, it=9)
        sw['pd'] = bis(lambda x: M(w, {**sw, 'pd': x})['dip'], 0.11, 0.0, 0.5, it=9)
        sw['m'] = bis(lambda x: M(w, {**sw, 'm': x})['spk_size'], 0.51, 0.26, 1.2, it=9)
        print(sw, flush=True)
json.dump(sw, open(f'fit5_{w}.json', 'w')); print(w, 'done', round(time.time() - t0), 's')
