"""Layer 4 v2: forecaster C learns each person's own noise (Normal–Inverse-Gamma-style shrinkage of scale) and its
ranges are calibrated on a separate calibration set (conformal: pick quantile levels that deliver 90% / 5% each side)."""
import numpy as np, json, sys, pickle
from layer4 import library, series, project, STRAT, H
from layer2b import run
from layer1c import T
LEVELS = np.arange(0.5, 100, 0.5)        # stored percentiles of each predictive distribution
AT = (0, 3, 6, 12, 24)

def prior2(seqs):
    long = [q for q in seqs if len(q) >= 6]
    med = np.array([np.median(q) for q in long])
    mad = np.array([1.4826 * np.median(np.abs(q - np.median(q))) for q in long])
    ok = mad > 1e-6
    m0 = float(np.median(med)); tau = float((np.percentile(med, 75) - np.percentile(med, 25)) / 1.349)
    s0 = float(np.median(mad[ok]))                                   # typical person's noise
    # how much person scales vary (log-sd) -> prior strength nu0 for the scale (inverse-gamma equivalent df)
    lsd = float(np.std(np.log(mad[ok])))
    nu0 = max(2.0, 2.0 / max(lsd ** 2, 1e-3))                         # var(log s^2) ≈ 2/nu for chi-square-type scale
    z = [(q - np.median(q)) / m for q, m in zip(long, mad) if m > 1e-6]  # standardized residual sequences
    return dict(m0=m0, tau2=tau ** 2, s0=s0, nu0=nu0, z=z, seqs=seqs)

def draw_z(pool, P, M, rng):
    idx = rng.integers(0, len(pool), P); U = np.empty((P, M))
    for p, k in enumerate(idx):
        q = pool[k]; U[p] = np.tile(q, int(np.ceil(M / len(q))))[:M]
    return U

def forecasts(world, PR, over=0.0, n_eval=3000, P=500, seed=21, miss=0.0, **kw):
    """Returns per forecast: (person, t, true months left, A, B levels..., C levels..., C pit, B pit)."""
    rng = np.random.default_rng(seed)
    r = run(n_eval * 3, seed, world, **json.load(open(f'fit_l2d_{world}.json')), **STRAT, over=over, **kw)
    c, cp, i, S, true, u = series(r)
    rows = []
    for k in range(min(n_eval, len(true))):
        for t in AT:
            if true[k] <= t - 1: continue
            cur = cp[k, 0] if t == 0 else c[k, t - 1]
            if cur <= 0.005: continue
            tr = true[k] - t + 1 if true[k] < 10 ** 6 else H + 1
            A = project(cur, i[k], S[k], np.ones((1, H)))[0]
            Bf = project(cur, i[k], S[k], draw_z(PR['seqs'], P, H, rng))
            obs = u[k, :t]
            if miss > 0 and t >= 1: obs = obs[rng.random(t) >= miss]
            n = len(obs)
            if n >= 1:
                ob = np.median(obs) if n >= 3 else obs.mean()
                sd = 1.4826 * np.median(np.abs(obs - np.median(obs))) if n >= 3 else PR['s0']
                s2 = (PR['nu0'] * PR['s0'] ** 2 + max(n - 1, 0) * sd ** 2) / (PR['nu0'] + max(n - 1, 0))   # person's noise
                prec = 1 / PR['tau2'] + n / s2
                pm = (PR['m0'] / PR['tau2'] + n * ob / s2) / prec; pv = 1 / prec
            else:
                s2 = PR['s0'] ** 2; pm = PR['m0']; pv = PR['tau2']
            mu = rng.normal(pm, np.sqrt(pv), P)
            Cf = project(cur, i[k], S[k], draw_z(PR['z'], P, H, rng) * np.sqrt(s2) + mu[:, None])
            rows.append(np.concatenate([[k, t, tr, A], np.percentile(Bf, LEVELS), np.percentile(Cf, LEVELS),
                                        [(Cf < tr).mean() + 0.5 * (Cf == tr).mean(), (Bf < tr).mean() + 0.5 * (Bf == tr).mean()]]))
    return np.array(rows)

NL = len(LEVELS)
def cols(R):
    return dict(k=R[:, 0], t=R[:, 1], tr=R[:, 2], A=R[:, 3], B=R[:, 4:4 + NL], C=R[:, 4 + NL:4 + 2 * NL],
                pitC=R[:, 4 + 2 * NL], pitB=R[:, 5 + 2 * NL])

def calibrate(Rcal):
    """Per check-in month: the quantile levels that put 5% of true dates below and 5% above (conformal on PIT)."""
    X = cols(Rcal); lv = {}
    for t in AT:
        p = X['pitC'][X['t'] == t]
        lv[t] = (float(np.clip(np.percentile(p, 5) * 100, 0.5, 99.5)), float(np.clip(np.percentile(p, 95) * 100, 0.5, 99.5)))
    return lv

def at_level(M, level):
    j = np.clip(np.searchsorted(LEVELS, level), 0, NL - 1); return M[:, j]

def score(R, lv=None):
    X = cols(R); out = {}
    for t in AT:
        m = X['t'] == t
        if not m.any(): continue
        tr = X['tr'][m]
        def sc(M, lo, md, hi):
            a, b, c = at_level(M, lo), at_level(M, md), at_level(M, hi)
            return dict(cover=float(((tr >= a) & (tr <= c)).mean()), late=float((tr > c).mean()), early=float((tr < a).mean()),
                        mae=float(np.median(np.abs(tr - b)[tr <= H])), width=float(np.median(c - a)))   # unfinished-in-run rows excluded from error
        o = dict(n=int(m.sum()), A_late=float((tr > X['A'][m]).mean()),
                 B=sc(X['B'][m], 5, 50, 95), C=sc(X['C'][m], 5, 50, 95))
        if lv is not None: o['Ccal'] = sc(X['C'][m], lv[t][0], 50, lv[t][1])
        out[t] = o
    return out

if __name__ == '__main__':
    job = sys.argv[1]
    worlds = ('calm', 'middle', 'rough')
    libs = {w: library(w) for w in worlds}
    PRall = prior2(libs['calm'] + libs['middle'] + libs['rough'])
    PRnr = prior2(libs['calm'] + libs['middle'])
    print('prior', {k: round(v, 3) for k, v in PRall.items() if k in ('m0', 'tau2', 's0', 'nu0')}, flush=True)
    if job == 'cal':   # calibration sets: separate seed, pooled worlds (and without rough for the unseen-world test)
        Rc = np.concatenate([forecasts(w, PRall, n_eval=1500, seed=31) for w in worlds])
        Rn = np.concatenate([forecasts(w, PRnr, n_eval=1500, seed=31) for w in ('calm', 'middle')])
        json.dump(dict(all=calibrate(Rc), no_rough=calibrate(Rn)), open('l4b_levels.json', 'w')); print('cal done', flush=True)
    else:              # test sets
        out = {}
        for w in worlds:
            for over in (0.0, 0.5):
                R = forecasts(w, PRall, over=over); pickle.dump(R, open(f'l4b_R_{w}_{over}.pkl', 'wb')); print(w, over, flush=True)
        R = forecasts('rough', PRnr); pickle.dump(R, open('l4b_R_rough_unseen.pkl', 'wb'))
        R = forecasts('middle', PRall, miss=0.25); pickle.dump(R, open('l4b_R_middle_miss.pkl', 'wb'))
        print('test done', flush=True)
