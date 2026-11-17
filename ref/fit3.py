import numpy as np, json, sys, time
from layer1c import simulate, measure, POVERTY
N = 5000
def bis(f, target, lo, hi, it=10, geo=False):
    """f increasing in x. Returns x with f(x)≈target."""
    a, b = lo, hi
    for _ in range(it):
        m = np.sqrt(a * b) if geo else (a + b) / 2
        if f(m) < target: a = m
        else: b = m
    return float(np.sqrt(a * b) if geo else (a + b) / 2)

def M(world, sw, p, mask=None, n=N, seed=1):
    r = simulate(n, seed, world, sw, **p)
    if mask == 'poor': return measure(r, mask=r['poor'])
    if mask == 'low2': return measure(r, mask=r['Y'] < 2 * POVERTY)
    return measure(r)

def fit_world(world):
    p = dict(p_l=0.1, b_med_wk=4.0, b_sg=1.2)
    if world == 'calm':
        sw = dict(mult=1.0)
        sw['mult'] = bis(lambda x: M(world, dict(mult=x), p, 'low2')['s_cvmean'], 0.33, 1.0, 5.0)
    elif world == 'middle':
        sw = dict(ps=0.1, pd=0.05, ps_poor=0.25, pd_poor=0.25)
        for _ in range(2):
            # poor households: Diaries below poverty, 3.6 spikes / 3.4 dips a year (vs annual average)
            sw['ps_poor'] = bis(lambda x: M(world, {**sw, 'ps_poor': x}, p, 'poor')['d_spk'], 3.6, 0.0, 0.45)
            sw['pd_poor'] = bis(lambda x: M(world, {**sw, 'pd_poor': x}, p, 'poor')['d_dip'], 3.4, 0.0, 0.45)
            # everyone: JPMC spikes 22% / dips 11% of months (vs prior-12-month median)
            sw['ps'] = bis(lambda x: M(world, {**sw, 'ps': x}, p)['ispike'], 0.22, 0.0, 0.45)
            sw['pd'] = bis(lambda x: M(world, {**sw, 'pd': x}, p)['dip'], 0.11, 0.0, 0.45)
    else:  # rough: everyone like Diaries' households below poverty
        sw = dict(ps=0.25, pd=0.25)
        for _ in range(2):
            sw['ps'] = bis(lambda x: M(world, {**sw, 'ps_poor': sw['pd'] * 0 + x, 'ps': x, 'pd_poor': sw['pd']}, p)['d_spk'], 3.6, 0.0, 0.45)
            sw['pd'] = bis(lambda x: M(world, {**sw, 'pd': x, 'ps_poor': sw['ps'], 'pd_poor': x}, p)['d_dip'], 3.4, 0.0, 0.45)
        sw['ps_poor'], sw['pd_poor'] = sw['ps'], sw['pd']
    # spending: lumpy purchases.  middle → JPMC 25% of months (prior-12 median); calm, rough → Diaries ~2 a year
    for _ in range(2):
        if world == 'middle':
            p['p_l'] = bis(lambda x: M(world, sw, {**p, 'p_l': x})['sspike'], 0.25, 0.0, 0.9)
        else:
            p['p_l'] = bis(lambda x: M(world, sw, {**p, 'p_l': x})['d_sspk'], 2.0, 0.0, 0.9)
        # balances: SHED 63% hold ≥$400; JPMC 65% lack the buffer for a dip + spike together
        p['b_med_wk'] = bis(lambda x: M(world, sw, {**p, 'b_med_wk': x})['cash400'], 0.63, 0.02, 40.0, geo=True)
        lo = M(world, sw, {**p, 'b_sg': 0.3})['lack_both']; hi = M(world, sw, {**p, 'b_sg': 2.5})['lack_both']
        sgn = 1 if hi > lo else -1
        p['b_sg'] = bis(lambda x: sgn * M(world, sw, {**p, 'b_sg': x})['lack_both'], sgn * 0.65, 0.1, 3.0)
    return sw, p

if __name__ == '__main__':
    w = sys.argv[1]; t = time.time()
    sw, p = fit_world(w)
    json.dump(dict(sw=sw, p=p), open(f'fit3_{w}.json', 'w'))
    print(w, sw, p, round(time.time() - t), 's', flush=True)
