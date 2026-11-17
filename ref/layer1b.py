"""Layer 1, version 2: adds irregular extra income, lumpy purchases, and higher volatility below the poverty line.
Spec: credit-card-simulation-plan.md section 9.1 (v2)."""
import numpy as np
from layer1 import (MEDIAN_Y, Y_SPREAD, PAY_P, TYPE_P, SIG_BASE, DIP_SCALE, DIPS, JOB_LOSS, P_SHORT, EXIT_S, EXIT_L,
                    BENEFIT, REFUND_P, REFUND_AVG, REFUND_SG, ANNUAL_N, ANNUAL_SIZE, DEC, BIG_P, BIG_MED, BIG_SG,
                    SMALL_P, SMALL_MED, SMALL_SG, POVERTY, POOR_MULT, SIG_C, XTRA_SG, LUMP_MED, LUMP_SG,
                    WARM, T, WEEKS, WK, BW, CAL, _roll, _prior_median)

def simulate(N, seed, p_x, m_x, p_l, b_med_wk, b_sg, s=0.10, lam=0.25, maxcut=0.10, annual=ANNUAL_SIZE, dec=DEC,
             small_scale=1.0, big_fixed=False, poor_mult=POOR_MULT, sig_c=SIG_C, dip_mult=1.0, lump_med=LUMP_MED,
             y_spread=Y_SPREAD, fix_iters=2):
    rng = np.random.default_rng(seed)
    Y = MEDIAN_Y * np.exp(y_spread * rng.standard_normal(N))
    poor = Y < POVERTY
    vm = np.where(poor, poor_mult, 1.0)                     # volatility multiplier
    sched = rng.choice(4, N, p=PAY_P); typ = rng.choice(3, N, p=TYPE_P)
    pay = np.ones((N, T))
    w = sched == 0; pay[w] = WK[rng.integers(0, 7, w.sum())]
    b = sched == 1; pay[b] = BW[rng.integers(0, 14, b.sum())]
    sig = SIG_BASE[typ] * vm
    earn = pay * (1 + sig[:, None] * rng.standard_normal((N, T)))
    for (p, lo, hi) in DIPS:
        hit = rng.random((N, T)) < np.minimum(p * DIP_SCALE[typ] * vm * dip_mult, 0.9)[:, None]
        earn -= hit * rng.uniform(lo, hi, (N, T))
    earn = np.maximum(earn, 0)
    out = np.zeros(N, bool); ex = np.zeros(N)
    for t in range(T):
        st = (~out) & (rng.random(N) < JOB_LOSS)
        ex = np.where(st, np.where(rng.random(N) < P_SHORT, EXIT_S, EXIT_L), ex)
        out |= st; earn[out, t] = BENEFIT; out &= ~(rng.random(N) < ex)
    inc = earn * Y[:, None]
    # irregular extra income (new #18)
    xtra = (rng.random((N, T)) < p_x) * m_x * Y[:, None] * np.exp(XTRA_SG * rng.standard_normal((N, T)))
    inc += xtra
    refund = np.zeros((N, T))
    for yr in range(T // 12 + 1):
        gets = rng.random(N) < REFUND_P
        mon = yr * 12 + 1 + rng.integers(0, 3, N)
        size = REFUND_AVG * (Y / MEDIAN_Y) * np.exp(REFUND_SG * rng.standard_normal(N) - REFUND_SG ** 2 / 2)
        ok = gets & (mon < T); refund[np.nonzero(ok)[0], mon[ok]] = size[ok]
    inc += refund
    ann = np.zeros((N, T))
    for j in range(ANNUAL_N):
        mo = rng.integers(0, 12, N); ann += (CAL[None, :] == mo[:, None]) * annual * Y[:, None]
    decx = (CAL[None, :] == 11) * dec * Y[:, None]
    bscale = np.ones(N) if big_fixed else Y / MEDIAN_Y
    big = (rng.random((N, T)) < BIG_P) * BIG_MED * bscale[:, None] * np.exp(BIG_SG * rng.standard_normal((N, T)))
    small = (rng.random((N, T)) < SMALL_P * small_scale) * SMALL_MED * Y[:, None] * np.exp(SMALL_SG * rng.standard_normal((N, T)))
    want = (rng.random((N, T)) < p_l) * lump_med * Y[:, None] * np.exp(LUMP_SG * rng.standard_normal((N, T)))
    z = rng.standard_normal((N, T))
    Bstar = b_med_wk * np.exp(b_sg * rng.standard_normal(N)) * Y / WEEKS
    fixed = ann + decx + big + small
    # regular spending R: start from the income left after s and fixed extras, then correct so realised leftover = s
    R = inc[:, WARM:].mean(1) - s * Y - fixed[:, WARM:].mean(1)
    for it in range(fix_iters + 1):
        res = _run(N, inc, fixed, want, z, R, Bstar, Y, s, lam, maxcut, sig_c)
        if it == fix_iters: break
        # realised average spare money (set-aside + growth of balance) vs target s·Y; lumpy purchases count as spending
        got = res['setaside'][:, WARM:].mean(1) + (res['bal'][:, -1] - res['bal'][:, WARM - 1]) / (T - WARM) \
            - res['unpaid'][:, WARM:].mean(1)
        R = R + (got - s * Y)
    res.update(Y=Y, typ=typ, sched=sched, poor=poor, inc=inc, Bstar=Bstar, s=s, R=R)
    return res

def _run(N, inc, fixed, want, z, R, Bstar, Y, s, lam, maxcut, sig_c):
    B = Bstar.copy(); pend = np.zeros(N)
    bal = np.zeros((N, T)); spend = np.zeros((N, T)); sa_ = np.zeros((N, T)); unpaid = np.zeros((N, T)); lumps = np.zeros((N, T))
    Rp = np.maximum(R, 0)
    for t in range(T):
        adj = np.maximum(lam * (B - Bstar), -maxcut * Rp)
        c = np.maximum(Rp * (1 + sig_c * z[:, t]) + adj, 0) + fixed[:, t]
        B = B + inc[:, t] - c
        up = np.maximum(-B, 0); B = np.maximum(B, 0)
        pend = np.where(pend > 0, pend, want[:, t])
        buy = (pend > 0) & (B - pend >= 0.5 * Bstar + s * Y)       # made only if the balance allows; otherwise it waits
        B = B - buy * pend; lumps[:, t] = buy * pend; pend = np.where(buy, 0, pend)
        sa = np.minimum(s * Y, B); B = B - sa
        bal[:, t] = B; spend[:, t] = c - up + lumps[:, t]; sa_[:, t] = sa; unpaid[:, t] = up
    return dict(bal=bal, spend=spend, setaside=sa_, unpaid=unpaid, lumps=lumps)

def measure(r, mask=None):
    sel = (lambda x: x[mask]) if mask is not None else (lambda x: x)
    inc = sel(r['inc']); out = sel(r['spend']) + sel(r['setaside']); bal = sel(r['bal']); unpaid = sel(r['unpaid'])
    cv_i = _roll(inc, lambda v: v.std(2) / np.maximum(v.mean(2), 1e-9))
    cv_s = _roll(out, lambda v: v.std(2) / np.maximum(v.mean(2), 1e-9))
    mi = _prior_median(inc); ms = _prior_median(out)
    I = inc[:, WARM:]; S = out[:, WARM:]
    dip = I < 0.75 * mi; ispk = I > 1.25 * mi; sspk = S > 1.25 * ms
    with np.errstate(all='ignore'):
        spk_size = np.nanmean(np.where(ispk, I / mi - 1, np.nan))
    base = np.median(I, axis=1)
    buf = np.median(bal[:, WARM:], axis=1) / base
    with np.errstate(all='ignore'):
        dmed = np.nanmedian(np.where(dip, (mi - I) / base[:, None], np.nan), axis=1)
        smed = np.nanmedian(np.where(sspk, (S - ms) / base[:, None], np.nan), axis=1)
    hd = ~np.isnan(dmed); hs = ~np.isnan(smed); hb = hd & hs
    # Diaries style: per household-year, vs that year's average
    Iy = I.reshape(I.shape[0], -1, 12); my = Iy.mean(2, keepdims=True)
    d_cv = np.median(Iy.std(2) / np.maximum(my[..., 0], 1e-9))
    d_spk = (Iy > 1.25 * my).sum(2).mean(); d_dip = (Iy < 0.75 * my).sum(2).mean()
    return dict(cv_inc=np.median(cv_i), cv_spend=np.median(cv_s), dip=dip.mean(), ispike=ispk.mean(), spk_size=spk_size,
                sspike=sspk.mean(), both=(dip & sspk).mean(),
                lack_dip=(buf[hd] < dmed[hd]).mean(), lack_spk=(buf[hs] < smed[hs]).mean(),
                lack_both=(buf[hb] < (dmed + smed)[hb]).mean(),
                cash400=(bal[:, WARM:] >= 400).mean(), buf_wk=np.median(buf) * WEEKS,
                unpaid_mo=(unpaid[:, WARM:] > 0).mean(),
                unpaid_yr=(unpaid[:, WARM:].reshape(unpaid.shape[0], -1, 12).max(2) > 0).mean(),
                d_cv=d_cv, d_spk=d_spk, d_dip=d_dip)

TARGET = dict(ispike=0.22, spk_size=0.51, sspike=0.25, cash400=0.63, lack_both=0.65)
SPEC = [('p_x', 'ispike', 0.0, 0.6, 1, False), ('m_x', 'spk_size', 0.05, 2.0, 1, True),
        ('p_l', 'sspike', 0.0, 0.9, 1, False), ('b_med_wk', 'cash400', 0.05, 60.0, 1, True),
        ('b_sg', 'lack_both', 0.1, 3.5, None, False)]

def fit(N=5000, seed=1, rounds=3, start=None, **kw):
    p = dict(p_x=0.1, m_x=0.4, p_l=0.2, b_med_wk=4.0, b_sg=1.2) if start is None else dict(start)
    for rd in range(rounds):
        for name, tgt, lo, hi, d, geo in SPEC:
            if d is None:
                a = measure(simulate(N, seed, **{**p, name: lo + 0.3}, **kw))[tgt]
                c = measure(simulate(N, seed, **{**p, name: hi - 0.5}, **kw))[tgt]
                d = 1 if c > a else -1
            a, b = lo, hi
            for _ in range(10):
                mid = np.sqrt(a * b) if geo else (a + b) / 2
                v = measure(simulate(N, seed, **{**p, name: mid}, **kw))[tgt]
                if (v - TARGET[tgt]) * d < 0: a = mid
                else: b = mid
            p[name] = float(np.sqrt(a * b) if geo else (a + b) / 2)
        print('round', rd, {k: round(v, 3) for k, v in p.items()}, flush=True)
    return p
