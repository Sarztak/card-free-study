"""Layer 1, version 3 (three worlds: calm=SIPP, middle=JPMC, rough=Diaries poor): adds irregular extra income, lumpy purchases, and higher volatility below the poverty line.
Spec: credit-card-simulation-plan.md section 9.1 (v2)."""
import numpy as np
from layer1 import (MEDIAN_Y, Y_SPREAD, PAY_P, TYPE_P, SIG_BASE, DIP_SCALE, DIPS, JOB_LOSS, P_SHORT, EXIT_S, EXIT_L,
                    BENEFIT, REFUND_P, REFUND_AVG, REFUND_SG, ANNUAL_N, ANNUAL_SIZE, DEC, BIG_P, BIG_MED, BIG_SG,
                    SMALL_P, SMALL_MED, SMALL_SG, POVERTY, POOR_MULT, SIG_C, XTRA_SG, LUMP_MED, LUMP_SG,
                    WARM, T, WEEKS, WK, BW, CAL, _roll, _prior_median)

def _households(N, rng, y_spread, b_med_wk, b_sg, world, sw, poor_mult):
    """What a household IS (known to it): income level, pay schedule, type, usual cushion, annual-bill months."""
    Y = MEDIAN_Y * np.exp(y_spread * rng.standard_normal(N))
    poor = Y < POVERTY
    sched = rng.choice(4, N, p=PAY_P); typ = rng.choice(3, N, p=TYPE_P)
    pay = np.ones((N, T))
    w = sched == 0; pay[w] = WK[rng.integers(0, 7, w.sum())]
    b = sched == 1; pay[b] = BW[rng.integers(0, 14, b.sum())]
    ann_mo = rng.integers(0, 12, (ANNUAL_N, N))
    Bstar = b_med_wk * np.exp(b_sg * rng.standard_normal(N)) * Y / WEEKS
    return dict(Y=Y, poor=poor, sched=sched, typ=typ, pay=pay, ann_mo=ann_mo, Bstar=Bstar)

def _shocks(H, rng, world, sw, p_l, annual, dec, small_scale, big_fixed, lump_med):
    """What HAPPENS to a household (unknown in advance): income swings, job loss, refunds, bills, lumpy wants, noise."""
    Y, poor, typ, pay = H['Y'], H['poor'], H['typ'], H['pay']; N = len(Y)
    if world == 'calm':
        vm = np.where(Y < 2 * POVERTY, sw['mult'], 1.0)
        sig = SIG_BASE[typ] * vm
        earn = pay * (1 + sig[:, None] * rng.standard_normal((N, T)))
        for (p, lo, hi) in DIPS:
            hit = rng.random((N, T)) < np.minimum(p * DIP_SCALE[typ] * vm, 0.9)[:, None]
            earn -= hit * rng.uniform(lo, hi, (N, T))
    else:
        ps = np.where(poor, sw['ps_poor'], sw['ps']); pd = np.where(poor, sw['pd_poor'], sw['pd'])
        u = rng.random((N, T))
        spk = u < ps[:, None]; dip = (u >= ps[:, None]) & (u < (ps + pd)[:, None])
        sn = np.where(poor, sw.get('sn_poor', 0.05), sw.get('sn', 0.05))
        mult = 1 + sn[:, None] * rng.standard_normal((N, T))
        m_ = np.where(poor, sw.get('m_poor', 0.55), sw.get('m', 0.55))[:, None]
        tau = np.where(poor, sw.get('tau_poor', 0.3), sw.get('tau', 0.3))[:, None]
        ssz = 0.25 + (m_ - 0.25) * np.exp(tau * rng.standard_normal((N, T)) - tau ** 2 / 2)
        ssz = ssz * sw.get('swing', 1.0)                                   # Stress world: swings 1.5x larger
        mult = np.where(spk, 1 + np.minimum(ssz, 10), mult)
        mult = np.where(dip, 1 - np.minimum(rng.uniform(0.3, 0.7, (N, T)) * sw.get('swing', 1.0), 0.95), mult)
        earn = pay * mult
    earn = np.maximum(earn, 0)
    out = np.zeros(N, bool); ex = np.zeros(N)
    for t in range(T):
        st = (~out) & (rng.random(N) < JOB_LOSS)
        ex = np.where(st, np.where(rng.random(N) < P_SHORT, EXIT_S, EXIT_L), ex)
        out |= st; earn[out, t] = BENEFIT; out &= ~(rng.random(N) < ex)
    inc = earn * Y[:, None]
    refund = np.zeros((N, T))
    for yr in range(T // 12 + 1):
        gets = rng.random(N) < REFUND_P
        mon = yr * 12 + 1 + rng.integers(0, 3, N)
        size = REFUND_AVG * (Y / MEDIAN_Y) * np.exp(REFUND_SG * rng.standard_normal(N) - REFUND_SG ** 2 / 2)
        ok = gets & (mon < T); refund[np.nonzero(ok)[0], mon[ok]] = size[ok]
    inc = inc + refund
    ann = np.zeros((N, T))
    for j in range(ANNUAL_N):
        ann += (CAL[None, :] == H['ann_mo'][j][:, None]) * annual * Y[:, None]
    decx = (CAL[None, :] == 11) * dec * Y[:, None]
    bscale = np.ones(N) if big_fixed else Y / MEDIAN_Y
    big = (rng.random((N, T)) < BIG_P) * BIG_MED * bscale[:, None] * np.exp(BIG_SG * rng.standard_normal((N, T)))
    small = (rng.random((N, T)) < SMALL_P * small_scale) * SMALL_MED * Y[:, None] * np.exp(SMALL_SG * rng.standard_normal((N, T)))
    want = (rng.random((N, T)) < p_l) * lump_med * Y[:, None] * np.exp(LUMP_SG * rng.standard_normal((N, T)))
    z = rng.standard_normal((N, T))
    return dict(inc=inc, refund=refund, fixed=ann + decx + big + small, want=want, z=z)

def _budget_R(H, Xs, s):
    """Regular spending = what the household budgets around: EXPECTED income - expected bills - expected lumpy purchases
    - planned spare money, averaged over alternative futures (never its own). No tuning loop: a 'leftover = s' target
    doesn't pin R down, because the spend-down rule can absorb any gap (low R with a large cash pile also hits it)."""
    Y = H['Y']
    return np.mean([X['inc'][:, WARM:].mean(1) - X['fixed'][:, WARM:].mean(1) - X['want'][:, WARM:].mean(1) for X in Xs], axis=0) - s * Y

def simulate(N, seed, world, sw, p_l, b_med_wk, b_sg, s=0.10, lam=0.25, maxcut=0.10, annual=ANNUAL_SIZE, dec=DEC,
             small_scale=1.0, big_fixed=False, poor_mult=POOR_MULT, sig_c=SIG_C, dip_mult=1.0, lump_med=LUMP_MED,
             y_spread=Y_SPREAD, fix_iters=8, n_alt=4):
    """Regular spending R is set from each household's EXPECTED life: its own characteristics with n_alt independent
    alternative shock paths (never its own future). The real path then plays out with that R."""
    H = _households(N, np.random.default_rng([seed, 0]), y_spread, b_med_wk, b_sg, world, sw, poor_mult)
    sargs = (world, sw, p_l, annual, dec, small_scale, big_fixed, lump_med)
    X = _shocks(H, np.random.default_rng([seed, 1]), *sargs)                       # the real future
    alts = [_shocks(H, np.random.default_rng([seed, 1000 + k]), *sargs) for k in range(n_alt)]
    R = _budget_R(H, alts, s)                                                     # expected, from other possible futures
    Y, Bstar = H['Y'], H['Bstar']
    res = _run(N, X['inc'], X['fixed'], X['want'], X['z'], R, Bstar, Y, s, lam, maxcut, sig_c)
    res.update(Y=Y, typ=H['typ'], sched=H['sched'], poor=H['poor'], inc=X['inc'], Bstar=Bstar, s=s, R=R, fixed=X['fixed'],
               want=X['want'], z=X['z'], refund=X['refund'], lam=lam, maxcut=maxcut, sig_c=sig_c)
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
                d_cv=d_cv, d_spk=d_spk, d_dip=d_dip,
                s_cvmean=(Iy.std(2) / np.maximum(my[..., 0], 1e-9)).mean(),
                s_anydip=(Iy < 0.75 * my).any(2).mean(), s_any=(np.abs(Iy / my - 1) > 0.25).any(2).mean(),
                s_five=((np.abs(Iy / my - 1) > 0.25).sum(2) >= 5).mean(),
                d_sspk=(S.reshape(S.shape[0], -1, 12) > 1.25 * S.reshape(S.shape[0], -1, 12).mean(2, keepdims=True)).sum(2).mean(),
                unpaid_avg=unpaid[:, WARM:].mean() / np.maximum(base.mean(), 1))

