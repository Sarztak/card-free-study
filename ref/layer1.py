"""Layer 1: a household's money (income, spending, bank balance), no cards, no app.
Spec: credit-card-simulation-plan.md section 9.1. Parameter numbers (#) refer to the spec tables."""
import numpy as np, datetime as dt

MEDIAN_Y = 6340.0          # 1  Census 2025 post-tax median household income / 12
Y_SPREAD = 0.75            # 1  assumed
PAY_P = [0.27, 0.43, 0.20, 0.10]   # 2  weekly, biweekly, semimonthly, monthly (BLS 2023)
TYPE_P = [0.70, 0.22, 0.08]        # 3  steady, sometimes, often (SHED 2025)
SIG_BASE = np.array([0.03, 0.15, 0.30])  # 7  shape; scaled by fitted k
DIP_SCALE = np.array([0.25, 1.0, 2.0])   # 8
DIPS = [(0.12, 0.10, 0.30), (0.03, 0.30, 0.60)]
JOB_LOSS, P_SHORT, EXIT_S, EXIT_L, BENEFIT = 0.005, 0.75, 0.45, 0.08, 0.45   # 9
REFUND_P, REFUND_AVG, REFUND_SG = 0.73, 3676.0, 0.5    # 10
ANNUAL_N, ANNUAL_SIZE = 2, 0.10                        # 6
DEC = 0.20                                             # 13
BIG_P, BIG_MED, BIG_SG = 0.038, 1520.0, 0.8            # 14
SMALL_P, SMALL_MED, SMALL_SG = 0.25, 0.08, 0.6         # 15
POVERTY = 2500.0          # take-home/month; HHS 2025 guideline ~$26,650 (3 people) to $32,150 (4); assumed cut
POOR_MULT = 2.25          # Diaries: labour-earnings CV 72% below poverty vs 32% above 2x poverty
SIG_C = 0.10              # 12 everyday spending noise, now assumed (0.05-0.20)
XTRA_SG = 0.6             # irregular extra income size spread (assumed)
LUMP_MED, LUMP_SG = 0.30, 0.6   # lumpy purchase size (share of Y), assumed
WARM, MONTHS = 12, 120
T = WARM + MONTHS
WEEKS = 4.33

def _paycounts():
    start = dt.date(2015, 1, 1)
    def counts(step, phase):
        c = np.zeros(T)
        d = start + dt.timedelta(days=phase)
        while True:
            m = (d.year - start.year) * 12 + d.month - 1
            if m >= T: break
            c[m] += 1; d += dt.timedelta(days=step)
        return c
    wk = np.array([counts(7, p) for p in range(7)]) * 12 / 52        # pay as share of Y
    bw = np.array([counts(14, p) for p in range(14)]) * 12 / 26
    cal = np.array([(start.month - 1 + m) % 12 for m in range(T)])   # 0 = Jan
    return wk, bw, cal
WK, BW, CAL = _paycounts()

def simulate(N, seed, k, sig_c, b_med_wk, b_sg, s=0.10, lam=0.25, maxcut=0.10,
             annual=ANNUAL_SIZE, dec=DEC, small_scale=1.0, big_fixed=False, refund_scaled=True):
    rng = np.random.default_rng(seed)
    Y = MEDIAN_Y * np.exp(Y_SPREAD * rng.standard_normal(N))
    sched = rng.choice(4, N, p=PAY_P); typ = rng.choice(3, N, p=TYPE_P)
    pay = np.ones((N, T))
    w = sched == 0; pay[w] = WK[rng.integers(0, 7, w.sum())]
    b = sched == 1; pay[b] = BW[rng.integers(0, 14, b.sum())]
    sig = k * SIG_BASE[typ]
    # earnings
    earn = pay * (1 + sig[:, None] * rng.standard_normal((N, T)))
    for (p, lo, hi) in DIPS:
        hit = rng.random((N, T)) < p * DIP_SCALE[typ][:, None]
        earn -= hit * rng.uniform(lo, hi, (N, T))
    earn = np.maximum(earn, 0)
    out = np.zeros(N, bool); ex = np.zeros(N)
    for t in range(T):
        start = (~out) & (rng.random(N) < JOB_LOSS)
        ex = np.where(start, np.where(rng.random(N) < P_SHORT, EXIT_S, EXIT_L), ex)
        out |= start
        earn[out, t] = BENEFIT
        out &= ~(rng.random(N) < ex)
    inc = earn * Y[:, None]
    # tax refund
    rscale = (Y / MEDIAN_Y) if refund_scaled else np.ones(N)
    refund = np.zeros((N, T))
    for yr in range(T // 12 + 1):
        gets = rng.random(N) < REFUND_P
        mon = yr * 12 + 1 + rng.integers(0, 3, N)
        size = REFUND_AVG * rscale * np.exp(REFUND_SG * rng.standard_normal(N) - REFUND_SG ** 2 / 2)
        ok = gets & (mon < T)
        refund[np.nonzero(ok)[0], mon[ok]] = size[ok]
    inc += refund
    # spending pieces (dollars)
    ann = np.zeros((N, T))
    for j in range(ANNUAL_N):
        mo = rng.integers(0, 12, N)
        ann += (CAL[None, :] == mo[:, None]) * annual * Y[:, None]
    decx = (CAL[None, :] == 11) * dec * Y[:, None]
    bscale = np.ones(N) if big_fixed else Y / MEDIAN_Y
    big = (rng.random((N, T)) < BIG_P) * BIG_MED * bscale[:, None] * np.exp(BIG_SG * rng.standard_normal((N, T)))
    small = (rng.random((N, T)) < SMALL_P * small_scale) * SMALL_MED * Y[:, None] * np.exp(SMALL_SG * rng.standard_normal((N, T)))
    # regular spending set so average leftover = s*Y (expected values per household)
    dip_loss = DIP_SCALE[typ] * sum(p * (lo + hi) / 2 for p, lo, hi in DIPS)
    m_out = 1 / (P_SHORT / EXIT_S + (1 - P_SHORT) / EXIT_L) ; frac_out = JOB_LOSS / (JOB_LOSS + m_out)
    e_inc = Y * ((1 - dip_loss) * (1 - frac_out) + frac_out * BENEFIT) + REFUND_P * REFUND_AVG * rscale / 12
    e_extra = Y * (annual * ANNUAL_N / 12 + dec / 12 + SMALL_P * small_scale * SMALL_MED * np.exp(SMALL_SG ** 2 / 2)) \
        + BIG_P * BIG_MED * bscale * np.exp(BIG_SG ** 2 / 2)
    R = e_inc - s * Y - e_extra
    reg = R[:, None] * (1 + sig_c * rng.standard_normal((N, T)))
    reg = np.maximum(reg, 0)
    # usual balance B* (dollars)
    Bstar = b_med_wk * np.exp(b_sg * rng.standard_normal(N)) * Y / WEEKS
    B = Bstar.copy()
    bal = np.zeros((N, T)); spend = np.zeros((N, T)); setaside = np.zeros((N, T)); unpaid = np.zeros((N, T))
    for t in range(T):
        adj = np.maximum(lam * (B - Bstar), -maxcut * R)
        c = np.maximum(reg[:, t] + adj, 0) + ann[:, t] + decx[:, t] + big[:, t] + small[:, t]
        B = B + inc[:, t] - c
        up = np.maximum(-B, 0); B = np.maximum(B, 0)
        sa = np.minimum(s * Y, B); B = B - sa
        bal[:, t] = B; spend[:, t] = c - up; setaside[:, t] = sa; unpaid[:, t] = up
    return dict(Y=Y, typ=typ, sched=sched, inc=inc, spend=spend, setaside=setaside, bal=bal, unpaid=unpaid,
                Bstar=Bstar, s=s)

def _roll(x, fn):
    """fn over the window t-11..t for t in WARM..T-1 (shape N × MONTHS)."""
    from numpy.lib.stride_tricks import sliding_window_view
    v = sliding_window_view(x, 12, axis=1)[:, WARM - 11:]
    return fn(v)

def _prior_median(x):
    from numpy.lib.stride_tricks import sliding_window_view
    v = sliding_window_view(x, 12, axis=1)[:, WARM - 12:T - 12]   # t-12..t-1
    return np.median(v, axis=2)

def measure(r, with_setaside=True, mask=None):
    inc = r['inc']; out = r['spend'] + (r['setaside'] if with_setaside else 0)
    if mask is not None:
        inc, out = inc[mask], out[mask]; bal = r['bal'][mask]; unpaid = r['unpaid'][mask]
    else:
        bal, unpaid = r['bal'], r['unpaid']
    cv_i = _roll(inc, lambda v: v.std(2) / np.maximum(v.mean(2), 1e-9))
    cv_s = _roll(out, lambda v: v.std(2) / np.maximum(v.mean(2), 1e-9))
    mi = _prior_median(inc); ms = _prior_median(out)
    I = inc[:, WARM:]; S = out[:, WARM:]
    dip = I < 0.75 * mi; ispk = I > 1.25 * mi; sspk = S > 1.25 * ms
    both = dip & sspk
    # buffers, JPMC style (ratio to baseline monthly income)
    base = np.median(inc[:, WARM:], axis=1)
    buf = np.median(bal[:, WARM:], axis=1) / base
    dsz = np.where(dip, (mi - I) / base[:, None], np.nan)
    ssz = np.where(sspk, (S - ms) / base[:, None], np.nan)
    with np.errstate(all='ignore'):
        dmed = np.nanmedian(dsz, axis=1); smed = np.nanmedian(ssz, axis=1)
    hd = ~np.isnan(dmed); hs = ~np.isnan(smed); hb = hd & hs
    comb = dmed + smed
    return dict(
        cv_inc=np.median(cv_i), cv_spend=np.median(cv_s),
        dip=dip.mean(), ispike=ispk.mean(), sspike=sspk.mean(), both=both.mean(),
        lack_dip=(buf[hd] < dmed[hd]).mean(), dip_wk=np.median(dmed[hd]) * WEEKS,
        lack_spk=(buf[hs] < smed[hs]).mean(), spk_wk=np.median(smed[hs]) * WEEKS,
        lack_both=(buf[hb] < comb[hb]).mean(), both_wk=np.median(comb[hb]) * WEEKS,
        cash400=(bal[:, WARM:] >= 400).mean(),
        buf_wk=np.median(buf) * WEEKS,
        unpaid_mo=(unpaid[:, WARM:] > 0).mean(),
        unpaid_yr=(unpaid[:, WARM:].reshape(unpaid.shape[0], -1, 12).max(2) > 0).mean(),
        setaside_full=(r['setaside'][mask if mask is not None else slice(None)][:, WARM:] >=
                       (r['s'] * r['Y'][mask if mask is not None else slice(None)])[:, None] - 1e-6).mean(),
    )

TARGET = dict(cv_inc=0.38, cv_spend=0.32, cash400=0.63, lack_both=0.65)

def fit(N=6000, seed=1, rounds=4, **kw):
    """Coordinate bisection: k→cv_inc, sig_c→cv_spend, b_med→cash400, b_sg→lack_both."""
    p = dict(k=1.0, sig_c=0.15, b_med_wk=4.0, b_sg=1.2)
    spec = [('k', 'cv_inc', 0.0, 4.0, +1), ('sig_c', 'cv_spend', 0.0, 0.8, +1),
            ('b_med_wk', 'cash400', 0.05, 60.0, +1), ('b_sg', 'lack_both', 0.1, 3.5, +1)]
    for rd in range(rounds):
        for name, tgt, lo, hi, sgn in spec:
            a, b = lo, hi
            for _ in range(12):
                mid = (a + b) / 2 if name != 'b_med_wk' else np.sqrt(a * b)
                p[name] = mid
                v = measure(simulate(N, seed, **p, **kw))[tgt]
                # cv rises with k/sig_c, cash400 rises with b_med; lack_both: larger spread -> ? decide by sign test
                inc_dir = 1
                if name == 'b_sg':
                    inc_dir = _dir_bsg
                if (v - TARGET[tgt]) * inc_dir < 0: a = mid
                else: b = mid
            p[name] = (a + b) / 2 if name != 'b_med_wk' else np.sqrt(a * b)
    return p

_dir_bsg = 1   # set by probe
def probe_bsg(N=4000, **kw):
    global _dir_bsg
    base = dict(k=1.0, sig_c=0.15, b_med_wk=4.0)
    lo = measure(simulate(N, 1, b_sg=0.4, **base, **kw))['lack_both']
    hi = measure(simulate(N, 1, b_sg=2.5, **base, **kw))['lack_both']
    _dir_bsg = 1 if hi > lo else -1
    return lo, hi
