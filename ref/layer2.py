"""Layer 2: the same lives (layer 1) with credit cards, no app. Spec: plan doc, layer 2 (parameters 18–29)."""
import numpy as np, json
from layer1c import simulate as life, WARM, T, WEEKS, _prior_median

WORLD_SW = {'calm': 'fit3_calm.json', 'middle': 'fit3_middle.json', 'rough': 'fit3_rough.json'}
def world_sw(w):
    return json.load(open(WORLD_SW[w]))['sw']

SHARE_DEBT = 0.45                       # 18 SCF 2025
DEBT_MED, DEBT_SG = 3100.0, 1.38        # 20 SCF 2025: median 3,100, mean 8,000
NCARD_P = [0.30, 0.30, 0.20, 0.12, 0.05, 0.03]   # 21 assumed
APR_MEAN, APR_SD = 0.24, 0.04           # 22 Philly Fed Q1 2026; spread assumed
UTIL_MED, UTIL_SG = 0.50, 0.4           # 23 assumed
FEE1, FEE2, PEN, PAY_LATE = 30.0, 41.0, 0.2999, 0.3   # 24
K = 6

def run(N, seed, world, p_l, b_med_wk, b_sg, minpay=0.0, q_mu=0.5, q_k=2.0, s=0.10, rho=0.3, phi=0.30, to_card=0.40,
        debt_scaled=False, util_med=UTIL_MED, **lifekw):
    L = life(N, seed, world, world_sw(world), p_l, b_med_wk, b_sg, s=s, **lifekw)
    rng = np.random.default_rng(seed + 777)
    Y, inc, fixed, want, z, R, Bstar, refund = (L[k] for k in ('Y', 'inc', 'fixed', 'want', 'z', 'R', 'Bstar', 'refund'))
    lam, maxcut, sig_c = L['lam'], L['maxcut'], L['sig_c']
    # who carries debt (19): weighted toward small cushions
    zr = (np.argsort(np.argsort(-Bstar / Y)) + 0.5) / N
    from scipy.stats import norm
    latent = rho * norm.ppf(zr) + np.sqrt(1 - rho ** 2) * rng.standard_normal(N)
    debt = latent >= np.quantile(latent, 1 - SHARE_DEBT)
    # cards (everyone has cards; non-debt households start at zero)
    D = DEBT_MED * np.exp(DEBT_SG * rng.standard_normal(N))
    if debt_scaled: D = D * Y / 6340.0
    nc = rng.choice(np.arange(1, K + 1), N, p=NCARD_P)
    w = rng.gamma(1.5, 1, (N, K)) * (np.arange(K)[None, :] < nc[:, None])
    w /= w.sum(1, keepdims=True)
    bal0 = D[:, None] * w
    apr = np.clip(rng.normal(APR_MEAN, APR_SD, (N, K)), 0.12, 0.32)
    util = np.clip(util_med * np.exp(UTIL_SG * rng.standard_normal((N, K))), 0.05, 0.98)
    lim = np.where(w > 0, bal0 / util, 0.0)
    bal = np.where(debt[:, None], bal0, 0.0)
    has = w > 0
    minp = debt & (rng.random(N) < minpay)                 # 26 minimum payers (dropped: minpay = 0)
    q = rng.beta(q_mu * q_k, (1 - q_mu) * q_k, N)          # share of spare money actually put toward cards; rest is spent
    last0 = np.where(debt, -10 ** 6, -1)                   # month debt was last zero (debt at month 0: unknown age, old)
    ages = np.full((N, T), -1.0)
    past = np.zeros((N, K)); lr = np.zeros((N, K)); pen = np.zeros((N, K), bool); ontime = np.zeros((N, K))
    B = Bstar.copy(); pend = np.zeros(N); Rp = np.maximum(R, 0); chargedoff = np.zeros(N)
    rec = {k: np.zeros((N, T)) for k in ('cash', 'spend', 'unpaid', 'debt', 'pastdue_n', 'pastdue_bal', 'minonly', 'withdue',
                                          'interest', 'fees', 'marks', 'charged')}
    for t in range(T):
        # statement: minimum and amount due
        i_est = bal * apr / 12
        mins = np.where(bal > 0.005, np.minimum(np.maximum(25.0, i_est + 0.01 * bal), bal), 0.0)
        due = np.minimum(mins + past, bal)
        # life
        adj = np.maximum(lam * (B - Bstar), -maxcut * Rp)
        c = np.maximum(Rp * (1 + sig_c * z[:, t]) + adj, 0) + fixed[:, t] + (1 - q) * s * Y
        B = B + inc[:, t] - c
        short = np.maximum(-B, 0); B = np.maximum(B, 0)
        # shortfall: part goes on cards with room (most room first), the rest unpaid (28)
        want_c = short * to_card; charged = np.zeros(N)
        room = np.maximum(lim - bal, 0) * has
        order = np.argsort(-room, axis=1)
        for j in range(K):
            k = order[:, j]; r = room[np.arange(N), k]
            x = np.minimum(r, want_c - charged); x = np.maximum(x, 0)
            bal[np.arange(N), k] += x; charged += x
        unpaid = short - charged
        # payment (no app)
        tot_due = due.sum(1)
        budget = np.where(minp, 0.0, q * s * Y + phi * refund[:, t])
        pay_total = np.minimum(np.maximum(budget, tot_due), B)              # at least the minimums if cash allows
        pay = np.zeros((N, K))
        full_min = pay_total >= tot_due - 1e-9
        # enough for minimums: minimums + extra split by balance (25)
        extra = np.where(full_min, pay_total - tot_due, 0.0)
        sb = np.maximum(bal.sum(1), 1e-9)
        pay_f = due + extra[:, None] * bal / sb[:, None]
        over = np.maximum(pay_f - bal, 0).sum(1); pay_f = np.minimum(pay_f, bal)
        # not enough: cover minimums in random order until money runs out
        perm = np.argsort(rng.random((N, K)), axis=1); left = pay_total.copy(); pay_s = np.zeros((N, K))
        for j in range(K):
            k = perm[:, j]; d = due[np.arange(N), k]
            x = np.where(d <= left, d, 0.0); pay_s[np.arange(N), k] = x; left -= x
        pay = np.where(full_min[:, None], pay_f, pay_s)
        paid = pay.sum(1); B = B - paid
        # card mechanics
        act = bal > 0.005
        late = act & (pay + 1e-6 < due)
        fees = np.where(late, np.where(lr > 0, FEE2, FEE1), 0.0)
        lr = np.where(late, lr + 1, np.where(act, 0, lr)); ontime = np.where(late, 0, np.where(act, ontime + 1, ontime))
        pen = np.where(late & (lr >= 2), True, pen); pen = np.where(pen & (ontime >= 6), False, pen)
        past = np.where(late, due - pay, 0.0)
        rate = np.where(pen, PEN, apr) / 12
        intr = np.where(act, np.maximum(bal - PAY_LATE * pay, 0) * rate, 0.0)
        cleared = act & (pay >= bal - 0.005)
        bal = np.where(cleared, 0.0, np.where(act, bal - pay + intr + fees, bal))
        past = np.where(cleared, 0.0, past)
        # charge-off after 6 missed payments in a row (180 days past due): the card is closed, the debt leaves the cards
        co = has & (lr >= 6)
        chargedoff += (bal * co).sum(1); bal = np.where(co, 0.0, bal); past = np.where(co, 0.0, past)
        lr = np.where(co, 0, lr); has = has & ~co; lim = np.where(co, 0.0, lim)
        # lumpy purchase: cash if it allows, otherwise card with room (29), otherwise it waits
        pend = np.where(pend > 0, pend, want[:, t])
        cash_ok = (pend > 0) & (B - pend >= 0.5 * Bstar)
        B = B - cash_ok * pend
        room = np.maximum(lim - bal, 0) * has
        kmax = room.argmax(1); rmax = room[np.arange(N), kmax]
        card_ok = (pend > 0) & ~cash_ok & (rmax >= pend)
        bal[np.arange(N), kmax] += card_ok * pend
        lump = (cash_ok | card_ok) * pend
        pend = np.where(cash_ok | card_ok, 0.0, pend)
        tot = bal.sum(1); last0 = np.where(tot <= 0.005, t, last0); ages[:, t] = np.where(tot > 0.005, t - last0, -1)
        rec['cash'][:, t] = B; rec['spend'][:, t] = c - unpaid + lump; rec['unpaid'][:, t] = unpaid
        rec['debt'][:, t] = bal.sum(1); rec['pastdue_n'][:, t] = (past > 0).sum(1)
        rec['pastdue_bal'][:, t] = (bal * (past > 0)).sum(1)
        rec['minonly'][:, t] = (act & (np.abs(pay - due) < 0.01) & (due < bal - 0.01)).sum(1)
        rec['withdue'][:, t] = (act & (due > 0)).sum(1)
        rec['interest'][:, t] = intr.sum(1); rec['fees'][:, t] = fees.sum(1); rec['marks'][:, t] = late.sum(1)
        rec['charged'][:, t] = charged + card_ok * pend
    rec.update(ages=ages, q=q, chargedoff=chargedoff, Y=Y, inc=inc, debt0=debt, D0=bal0.sum(1) * debt, ncards=nc, minp=minp, poor=L['poor'], Bstar=Bstar)
    return rec

def measure(r):
    W = slice(WARM, None); N = len(r['Y'])
    inc = r['inc']; sp = r['spend']; cash = r['cash']
    I = inc[:, W]; S = sp[:, W]
    mi = _prior_median(inc); ms = _prior_median(sp)
    dip = I < 0.75 * mi; sspk = S > 1.25 * ms
    base = np.median(I, axis=1); buf = np.median(cash[:, W], axis=1) / base
    with np.errstate(all='ignore'):
        dmed = np.nanmedian(np.where(dip, (mi - I) / base[:, None], np.nan), axis=1)
        smed = np.nanmedian(np.where(sspk, (S - ms) / base[:, None], np.nan), axis=1)
    hd, hs = ~np.isnan(dmed), ~np.isnan(smed); hb = hd & hs
    Sy = S.reshape(N, -1, 12)
    d0 = r['debt0']
    # debt holders at month 0 (the app's people); time measured from month 0 = index 0 (no warm-up for cards)
    debt = r['debt']
    clear_m = np.where((debt[d0] <= 0.005).any(1), (debt[d0] <= 0.005).argmax(1) + 1, np.nan)
    still = lambda m: (debt[d0][:, m - 1] > 0.005).mean()
    ncards_all = r['ncards'].sum()
    return dict(
        sspike=sspk.mean(), d_sspk=(Sy > 1.25 * Sy.mean(2, keepdims=True)).sum(2).mean(), both=(dip & sspk).mean(),
        cash400=(cash[:, W] >= 400).mean(),
        lack_dip=(buf[hd] < dmed[hd]).mean(), lack_spk=(buf[hs] < smed[hs]).mean(),
        lack_both=(buf[hb] < (dmed + smed)[hb]).mean(),
        minonly=r['minonly'][:, W].sum() / max(r['withdue'][:, W].sum(), 1),
        dpd_acct=r['pastdue_n'][:, W].sum() / (ncards_all * (T - WARM)),
        dpd_bal=r['pastdue_bal'][:, W].sum() / max(r['debt'][:, W].sum(), 1),
        revolving=(debt[:, W] > 0.005).mean(),
        still12=still(12), still36=still(36), still60=still(60), still120=still(T),
        cleared=np.isfinite(clear_m).mean(), clear_med=np.nanmedian(clear_m) if np.isfinite(clear_m).any() else np.nan,
        interest=r['interest'][d0].sum(1).mean(), fees=r['fees'][d0].sum(1).mean(),
        marks_pm=r['marks'][d0].sum() / max((debt[d0] > 0.005).sum(), 1),
        unpaid_yr=(r['unpaid'][:, W].reshape(N, -1, 12).max(2) > 0).mean(),
        rev_late=(debt[:, 60:] > 0.005).mean(),
        age12=(r['ages'][:, 96:][r['ages'][:, 96:] >= 0] >= 12).mean(),
        age36=(r['ages'][:, 96:][r['ages'][:, 96:] >= 0] >= 36).mean(),
        age60=(r['ages'][:, 96:][r['ages'][:, 96:] >= 0] >= 60).mean(),
        chargedoff_share=(r['chargedoff'][d0] > 0).mean(),
        debt_end_vs_start=np.median(debt[d0][:, -1] / np.maximum(r['D0'][d0], 1)),
    )
