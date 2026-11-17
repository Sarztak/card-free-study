"""Life model only (no cards, no app): compare with JPMorgan Chase Institute cash-flow statistics."""
import numpy as np
from study1 import SIG, DIPSCALE, INCOME

def life_parts(rng, kind, S=600, months=36):
    si = SIG[kind]
    inc = INCOME * (1 + si * rng.standard_normal(months))
    for (pr, lo, hi) in ((0.12, 0.10, 0.30), (0.03, 0.30, 0.60)):
        hit = rng.random(months) < pr * DIPSCALE[kind]
        inc -= hit * rng.uniform(lo, hi, months) * INCOME
    out = False; ex = 0.0
    for t in range(months):
        if not out and rng.random() < 0.005:
            out = True; ex = 0.45 if rng.random() < 0.75 else 0.08
        if out:
            inc[t] = 0.45 * INCOME
            if rng.random() < ex: out = False
    living = (INCOME - S) * (1 + 0.85 * si * rng.standard_normal(months))
    bills = np.zeros(months)
    for (pr, med, sg) in ((0.038, 0.40, 0.8), (0.25, 0.08, 0.6)):
        hit = rng.random(months) < pr
        bills += hit * med * INCOME * np.exp(sg * rng.standard_normal(months))
    return inc, living + bills

def stats(inc, spend):
    cv_i, cv_s, dip, spike, both, n = [], [], 0, 0, 0, 0
    for t in range(12, len(inc)):
        wi, ws = inc[t - 11:t + 1], spend[t - 11:t + 1]
        cv_i.append(wi.std() / wi.mean()); cv_s.append(ws.std() / ws.mean())
        mi, ms = np.median(inc[t - 12:t]), np.median(spend[t - 12:t])
        d = inc[t] < 0.75 * mi; s = spend[t] > 1.25 * ms
        dip += d; spike += s; both += d and s; n += 1
    di, ds = np.diff(inc), np.diff(spend)
    return np.median(cv_i), np.median(cv_s), dip / n, spike / n, both / n, np.corrcoef(di, ds)[0, 1]

rng = np.random.default_rng(3)
rows = {}
for kind in ('stable', 'typical', 'volatile'):
    R = np.array([stats(*life_parts(rng, kind)) for _ in range(1500)])
    rows[kind] = R
w = {'stable': .7, 'typical': .22, 'volatile': .08}
names = ['income CV (median)', 'spending CV (median)', 'income-dip months (>25% below)', 'spending-spike months (>25% above)', 'dip and spike same month', 'correlation of income and spending changes']
real = ['0.38 (P10 0.22, P90 0.76)', '0.33', '11% (once every 9 months)', '25% (once every 4 months)', '1.5% (once every 5.5 years)', '0.24']
print(f"{'measure':42s} {'stable':>8s} {'typical':>8s} {'volatile':>8s} {'mix 70/22/8':>11s}   real (JPMorgan Chase Institute)")
for j, nm in enumerate(names):
    vals = [np.median(rows[k][:, j]) if j < 2 or j == 5 else rows[k][:, j].mean() for k in w]
    mix = sum(w[k] * v for k, v in zip(w, vals))
    fmt = (lambda v: f"{v:.2f}") if j in (0, 1, 5) else (lambda v: f"{100*v:.1f}%")
    print(f"{nm:42s} {fmt(vals[0]):>8s} {fmt(vals[1]):>8s} {fmt(vals[2]):>8s} {fmt(mix):>11s}   {real[j]}")
