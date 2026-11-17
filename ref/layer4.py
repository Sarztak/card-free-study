"""Layer 4: forecast honesty. Observable per person: carried balance after each payment (statements), APR, stated amount S."""
import numpy as np, json, sys
from layer2b import run
from layer1c import T
STRAT = dict(app=6, v2=True, ask=True)
H = T          # forecast horizon cap (months)

def series(r):
    """Per app user: carried balances c_0.., monthly rate i, stated S, true first card-free month (index), x/S series."""
    d = np.nonzero(r['debt0'])[0]
    c = r['carried'][d]; i = r['iw'][d] / 12; S = r['S_app'][d]
    co_cum = (np.cumsum(r['co_n'][d], axis=1) > 0) if 'co_n' in r else np.zeros_like(c, bool)
    zero = (c <= 0.005) & ~co_cum                                     # card-free only without a charge-off
    true = np.where(zero.any(1), zero.argmax(1), 10 ** 6)          # month index of first card-free (10**6: never in the run)
    first_co = np.where(co_cum.any(1), co_cum.argmax(1), 10 ** 6)
    c_prev = np.concatenate([(r['D0'][d] if 'D0' in r else c[:, :1])[:, None], c[:, :-1]], axis=1)
    x = c_prev * (1 + i[:, None]) - c                                # net paydown (observable)
    u = x / S[:, None]
    series.first_co = first_co
    return c, c_prev, i, S, true, u

def library(world, seed=11, N=20000, **kw):
    r = run(N, seed, world, **json.load(open(f'fit_l2d_{world}.json')), **STRAT, **kw)
    c, cp, i, S, true, u = series(r)
    fc = series.first_co
    seqs = [u[k, :min(true[k], fc[k], T)] for k in range(len(true)) if min(true[k], fc[k], T) >= 1]   # stop at a charge-off
    return seqs

def prior(seqs):
    """Robust population prior: person-level typical paydown ratio (median) and month-to-month noise (MAD)."""
    long = [q for q in seqs if len(q) >= 6]
    med = np.array([np.median(q) for q in long])
    m0 = float(np.median(med)); tau = float((np.percentile(med, 75) - np.percentile(med, 25)) / 1.349)
    res = np.concatenate([q - np.median(q) for q in long]); sig = float(1.4826 * np.median(np.abs(res)))
    resid = [q - np.median(q) for q in seqs if len(q) >= 3]
    return dict(m0=m0, tau2=tau ** 2, sig2=sig ** 2, seqs=seqs, resid=resid)

def project(c0, i, S, U):
    """U: paths × months of u. Returns months until card-free (1-based) per path, capped at H+1."""
    P, M = U.shape; c = np.full(P, c0); out = np.full(P, H + 1.0); alive = np.ones(P, bool)
    for m in range(M):
        c = c * (1 + i) - U[:, m] * S
        hit = alive & (c <= 0.005); out[hit] = m + 1; alive &= ~hit
        if not alive.any(): break
    return out

def draw_paths(pool, P, M, rng, shift=None):
    idx = rng.integers(0, len(pool), P); U = np.empty((P, M))
    for p, k in enumerate(idx):
        q = pool[k]; reps = int(np.ceil(M / len(q))); U[p] = np.tile(q, reps)[:M]
    if shift is not None: U = U + shift[:, None]
    return U

def evaluate(world, PR, over=0.0, n_eval=3000, P=500, at=(0, 3, 6, 12, 24), seed=21, miss=0.0, **kw):
    rng = np.random.default_rng(seed)
    r = run(n_eval * 3, seed, world, **json.load(open(f'fit_l2d_{world}.json')), **STRAT, over=over, **kw)
    c, cp, i, S, true, u = series(r)
    sel = np.arange(min(n_eval, len(true)))
    res = []
    for k in sel:
        for t in at:
            if true[k] <= t - 1 or t >= T - 1: continue      # already card-free before this check-in
            if t == 0: cur = cp[k, 0]
            else: cur = c[k, t - 1]
            if cur <= 0.005: continue
            M = H; tr = true[k] - t + 1 if true[k] < 10 ** 6 else H + 1   # months from now
            # A plain
            A = project(cur, i[k], S[k], np.ones((1, M)))[0]
            # B population
            Bp = project(cur, i[k], S[k], draw_paths(PR['seqs'], P, M, rng))
            # C learning: posterior on person mean from observed u[0:t]
            obs = u[k, :t]
            if miss > 0 and t >= 1: obs = obs[rng.random(t) >= miss]
            if t >= 1:
                ob = np.median(obs) if len(obs) >= 3 else (obs.mean() if len(obs) else PR['m0'])
                prec = 1 / PR['tau2'] + len(obs) / PR['sig2']
                pm = (PR['m0'] / PR['tau2'] + len(obs) * ob / PR['sig2']) / prec; pv = 1 / prec
                mu = rng.normal(pm, np.sqrt(pv), P)
                Cp = project(cur, i[k], S[k], draw_paths(PR['resid'], P, M, rng, shift=mu))
            else:
                Cp = Bp
            res.append((k, t, tr, A, *np.percentile(Bp, [5, 50, 95]), *np.percentile(Cp, [5, 50, 95])))
    return np.array(res)

def score(R):
    out = {}
    for t in sorted(set(R[:, 1].astype(int).tolist())):
        X = R[R[:, 1] == t]; tr = X[:, 2]
        def sc(lo, md, hi):
            return dict(cover=float(((tr >= lo) & (tr <= hi)).mean()), late=float((tr > hi).mean()),
                        mae=float(np.median(np.abs(tr - md))), width=float(np.median(hi - lo)))
        out[int(t)] = dict(n=len(X), A=dict(late=float((tr > X[:, 3]).mean()), mae=float(np.median(np.abs(tr - X[:, 3])))),
                      B=sc(X[:, 4], X[:, 5], X[:, 6]), C=sc(X[:, 7], X[:, 8], X[:, 9]))
    return out

if __name__ == '__main__':
    import pickle
    job = sys.argv[1]
    libs = {w: library(w) for w in ('calm', 'middle', 'rough')}
    pooled = prior(libs['calm'] + libs['middle'] + libs['rough'])
    no_rough = prior(libs['calm'] + libs['middle'])
    print('prior pooled', {k: round(v, 3) for k, v in pooled.items() if k in ('m0', 'tau2', 'sig2')}, flush=True)
    out = {}
    worlds = ('calm', 'middle', 'rough') if job == 'main' else ('rough',)
    for w in worlds:
        for over in ((0.0, 0.25, 0.5) if job == 'main' else (0.0,)):
            if job == 'main': key, PR, kw = f'{w} over{over}', pooled, {}
            elif job == 'loo': key, PR, kw = f'{w} prior-without-rough', no_rough, {}
            R = evaluate(w, PR, over=over, **kw); out[key] = score(R); print(key, flush=True)
            pickle.dump(R, open(f'l4_R_{key.replace(" ", "_")}.pkl', 'wb'))
    if job == 'main':
        R = evaluate('middle', pooled, miss=0.25); out['middle lapses25'] = score(R)
    json.dump(out, open(f'layer4_{job}.json', 'w'))
