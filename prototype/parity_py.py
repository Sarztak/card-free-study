import sys, json, numpy as np
sys.path.insert(0, '../cc/ref')
from layer4 import project, H
from layer4c import draw_z, EFF
PR = json.load(open('forecaster_export.json')); PR['z'] = [np.array(q) for q in PR['z']]
lv = {int(k): v for k, v in PR['by_level'].items()}
def level(n):
    ks = sorted(lv)
    if n <= ks[0]: return lv[ks[0]]
    for a, b in zip(ks, ks[1:]):
        if n <= b: return lv[a] + (n - a) / (b - a) * (lv[b] - lv[a])
    return lv[ks[-1]]
def fc(cur, i, S, obs, P=40000, seed=3):
    rng = np.random.default_rng(seed); obs = np.array(obs, float); n = len(obs)   # same steps as layer4c.forecasts
    if n >= 1:
        ob = np.median(obs) if n >= 3 else obs.mean()
        sd = 1.4826 * np.median(np.abs(obs - np.median(obs))) if n >= 3 else PR['s0']
        d = EFF * max(n - 1, 0); s2 = (PR['nu0'] * PR['s0'] ** 2 + d * sd ** 2) / (PR['nu0'] + d)
        prec = 1 / PR['tau2'] + n / s2; pm = (PR['m0'] / PR['tau2'] + n * ob / s2) / prec; pv = 1 / prec
    else: s2 = PR['s0'] ** 2; pm = PR['m0']; pv = PR['tau2']
    mu = rng.normal(pm, np.sqrt(pv), P)
    Cf = project(cur, i, S, draw_z(PR['z'], P, H, rng) * np.sqrt(s2) + mu[:, None])
    return float(np.percentile(Cf, 50)), float(np.percentile(Cf, level(n)))
cases = json.load(open('parity_cases.json'))
print(json.dumps([fc(*c) for c in cases]))
