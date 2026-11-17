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
CARD_SHARE = None              # 31: None = behaviour model below; a number = old uniform share (tests)
CS_FULL, CS_REV, CS_SG = 0.50, 0.12, 0.5   # 31b Atlanta Fed: full payers ~half of payment value on cards, revolvers < 20%; spread assumed
PREF_W = np.array([0.5, 0.3, 0.2, 0.1, 0.05, 0.05])   # 32 PYMNTS 2025: $2,000 / $1,200 / $900 on 1st/2nd/3rd card
KAPPA_ROOM = 0.011             # 33 Gross & Souleles: ~13% of new room becomes debt within a year (~1.1%/month of unused room)
P_APPLY, P_APPROVE, P_APPROVE_LATE = 0.022, 0.80, 0.40   # 34 SHED 2025: 23%/yr apply; SCE rejection 13-22%; after lates assumed
P_CLOSE = 0.012               # 39 closing an idle card (zero balance, not the only card), per month; set so open cards stay level (assumed; tested 0-0.03)
CARRY_FOUND = 0.70             # 41 share of money found for a card minimum that is owed next month (SHED 2025 $400: family 10, bank loan 3, payday 2 owed vs sell 7); tested 0.5-1
REC_SHARE, COLL_MONTHS = 0.30, 24   # 42 share of a charged-off balance later paid to collectors (Capital One Q2 2022: recoveries 33% of gross card charge-offs), spread over 24 months (assumed); tested 0.15-0.5
P_APPROVE_CO, CO_YEARS = 0.15, 7    # 43 approval odds for a new card for 7 years after a charge-off (stays on the report 7 years; odds assumed)
P_LIM_UP, LIM_UP = 0.012, 0.25      # 44 credit line increases: 3.2-4.0% of accounts a quarter (FRED RCCCBPCTCLINC, large banks); size +25% assumed, tested 0.1-0.5
FR_KM = 20.0                   # 35 month-to-month variation of the share paid around the person's own (assumed; 10 = stress)

def run(N, seed, world, b_med_wk, b_sg, s=0.10, p_l=0.10, rho=0.3, phi=0.30, to_card=0.40, card_share=CARD_SHARE,
        debt_scaled=False, util_med=0.5, e_in=0.02, x_f=0.2, x_s=0.02, pi_f=0.5, fr_mu=0.09, fr_k=4.0, min_priority=0.0, block_late=True, p_forget=0.0, app=0, over=0.0, adhere=1.0, buf_k=1.0, v2=False, ask=False, quit_a=0.0, quit_tau=20.8, quit_k=0.0, ret=0.0, pre_share=0.0, arrears=True, bill_fee=35.0, p_cut=0.0, cs_scale=1.0, room_spend=True, new_cards=True, fr_month=True, streak=0.0, partial=0.0, reward=0.0, consolidate_at=None, cover_q=None, fr_km=FR_KM, p_close=P_CLOSE, room_warn=0.0, carry_found=CARRY_FOUND, rec_share=REC_SHARE, lim_up=LIM_UP, **lifekw):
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
    rng4 = np.random.default_rng([seed, 444])                     # own stream: new card behaviours (added Nov 17)
    cf = np.exp(CS_SG * rng4.standard_normal(N) - CS_SG ** 2 / 2)  # 31b person's own card-use intensity
    pref = np.where(w > 0, rng4.random((N, K)), 9.0 + np.arange(K)[None, :])   # 32 favourite-card ranking (lower = preferred)
    last_late = np.full(N, -100); reward_left = np.zeros(N); loan_left = np.zeros(N); loan_pay = np.zeros(N); consol = np.zeros(N, bool)
    rng5 = np.random.default_rng([seed, 333])                     # own stream: app streaks / partial following
    rng6 = np.random.default_rng([seed, 222])                     # own stream: finding the money for a card minimum (37)
    rng7 = np.random.default_rng([seed, 111])                     # own stream: closing idle cards (39)
    rng8 = np.random.default_rng([seed, 888])                     # own stream: credit line increases (44)
    coll_left = np.zeros(N); coll_pay = np.zeros(N); collected = np.zeros(N); last_co = np.full(N, -1000)
    followed_last = np.ones(N, bool)
    past = np.zeros((N, K)); lr = np.zeros((N, K)); pen = np.zeros((N, K), bool); ontime = np.zeros((N, K))
    B = Bstar.copy(); pend = np.zeros(N); Rp = np.maximum(R, 0); chargedoff = np.zeros(N); prev_new = np.zeros(N)
    carry_prev = bal > 0.005                                       # card carried a balance into this cycle
    rng3 = np.random.default_rng([seed, 555])                       # own stream for limit cuts (same across strategies)
    last0 = np.where(debt0, -10 ** 6, -1)
    keys = ('cash', 'spend', 'unpaid', 'carried', 'age', 'n_stmt', 'n_full', 'n_min', 'n_pd', 'bal_pd', 'bal_all',
            'interest', 'fees', 'marks', 'paid', 'newcharge', 'n_l1', 'n_l2', 'billfee', 'co_n', 'plan_amt', 'debit', 'n_open', 'util', 'cardspend')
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

    def put_on_cards(amount, bal, spread=True):
        """Charge `amount`: split by favourite-card weights (32), capped by room; the rest spills over in preference order.
        spread=False: one purchase, goes to the most preferred card with room (spills if needed)."""
        room = np.maximum(lim - bal, 0) * has * (~(block_late & (past > 0))); ch = np.zeros((N, K)); done = np.zeros(N)
        order = np.argsort(np.where(has, pref, 99.0), axis=1)
        if spread:
            wts = np.zeros((N, K))
            for j in range(K): wts[ar, order[:, j]] = PREF_W[j]
            wts = wts * has; wts = wts / np.maximum(wts.sum(1, keepdims=True), 1e-12)
            first = np.minimum(room, amount[:, None] * wts); ch += first; done += first.sum(1)
        for j in range(K):
            k = order[:, j]; x = np.maximum(np.minimum(room[ar, k] - ch[ar, k], amount - done), 0)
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
        cpay = np.minimum(coll_pay, coll_left); coll_left -= cpay; collected += cpay; coll_pay = np.where(coll_left > 0.005, coll_pay, 0.0)
        c = c + cpay                                                       # 42 collection payments on charged-off debt, paid like a bill
        if app and quit_a > 0:   # giving up: hazard falls with time in plan; higher after a month the plan couldn't be paid
            h = quit_a * np.exp(-m_in / quit_tau) * np.where(failed, 1 + quit_k, 1.0)
            q = follow & (rng2.random(N) < h); follow = follow & ~q
            back = debt0 & ~follow & ~q & (rng2.random(N) < ret); follow = follow | back
            m_in = np.where(q | back, 0, m_in + follow)
        if app and streak > 0 and adhere < 1:   # lapses in streaks: P(skip | skipped last month) = streak, same long-run adherence
            p_back = 1 - streak; p_skip = p_back * (1 - adhere) / adhere
            u5 = rng5.random(N); this = np.where(followed_last, u5 >= p_skip, u5 < p_back)
            followed_last = this; use_app = debt0 & follow & this
            rng2.random(N)                                                  # keep rng2 aligned with the no-streak case
        else:
            use_app = debt0 & follow & (rng2.random(N) < adhere) if app else np.zeros(N, bool)
        fol_rec[t] = follow[debt0].mean()
        base_cs = np.full(N, card_share) if card_share is not None else np.minimum(cf * np.where(rev, CS_REV, CS_FULL) * cs_scale, 0.95)
        cs_now = np.where(use_app & (app == 5) & (bal.sum(1) > 0.005), 0.0, base_cs)
        if app == 6:   # debit only when cash comfortably covers the month: spending, the card bill and the usual cushion
            comfy = (B0 + Y - Rp - plan_bill) >= Bstar      # start-of-month cash, usual income/spending, the app's own plan
            cs_now = np.where(use_app & (bal.sum(1) > 0.005) & comfy, 0.0, base_cs)
        rec['debit'][:, t] = use_app & (cs_now == 0)                      # app user switched everyday spending to debit
        extra = np.zeros(N)
        if card_share is None and room_spend:   # 33 room on the cards gets used (revolvers), unless switched to debit
            room0 = (np.maximum(lim - bal, 0) * has * (~(past > 0))).sum(1)
            extra += np.where(rev & (cs_now > 0), KAPPA_ROOM * room0, 0.0)
            if room_warn > 0:   # 40 app strategy: while in debt the app flags spending into card room; the person avoids a share of it (assumed)
                extra = np.where(use_app & (bal.sum(1) > 0.005), extra * (1 - room_warn), extra)
        if reward > 0:                          # stress: extra spending in the 3 months after paying off a card
            r_now = np.minimum(reward_left, np.where(reward_left > 0, reward_left / 3 + 1e-9, 0)); extra += np.where(cs_now > 0, r_now, 0); reward_left -= r_now
        card_base = reg + fixed[:, t] if card_share is None else reg   # 31b: share of ALL spending (bills too), as measured
        ev_amt, ev_ch = put_on_cards(cs_now * card_base + extra, bal)     # everyday card use (31) + extra spending
        B = B + inc[:, t] - (c - (ev_amt - np.minimum(ev_amt, extra))) - loan_pay * (loan_left > 0)   # extra spending is on the card only
        loan_left = np.maximum(loan_left - loan_pay, 0)
        short = np.maximum(-B, 0); B = np.maximum(B, 0)
        sh_amt, sh_ch = put_on_cards(short * to_card, bal + ev_ch, spread=False)   # shortfall on a card (28)
        unpaid = short - sh_amt
        # payment: own share f of the statement balance; at least the minimum; at most cash (30)
        pre = np.minimum(pre_share * s * Y, B); B = B - pre
        tot_due = due.sum(1); tot_bal = stmt.sum(1)
        gap_min = np.maximum(tot_due - B, 0); u6 = rng6.random(N)          # drawn every month: keeps the stream aligned
        if cover_q is None: gapm = gap_min * min_priority                  # old form: a fraction of the shortfall
        else: gapm = np.where(u6 < cover_q, gap_min, 0.0)                  # 37: finds the WHOLE gap with chance q (bills slide, family, selling, small loan; SHED 2025)
        B = B + gapm; unpaid = unpaid + gapm; found = gapm
        rev = rev | (~rev & (rng.random(N) < e_in))                        # start revolving
        try_ret = rev & (rng.random(N) < xr)                                # decides to pay it off
        rev = rev & ~try_ret
        fr_t = rng4.beta(np.maximum(fr * fr_km, 1e-3), np.maximum((1 - fr) * fr_km, 1e-3)) if (fr_month and card_share is None) else fr
        target = np.where(rev, np.maximum(fr_t * tot_bal + phi * refund[:, t] * (tot_bal > 0), tot_due), tot_bal)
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
            if partial > 0 and app != 1:   # stress: some months the person mixes the app's plan with their own habit
                mix = use_app & (rng5.random(N) < partial); half = rng5.random(N) < 0.5
                # (a) the app's amount, split their own way (balance-matching)
                fm = amt >= tot_due - 1e-9; ex = np.where(fm, amt - tot_due, 0.0)
                own_split = np.where(fm[:, None], np.minimum(due + ex[:, None] * rem / np.maximum(rem.sum(1), 1e-9)[:, None], stmt), pay_s)
                # (b) their own amount, split the app's way
                app_split_own = app_split(pay_total, due, stmt, rate_now)
                pay_app = np.where((mix & half)[:, None], own_split, np.where((mix & ~half)[:, None], app_split_own, pay_app))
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
        co_amt = (bal * co).sum(1); chargedoff += co_amt; bal = np.where(co, 0.0, bal); past = np.where(co, 0.0, past)
        coll_left += rec_share * co_amt; coll_pay += rec_share * co_amt / COLL_MONTHS; last_co = np.where(co_amt > 0, t, last_co)
        lr = np.where(co, 0, lr); has = has & ~co; lim = np.where(co, 0.0, lim)
        if p_cut > 0:
            cut = has & (rng3.random((N, K)) < p_cut); lim = np.where(cut, np.minimum(lim, bal), lim)
        if reward > 0: reward_left += reward * ((cleared & carry_prev) * stmt).sum(1)
        last_late = np.where(late.any(1), t, last_late)
        if consolidate_at is not None and t == consolidate_at:   # check C: card debt moved to a 36-month loan outside the cards
            open_lim = (lim * has).sum(1); u_now = bal.sum(1) / np.maximum(open_lim, 1)
            consol = debt0 & (u_now > 0.3) & (bal.sum(1) > 500)
            loan_left = np.where(consol, bal.sum(1) * 1.10, 0.0); loan_pay = loan_left / 36
            bal = np.where(consol[:, None], 0.0, bal); past = np.where(consol[:, None], 0.0, past)
        if new_cards and card_share is None and p_close > 0:   # 39 closing idle cards: zero balance, not past due, never the last card
            idle = has & (bal <= 0.005) & (past <= 0) & ~co & (has.sum(1, keepdims=True) > 1)
            u7 = rng7.random(N); k_c = np.argmax(np.where(idle, pref, -1e9), axis=1)    # the least-preferred idle card (higher pref = less used)
            shut = idle.any(1) & (u7 < p_close * idle.sum(1))
            i_c = np.nonzero(shut)[0]; has[i_c, k_c[i_c]] = False; lim[i_c, k_c[i_c]] = 0.0
        if lim_up > 0:   # 44 issuer raises the limit on cards in good standing (no late in the last 12 months)
            up = has & (past <= 0) & ((t - last_late) > 12)[:, None] & (rng8.random((N, K)) < P_LIM_UP); lim = np.where(up, lim * (1 + lim_up), lim)
        carried = bal.sum(1); carry_prev = bal > 0.005
        # this month's charges land on next statement; charges on a card charged off this month are paid from cash instead
        lost = ((ev_ch + sh_ch) * co).sum(1)
        B = B - lost; extra_short = np.maximum(-B, 0); B = np.maximum(B, 0); unpaid = unpaid + extra_short
        bal = bal + (ev_ch + sh_ch) * has
        if new_cards and card_share is None:   # 34 opening new cards
            free = ~has & (lim == 0) & (bal <= 0.005)
            slot = free.argmax(1); can = free.any(1)
            ok_p = np.where(t - last_co < 12 * CO_YEARS, P_APPROVE_CO, np.where(t - last_late > 12, P_APPROVE, P_APPROVE_LATE))
            opens = can & (rng4.random(N) < P_APPLY) & (rng4.random(N) < ok_p)
            med_lim = np.array([np.median(l[h]) if h.any() else 0.0 for l, h in zip(lim, has)]) if opens.any() else np.zeros(N)
            new_lim = np.where(med_lim > 0, med_lim, 0.5 * Y); new_apr = np.clip(rng4.normal(APR_MEAN, APR_SD, N), 0.12, 0.32)
            i_o = np.nonzero(opens)[0]; k_o = slot[i_o]
            has[i_o, k_o] = True; lim[i_o, k_o] = new_lim[i_o]; apr[i_o, k_o] = new_apr[i_o]
            pref[i_o, k_o] = pref[i_o][:, :].max(1) + 1.0 if len(i_o) else 0
            lr[i_o, k_o] = 0; ontime[i_o, k_o] = 0; pen[i_o, k_o] = False; past[i_o, k_o] = 0.0
        # lumpy purchase: cash if it allows, else a card with room, else wait (29)
        pend = np.where(pend > 0, pend, want[:, t])
        cash_ok = (pend > 0) & (B - pend >= 0.5 * Bstar); B = B - cash_ok * pend
        room = np.maximum(lim - bal, 0) * has * (~(block_late & (past > 0)))
        fits = room >= pend[:, None]
        kmax = np.argmin(np.where(fits, np.where(has, pref, 99.0), 1e9), axis=1)   # most preferred card the purchase fits on
        card_ok = (pend > 0) & ~cash_ok & fits.any(1)
        bal[ar, kmax] += card_ok * pend
        lump = (cash_ok | card_ok) * pend; pend = np.where(cash_ok | card_ok, 0.0, pend)
        last0 = np.where(carried <= 0.005, t, last0)
        if arrears: A = unpaid - (1 - carry_found) * found               # 41 bills behind come back next month; part of found money is not owed
        rec['billfee'][:, t] = bfee
        rec['n_open'][:, t] = has.sum(1); rec['util'][:, t] = bal.sum(1) / np.maximum((lim * has).sum(1), 1)
        rec['cardspend'][:, t] = ev_amt
        rec['cash'][:, t] = B; rec['spend'][:, t] = c - unpaid + lump; rec['unpaid'][:, t] = unpaid
        rec['carried'][:, t] = carried; rec['age'][:, t] = np.where(carried > 0.005, t - last0, -1)
        rec['n_stmt'][:, t] = act.sum(1); rec['n_full'][:, t] = cleared.sum(1)
        rec['n_min'][:, t] = (act & ~cleared & (np.abs(pay - due) < 0.01)).sum(1)
        rec['n_l1'][:, t] = (lr == 1).sum(1); rec['n_l2'][:, t] = (lr == 2).sum(1)
        rec['n_pd'][:, t] = (past > 0).sum(1); rec['bal_pd'][:, t] = (bal * (past > 0)).sum(1); rec['bal_all'][:, t] = bal.sum(1)
        rec['interest'][:, t] = intr.sum(1); rec['fees'][:, t] = fees.sum(1); rec['marks'][:, t] = late.sum(1)
        rec['paid'][:, t] = pay.sum(1); rec['newcharge'][:, t] = (ev_amt + sh_amt - lost + lump * card_ok); prev_new = rec['newcharge'][:, t]
    rec.update(iw=(np.where(debt0[:, None], D[:, None] * w, 0) * apr).sum(1) / np.maximum((np.where(debt0[:, None], D[:, None] * w, 0)).sum(1), 1e-9), S_app=S_app, fol=fol_rec, Y=Y, inc=inc, s=s, fr=fr, debt0=debt0, D0=D * debt0, nc=nc, chargedoff=chargedoff, collected=collected, poor=L['poor'], consol=consol)
    return rec

def owed_at_end(r):
    """38: debt still owed at the end per household: card balances + written-off balances (collections) + bills behind."""
    return r['carried'][:, -1] + r['chargedoff'] - r.get('collected', 0) + r['unpaid'][:, -1]   # carried, not statement: a full payer's statement is not debt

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
        dpd_acct=r['n_pd'][:, W].sum() / max(r['n_open'][:, W].sum(), 1), dpd_bal=r['bal_pd'][:, W].sum() / r['bal_all'][:, W].sum(),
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
        # 38: what is still owed at the end. A charge-off removes the card balance but not the debt (it goes to collections),
        # so cost alone made charge-offs look cheap. Owed = card balances + written-off balances + bills behind at the end.
        b_writtenoff_mean=r['chargedoff'][d0].mean(),
        b_owed_end_med=np.median(owed_end := owed_at_end(r)[d0]),
        b_owed_end_mean=owed_end.mean(), b_owed_end_any=(owed_end > 0.005).mean(),
    )
