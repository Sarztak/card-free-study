"""Layer 2 v2: same lives as layer 1, with cards, no app. Spec: plan doc section 9.3."""
import numpy as np, json
from scipy.stats import norm
from layer1c import simulate as life, WARM, T, _prior_median

def world_sw(w):
    if w == 'stress': return {**json.load(open('fit3_rough.json'))['sw'], 'swing': 1.5}
    return json.load(open({'calm': 'fit3_calm.json', 'middle': 'fit3_middle.json', 'rough': 'fit3_rough.json'}[w]))['sw']

SHARE_DEBT = 0.45; DEBT_MED, DEBT_SG = 3100.0, 1.38
NCARD_P = [0.30, 0.30, 0.20, 0.12, 0.05, 0.03]; K = 6
APR_MEAN, APR_SD = 0.24, 0.04
FEE1, FEE2, PEN, PAY_LATE = 30.0, 41.0, 0.2999, 0.3
F_A, F_B = 0.19, 0.30          # 30 Keys & Wang
CARD_SHARE = 0.34              # 31 DCPC 2025

def run(N, seed, world, b_med_wk, b_sg, s=0.10, p_l=0.10, rho=0.3, phi=0.30, to_card=0.40, card_share=CARD_SHARE,
        debt_scaled=False, util_med=0.5, e_in=0.02, x_f=0.2, x_s=0.02, pi_f=0.5, fr_mu=0.09, fr_k=4.0, min_priority=0.0, block_late=True, p_forget=0.0, app=0, over=0.0, adhere=1.0, buf_k=1.0, v2=False, ask=False, quit_a=0.0, quit_tau=20.8, quit_k=0.0, ret=0.0, pre_share=0.0, arrears=False, bill_fee=35.0, p_cut=0.0, **lifekw):
    L = life(N, seed, world, world_sw(world), p_l, b_med_wk, b_sg, s=s, **lifekw)
    rng = np.random.default_rng([seed, 777]); ar = np.arange(N)
    Y, inc, fixed, want, z, R, Bstar, refund = (L[k] for k in ('Y', 'inc', 'fixed', 'want', 'z', 'R', 'Bstar', 'refund'))
    lam, maxcut, sig_c = L['lam'], L['maxcut'], L['sig_c']
    zr = (np.argsort(np.argsort(-Bstar / Y)) + 0.5) / N
    latent = rho * norm.ppf(zr) + np.sqrt(1 - rho ** 2) * rng.standard_normal(N)
    debt0 = latent >= np.quantile(latent, 1 - SHARE_DEBT)
    D = DEBT_MED * np.exp(DEBT_SG * rng.standard_normal(N)) * ((Y / 6340.0) if debt_scaled else 1)
    nc = rng.choice(np.arange(1, K + 1), N, p=NCARD_P)
    w = rng.gamma(1.5, 1, (N, K)) * (np.arange(K)[None, :] < nc[:, None]); w /= w.sum(1, keepdims=True)
    apr = np.clip(rng.normal(APR_MEAN, APR_SD, (N, K)), 0.12, 0.32)
    util = np.clip(util_med * np.exp(0.4 * rng.standard_normal((N, K))), 0.05, 0.98)
    lim = D[:, None] * w / util; has = w > 0
    bal = np.where(debt0[:, None], D[:, None] * w, 0.0)
    fr = rng.beta(fr_mu * fr_k, (1 - fr_mu) * fr_k, N)          # share of balance paid while revolving
    xr = np.where(rng.random(N) < pi_f, x_f, x_s)                 # speed of returning to paying in full
    rev = debt0.copy()                                            # mode: revolving or paying in full
    past = np.zeros((N, K)); lr = np.zeros((N, K)); pen = np.zeros((N, K), bool); ontime = np.zeros((N, K))
    B = Bstar.copy(); pend = np.zeros(N); Rp = np.maximum(R, 0); chargedoff = np.zeros(N); prev_new = np.zeros(N)
    carry_prev = bal > 0.005                                       # card carried a balance into this cycle
    rng3 = np.random.default_rng([seed, 555])                       # own stream for limit cuts (same across strategies)
    last0 = np.where(debt0, -10 ** 6, -1)
    keys = ('cash', 'spend', 'unpaid', 'carried', 'age', 'n_stmt', 'n_full', 'n_min', 'n_pd', 'bal_pd', 'bal_all',
            'interest', 'fees', 'marks', 'paid', 'newcharge', 'n_l1', 'n_l2', 'billfee', 'co_n', 'plan_amt', 'debit')
    rec = {k: np.zeros((N, T)) for k in keys}
    rng2 = np.random.default_rng([seed, 999])                     # separate stream: app adherence (lives/behaviour draws unchanged)
    S_app = s * Y * (1 + over)                                    # amount the person tells the app
    A = np.zeros(N)                                               # unpaid other bills carried (arrears test)
    follow = debt0.copy(); m_in = np.zeros(N); failed = np.zeros(N, bool); fol_rec = np.zeros(T)

    def app_split(pay_total, due, stmt, rate_now):
        """Highest rate first (ties: smaller balance). Short months: cover the smallest minimums first."""
        tot_due = due.sum(1); full_min = pay_total >= tot_due - 1e-9
        key = np.where(stmt > 0.005, -rate_now * 1e6 + stmt * 1e-3, 1e12)
        order = np.argsort(key, axis=1)
        pay = np.where(full_min[:, None], due, 0.0); left = np.where(full_min, pay_total - tot_due, 0.0)
        for j in range(K):
            k = order[:, j]; x = np.minimum(left, stmt[ar, k] - pay[ar, k]); x = np.maximum(x, 0)
            pay[ar, k] += x; left -= x
        dkey = np.where(due > 0, due - (lr * 1e7 if v2 else 0), 1e12); dord = np.argsort(dkey, axis=1); lft = np.where(full_min, 0.0, pay_total)
        ps = np.zeros_like(due)
        for j in range(K):
            k = dord[:, j]; d = due[ar, k]; x = np.where((d > 0) & (d <= lft), d, 0.0); ps[ar, k] = x; lft -= x
        return np.where(full_min[:, None], pay, ps)

    def put_on_cards(amount, bal):
        """Charge `amount` across cards with room, most room first. Returns (charged per household, charge matrix)."""
        room = np.maximum(lim - bal, 0) * has * (~(block_late & (past > 0))); ch = np.zeros((N, K)); done = np.zeros(N)
        order = np.argsort(-room, axis=1)
        for j in range(K):
            k = order[:, j]; x = np.maximum(np.minimum(room[ar, k], amount - done), 0)
            ch[ar, k] += x; done += x
        return done, ch

    for t in range(T):
        # statement
        mins = np.where(bal > 0.005, np.minimum(np.maximum(25.0, bal * np.where(pen, PEN, apr) / 12 + 0.01 * bal), bal), 0.0)
        due = np.minimum(mins + past, bal); stmt = bal.copy()
        B0 = B.copy()                                                  # cash at the start of the month (known)
        plan_bill = np.minimum(np.maximum(prev_new + S_app, due.sum(1)), stmt.sum(1))   # the app's own planned payment
        # life
        owed = np.where(rev, due.sum(1), stmt.sum(1))                   # cash already committed to this month's card bill
        adj = np.maximum(lam * (B - owed - Bstar), -maxcut * Rp)
        reg = np.maximum(Rp * (1 + sig_c * z[:, t]) + adj, 0)
        c = reg + fixed[:, t]
        bfee = np.where(A > 0.005, bill_fee, 0.0) if arrears else np.zeros(N)
        if arrears: c = c + A + bfee
        if app and quit_a > 0:   # giving up: hazard falls with time in plan; higher after a month the plan couldn't be paid
            h = quit_a * np.exp(-m_in / quit_tau) * np.where(failed, 1 + quit_k, 1.0)
            q = follow & (rng2.random(N) < h); follow = follow & ~q
            back = debt0 & ~follow & ~q & (rng2.random(N) < ret); follow = follow | back
            m_in = np.where(q | back, 0, m_in + follow)
        use_app = debt0 & follow & (rng2.random(N) < adhere) if app else np.zeros(N, bool)
        fol_rec[t] = follow[debt0].mean()
        cs_now = np.where(use_app & (app == 5) & (bal.sum(1) > 0.005), 0.0, card_share)
        if app == 6:   # debit only when cash comfortably covers the month: spending, the card bill and the usual cushion
            comfy = (B0 + Y - Rp - plan_bill) >= Bstar      # start-of-month cash, usual income/spending, the app's own plan
            cs_now = np.where(use_app & (bal.sum(1) > 0.005) & comfy, 0.0, card_share)
        rec['debit'][:, t] = use_app & (cs_now == 0)                      # app user switched everyday spending to debit
        ev_amt, ev_ch = put_on_cards(cs_now * reg, bal)                   # everyday card use (31)
        B = B + inc[:, t] - (c - ev_amt)
        short = np.maximum(-B, 0); B = np.maximum(B, 0)
        sh_amt, sh_ch = put_on_cards(short * to_card, bal + ev_ch)       # shortfall on a card (28)
        unpaid = short - sh_amt
        # payment: own share f of the statement balance; at least the minimum; at most cash (30)
        pre = np.minimum(pre_share * s * Y, B); B = B - pre
        tot_due = due.sum(1); tot_bal = stmt.sum(1)
        gapm = np.maximum(tot_due - B, 0) * min_priority                  # cover card minimums by letting other bills slide
        B = B + gapm; unpaid = unpaid + gapm
        rev = rev | (~rev & (rng.random(N) < e_in))                        # start revolving
        try_ret = rev & (rng.random(N) < xr)                                # decides to pay it off
        rev = rev & ~try_ret
        target = np.where(rev, np.maximum(fr * tot_bal + phi * refund[:, t] * (tot_bal > 0), tot_due), tot_bal)
        avail = B
        pay_total = np.minimum(np.minimum(target, avail), tot_bal)
        full_min = pay_total >= tot_due - 1e-9
        extra = np.where(full_min, pay_total - tot_due, 0.0)
        rem = stmt - due
        pay_f = due + extra[:, None] * rem / np.maximum(rem.sum(1), 1e-9)[:, None]   # balance-matching on what's left (25)
        pay_f = np.minimum(pay_f, stmt)
        perm = np.argsort(rng.random((N, K)), axis=1); left = pay_total.copy(); pay_s = np.zeros((N, K))
        for j in range(K):
            k = perm[:, j]; d = due[ar, k]; x = np.where(d <= left, d, 0.0); pay_s[ar, k] = x; left -= x
        pay = np.where(full_min[:, None], pay_f, pay_s)
        if app:
            rate_now = np.where(pen, PEN, apr)
            if app == 1:
                amt = pay_total                                              # same amount as without the app
            else:
                # the plan is set from start-of-month information only; on the day, payment is limited by the cash there
                tgt = plan_bill                                                    # new purchases + stated amount toward old debt
                exp_cash = B0 + Y - Rp                                             # expected cash on payment day
                plan = tgt
                if ask:   # monthly confirm-or-change: raise to what's expected to be clearly spare (above the usual cushion)
                    plan = np.maximum(plan, np.minimum(prev_new + np.maximum(S_app, exp_cash - Bstar), tot_bal))
                if app == 3:   # keep a buffer of buf_k months of minimums before paying above the minimums
                    plan = np.minimum(plan, np.maximum(exp_cash - buf_k * tot_due, tot_due))
                rec['plan_amt'][:, t] = np.where(use_app, plan, 0.0)
                cap = B if app != 3 else np.maximum(B - buf_k * tot_due, np.minimum(tot_due, B))
                amt = np.minimum(np.maximum(plan, pay_total) if v2 else plan, cap)   # v2: never below the person's own habit
                failed = use_app & ((np.maximum(plan, pay_total) if v2 else plan) > cap + 1.0)
            pay_app = app_split(amt, due, stmt, rate_now)
            pay = np.where(use_app[:, None], pay_app, pay)
        forgot = (due > 0) & (rng.random((N, K)) < p_forget)                 # missed for non-money reasons
        pay = np.where(forgot, 0.0, pay)
        B = B - pay.sum(1)
        # spare money: first covers net paydown of the cards; the rest leaves the account (layer 1 set-aside, #17)
        net_pay = np.maximum(pay.sum(1) - prev_new, 0)
        out = np.minimum(np.maximum(s * Y - net_pay - pre, 0), B); B = B - out
        # mechanics
        act = stmt > 0.005
        late = act & (pay + 1e-6 < due)
        fees = np.where(late, np.where(lr > 0, FEE2, FEE1), 0.0)
        lr = np.where(late, lr + 1, np.where(act, 0, lr)); ontime = np.where(late, 0, np.where(act, ontime + 1, ontime))
        rate = np.where(pen, PEN, apr) / 12                                # rate in force this cycle
        pen = np.where(late & (lr >= 2), True, pen); pen = np.where(pen & (ontime >= 6), False, pen)
        past = np.where(late, due - pay, 0.0)
        cleared = act & (pay >= stmt - 0.005)
        intr = np.where(act & (~cleared | carry_prev), np.maximum(stmt - PAY_LATE * pay, 0) * rate, 0.0)
        bal = np.where(cleared, 0.0, np.where(act, stmt - pay + intr + fees, stmt)); past = np.where(cleared, 0.0, past)
        co = has & (lr >= 6)
        rec['co_n'][:, t] = co.sum(1)
        chargedoff += (bal * co).sum(1); bal = np.where(co, 0.0, bal); past = np.where(co, 0.0, past)
        lr = np.where(co, 0, lr); has = has & ~co; lim = np.where(co, 0.0, lim)
        if p_cut > 0:
            cut = has & (rng3.random((N, K)) < p_cut); lim = np.where(cut, np.minimum(lim, bal), lim)
        carried = bal.sum(1); carry_prev = bal > 0.005
        # this month's charges land on next statement; charges on a card charged off this month are paid from cash instead
        lost = ((ev_ch + sh_ch) * co).sum(1)
        B = B - lost; extra_short = np.maximum(-B, 0); B = np.maximum(B, 0); unpaid = unpaid + extra_short
        bal = bal + (ev_ch + sh_ch) * has
        # lumpy purchase: cash if it allows, else a card with room, else wait (29)
        pend = np.where(pend > 0, pend, want[:, t])
        cash_ok = (pend > 0) & (B - pend >= 0.5 * Bstar); B = B - cash_ok * pend
        room = np.maximum(lim - bal, 0) * has * (~(block_late & (past > 0))); kmax = room.argmax(1)
        card_ok = (pend > 0) & ~cash_ok & (room[ar, kmax] >= pend)
        bal[ar, kmax] += card_ok * pend
        lump = (cash_ok | card_ok) * pend; pend = np.where(cash_ok | card_ok, 0.0, pend)
        last0 = np.where(carried <= 0.005, t, last0)
        if arrears: A = unpaid.copy()
        rec['billfee'][:, t] = bfee
        rec['cash'][:, t] = B; rec['spend'][:, t] = c - unpaid + lump; rec['unpaid'][:, t] = unpaid
        rec['carried'][:, t] = carried; rec['age'][:, t] = np.where(carried > 0.005, t - last0, -1)
        rec['n_stmt'][:, t] = act.sum(1); rec['n_full'][:, t] = cleared.sum(1)
        rec['n_min'][:, t] = (act & ~cleared & (np.abs(pay - due) < 0.01)).sum(1)
        rec['n_l1'][:, t] = (lr == 1).sum(1); rec['n_l2'][:, t] = (lr == 2).sum(1)
        rec['n_pd'][:, t] = (past > 0).sum(1); rec['bal_pd'][:, t] = (bal * (past > 0)).sum(1); rec['bal_all'][:, t] = bal.sum(1)
        rec['interest'][:, t] = intr.sum(1); rec['fees'][:, t] = fees.sum(1); rec['marks'][:, t] = late.sum(1)
        rec['paid'][:, t] = pay.sum(1); rec['newcharge'][:, t] = (ev_amt + sh_amt - lost + lump * card_ok); prev_new = rec['newcharge'][:, t]
    rec.update(iw=(np.where(debt0[:, None], D[:, None] * w, 0) * apr).sum(1) / np.maximum((np.where(debt0[:, None], D[:, None] * w, 0)).sum(1), 1e-9), S_app=S_app, fol=fol_rec, Y=Y, inc=inc, s=s, fr=fr, debt0=debt0, D0=D * debt0, nc=nc, chargedoff=chargedoff, poor=L['poor'])
    return rec

def measure(r):
    W = slice(WARM, None); N = len(r['Y']); d0 = r['debt0']
    I = r['inc'][:, W]; S = r['spend'][:, W]; cash = r['cash']
    mi = _prior_median(r['inc']); ms = _prior_median(r['spend'])
    dip = I < 0.75 * mi; sspk = S > 1.25 * ms
    base = np.median(I, axis=1); buf = np.median(cash[:, W], axis=1) / base
    with np.errstate(all='ignore'):
        dmed = np.nanmedian(np.where(dip, (mi - I) / base[:, None], np.nan), axis=1)
        smed = np.nanmedian(np.where(sspk, (S - ms) / base[:, None], np.nan), axis=1)
    hd, hs = ~np.isnan(dmed), ~np.isnan(smed); hb = hd & hs
    ages = r['age'][:, 96:]; a = ages[ages >= 0]
    car = r['carried']
    co_cum = np.cumsum(r['co_n'], axis=1) > 0                       # a card has been charged off by this month
    clear = (car <= 0.005) & ~co_cum                                 # card-free only if reached without a charge-off
    cm = np.where(clear[d0].any(1), clear[d0].argmax(1) + 1, np.nan)
    gap_share = (r['paid'][d0][:, 1:] - r['newcharge'][d0][:, :-1]).sum(1) / (r['s'] * r['Y'][d0] * T)   # net paydown vs spare money
    return dict(
        revolving=(car[:, W] > 0.005).mean(), rev_by_year=[round(float((car[:, 12 * y:12 * y + 12] > 0.005).mean()), 3) for y in range(0, 11, 2)],
        full=r['n_full'][:, W].sum() / r['n_stmt'][:, W].sum(), minonly=r['n_min'][:, W].sum() / r['n_stmt'][:, W].sum(),
        roll=r['n_l2'][:, WARM + 1:].sum() / max(r['n_l1'][:, WARM:-1].sum(), 1),
        dpd_acct=r['n_pd'][:, W].sum() / (r['nc'].sum() * (T - WARM)), dpd_bal=r['bal_pd'][:, W].sum() / r['bal_all'][:, W].sum(),
        age12=(a >= 12).mean(), age36=(a >= 36).mean(), age60=(a >= 60).mean(),
        lack_dip=(buf[hd] < dmed[hd]).mean(), lack_spk=(buf[hs] < smed[hs]).mean(), lack_both=(buf[hb] < (dmed + smed)[hb]).mean(),
        both=(dip & sspk).mean(), cash400=(cash[:, W] >= 400).mean(), sspike=sspk.mean(),
        unpaid_yr=(r['unpaid'][:, W].reshape(N, -1, 12).max(2) > 0).mean(),
        # baseline: debt holders at month 0
        b_cleared=np.isfinite(cm).mean(), b_clear_med=float(np.nanmedian(cm)) if np.isfinite(cm).any() else np.nan,
        b_debtfree_end=clear[d0][:, -1].mean(),
        b_interest=np.median(r['interest'][d0].sum(1)), b_interest_mean=r['interest'][d0].sum(1).mean(),
        b_fees=r['fees'][d0].sum(1).mean(), b_marks=r['marks'][d0].sum(1).mean(), b_chargedoff=(r['chargedoff'][d0] > 0).mean(),
        b_gap=np.median(gap_share),
        b_billfees=r['billfee'][d0].sum(1).mean(),
        b_total_med=np.median(r['interest'][d0].sum(1) + r['fees'][d0].sum(1) + r['billfee'][d0].sum(1)),
        b_total_mean=(r['interest'][d0].sum(1) + r['fees'][d0].sum(1) + r['billfee'][d0].sum(1)).mean(),
        fol12=float(r['fol'][12]), fol24=float(r['fol'][24]), fol60=float(r['fol'][60]),
        b_unpaid_mo=(r['unpaid'][d0][:, WARM:] > 0).mean(),
    )
