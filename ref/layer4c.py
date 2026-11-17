"""Layer 4 v2: forecaster C learns each person's own noise (Normal–Inverse-Gamma-style shrinkage of scale) and its
ranges are calibrated on a separate calibration set (conformal: pick quantile levels that deliver 90% / 5% each side)."""
import numpy as np, json, sys, pickle
from layer4 import library, series, project, STRAT, H
from layer2b import run
from layer1c import T
LEVELS = np.arange(0.5, 100, 0.5)        # stored percentiles of each predictive distribution
AT = (0, 3, 6, 12, 24)
EFF = 0.37          # effective degrees of freedom per observation for a MAD-based variance

def prior2(seqs):
    long = [q for q in seqs if len(q) >= 6]
    med = np.array([np.median(q) for q in long])
    mad = np.array([1.4826 * np.median(np.abs(q - np.median(q))) for q in long])
    ok = mad > 1e-6
    m0 = float(np.median(med)); tau = float((np.percentile(med, 75) - np.percentile(med, 25)) / 1.349)
    # Empirical Bayes fit of the spread prior (limma-style): s_i^2 | sigma_i^2 ~ sigma_i^2 chi2_d/d, sigma_i^2 ~ scaled-inv-chi2(nu0, s0^2)
    # => s_i^2 / s0^2 ~ F(d_i, nu0). Robust (MAD) variance treated as chi-square with effective df d = 0.37 (n-1) (MAD efficiency).
    from scipy.stats import f as Fd
    from scipy.optimize import minimize
    n_i = np.array([len(q) for q in long])[ok]; d_i = EFF * (n_i - 1); v_i = mad[ok] ** 2
    def nll(th):
        nu, s02 = np.exp(th)
        return -np.sum(Fd.logpdf(v_i / s02, d_i, nu) - np.log(s02))
    fit = minimize(nll, x0=[np.log(5.0), np.log(np.median(v_i))], method='Nelder-Mead')
    nu0, s02 = np.exp(fit.x); s0 = float(np.sqrt(s02)); nu0 = float(nu0)
    z = [(q - np.median(q)) / m for q, m in zip(long, mad) if m > 1e-6]  # standardized residual sequences
    return dict(m0=m0, tau2=tau ** 2, s0=s0, nu0=nu0, z=z, seqs=seqs)

def draw_z(pool, P, M, rng):
    idx = rng.integers(0, len(pool), P); U = np.empty((P, M))
    for p, k in enumerate(idx):
        q = pool[k]; U[p] = np.tile(q, int(np.ceil(M / len(q))))[:M]
    return U

def forecasts(world, PR, over=0.0, n_eval=3000, P=500, seed=21, miss=0.0, **kw):
    """Returns per forecast: (person, t, true months left, A, B levels..., C levels..., C pit, B pit)."""
    rng = np.random.default_rng([seed, 4])                            # forecaster's own stream
    r = run(n_eval * 3, seed, world, **json.load(open(f'fit_l2d_{world}.json')), **STRAT, over=over, **kw)
    c, cp, i, S, true, u = series(r)
    rows = []
    for k in range(min(n_eval, len(true))):
        for t in AT:
            if true[k] <= t - 1: continue
            cur = cp[k, 0] if t == 0 else c[k, t - 1]
            if cur <= 0.005: continue
            cens = true[k] >= 10 ** 6                                         # not card-free within the run: truth > T - t
            tr = true[k] - t + 1 if not cens else H + 1
            A = project(cur, i[k], S[k], np.ones((1, H)))[0]
            Bf = project(cur, i[k], S[k], draw_z(PR['seqs'], P, H, rng))
            obs = u[k, :t]
            if miss > 0 and t >= 1: obs = obs[rng.random(t) >= miss]
            n = len(obs)
            if n >= 1:
                ob = np.median(obs) if n >= 3 else obs.mean()
                sd = 1.4826 * np.median(np.abs(obs - np.median(obs))) if n >= 3 else PR['s0']
                d = EFF * max(n - 1, 0)
                s2 = (PR['nu0'] * PR['s0'] ** 2 + d * sd ** 2) / (PR['nu0'] + d)   # person's noise (posterior scale)
                prec = 1 / PR['tau2'] + n / s2
                pm = (PR['m0'] / PR['tau2'] + n * ob / s2) / prec; pv = 1 / prec
            else:
                s2 = PR['s0'] ** 2; pm = PR['m0']; pv = PR['tau2']
            mu = rng.normal(pm, np.sqrt(pv), P)
            Cf = project(cur, i[k], S[k], draw_z(PR['z'], P, H, rng) * np.sqrt(s2) + mu[:, None])
            if cens:   # only known: later than the months left in the run -> PIT drawn uniformly above F(T - t)
                lim = T - t
                pc = rng.uniform((Cf <= lim).mean(), 1.0); pb = rng.uniform((Bf <= lim).mean(), 1.0)
            else:
                pc = (Cf < tr).mean() + 0.5 * (Cf == tr).mean(); pb = (Bf < tr).mean() + 0.5 * (Bf == tr).mean()
            rows.append(np.concatenate([[k, t, tr, A], np.percentile(Bf, LEVELS), np.percentile(Cf, LEVELS), [pc, pb, float(cens)]]))
    return np.array(rows)

NL = len(LEVELS)
def cols(R):
    return dict(k=R[:, 0], t=R[:, 1], tr=R[:, 2], A=R[:, 3], B=R[:, 4:4 + NL], C=R[:, 4 + NL:4 + 2 * NL],
                pitC=R[:, 4 + 2 * NL], pitB=R[:, 5 + 2 * NL], cens=R[:, 6 + 2 * NL].astype(bool))

def calibrate(Rcal, q_lo=5, q_hi=95):
    X = cols(Rcal)
    return {t: (float(np.clip(np.percentile(X['pitC'][X['t'] == t], q_lo) * 100, 0.5, 99.5)),
                float(np.clip(np.percentile(X['pitC'][X['t'] == t], q_hi) * 100, 0.5, 99.5))) for t in AT}

def onesided_levels(Rcal, q=90):
    X = cols(Rcal); return {t: float(np.percentile(X['pitC'][X['t'] == t], q) * 100) for t in AT}

def at_level(M, level):
    j = np.clip(np.searchsorted(LEVELS, level), 0, NL - 1); return M[:, j]

def score_by(R, lv_by):
    """Late share for the 'card-free by' date at calibrated one-sided levels. Censored truths count as late only if the
    'by' date falls before the end of the run (we know the truth is later than that)."""
    X = cols(R); out = {}
    for t in AT:
        m = X['t'] == t
        if not m.any(): continue
        tr, cens = X['tr'][m], X['cens'][m]; by = at_level(X['C'][m], lv_by[t]); md = at_level(X['C'][m], 50)
        late = np.where(cens, by < (T - t + 1), tr > by)
        fin = ~cens
        out[t] = dict(n=int(m.sum()), late=float(late.mean()), gap=float(np.median(by - md)),
                      mae=float(np.median(np.abs(tr[fin] - md[fin]))) if fin.any() else float('nan'),
                      A_late=float(np.where(cens, X['A'][m] < (T - t + 1), tr > X['A'][m]).mean()))
    return out

OUT = 'l4c_'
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
        json.dump(dict(all=calibrate(Rc), no_rough=calibrate(Rn), all_by90=onesided_levels(Rc), no_rough_by90=onesided_levels(Rn)), open(OUT + 'levels.json', 'w')); __import__('stamp').write(OUT + 'levels.json')
        pickle.dump(dict(Rc=Rc, Rn=Rn), open(OUT + 'calsets.pkl', 'wb')); print('cal done', flush=True)
    else:              # test sets
        out = {}
        for w in worlds:
            for over in (0.0, 0.5):
                R = forecasts(w, PRall, over=over); pickle.dump(R, open(f'{OUT}R_{w}_{over}.pkl', 'wb')); __import__('stamp').write(f'{OUT}R_{w}_{over}.pkl'); print(w, over, flush=True)
        R = forecasts('rough', PRnr); pickle.dump(R, open(OUT + 'R_rough_unseen.pkl', 'wb')); __import__('stamp').write(OUT + 'R_rough_unseen.pkl')
        R = forecasts('middle', PRall, miss=0.25); pickle.dump(R, open(OUT + 'R_middle_miss.pkl', 'wb')); __import__('stamp').write(OUT + 'R_middle_miss.pkl')
        print('test done', flush=True)
