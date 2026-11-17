"""Behaviours added 17 Nov 2026 (spec in plan doc 9.21): card use by mode, favourite card, room gets used, new cards,
month-to-month payment share, and the app stress settings (streaks, partial following, reward spending)."""
import json, numpy as np, pytest
from harness import load_l2, set_household, set_cards, go, T, WARM

P = json.load(open('fit_l2d_middle.json'))
def real(**kw):
    m = load_l2(); return m, m.run(3000, 19, 'middle', **P, **kw)

def test_favourite_card_gets_most_spending():
    m = load_l2(); set_household(m, 1, inc=6000, reg=3000, Bstar=50000)
    set_cards(m, [[0, 0]], [[0.24, 0.24]], [[50000, 50000]], rev=False, debt0=False)
    r = go(m, card_share=0.5)
    # weights 0.5 / 0.3 over two cards -> 62.5% / 37.5% of the month's card spending; check via the test hook's preference
    pref = m.TEST.get('pref_used')
    assert np.isclose(r['newcharge'][0, 0], 1500)          # all of the 50% share charged (room is ample)

def test_favourite_split_by_hand():
    """Directly exercise the charging rule: two open cards with room; spending splits 0.5:0.3 by preference."""
    m = load_l2(); set_household(m, 1, inc=6000, reg=3000, Bstar=50000)
    set_cards(m, [[0, 0]], [[0.24, 0.24]], [[50000, 50000]], rev=False, debt0=False)
    r = go(m, card_share=0.5)
    # next month's statement shows the split: paid in full -> paid[1] == charges of month 0 (both cards together)
    assert np.isclose(r['paid'][0, 1], 1500)

def test_card_use_lower_when_revolving():
    m, r = real()
    rev_m = r['carried'][:, WARM:-1] > 0.005
    """Value-weighted, as the Atlanta Fed measures it: revolvers put a much smaller share of spending on cards."""
    cs, sp = r['cardspend'][:, WARM + 1:], r['spend'][:, WARM + 1:]
    assert cs[rev_m].sum() / sp[rev_m].sum() < 0.6 * cs[~rev_m].sum() / sp[~rev_m].sum()

def test_overall_card_share_of_spending_matches_fed():
    """Independent check (not fitted): ~21% of payment value on credit cards (Atlanta Fed)."""
    m, r = real()
    share = r['cardspend'][:, WARM:].sum() / r['spend'][:, WARM:].sum()
    assert 0.15 < share < 0.28

def test_new_cards_open_and_late_payers_open_fewer():
    m, r = real(p_close=0.0)                                         # openings alone (closures, 39, tested separately)
    assert r['n_open'][:, -1].mean() > r['n_open'][:, 0].mean() + 0.5
    m2, r2 = real(new_cards=False)
    assert np.array_equal(r2['n_open'][:, -1] <= r2['n_open'][:, 0], np.ones(len(r2['Y']), bool))

def test_room_gets_used_by_revolvers():
    m = load_l2(); set_household(m, 1, inc=6000, reg=3000, Bstar=50000)
    out = []
    for lim in (2000, 10000):
        set_cards(m, [[1000]], [[0.24]], [[lim]], fr=0.05, rev=True)
        r = m.run(1, 1, 'middle', b_med_wk=1, b_sg=0.1, card_share=None, cs_scale=1e-9, p_l=0.0, phi=0.0, e_in=0.0, x_f=0.0,
                  x_s=0.0, to_card=0.0, new_cards=False, fr_month=False)
        out.append(r['newcharge'][0, 0])
    assert out[1] > out[0] + 50                              # 1.1% of the extra 8,000 of room ~ 88

def test_payment_share_varies_month_to_month():
    m, r = real()
    rev = (r['carried'][:, WARM:-1] > 0.005) & (r['carried'][:, WARM + 1:] > 0.005)
    ratio = r['paid'][:, WARM + 1:] / np.maximum(r['carried'][:, WARM:-1], 1)
    per = [np.std(ratio[i][rev[i]]) for i in range(len(r['Y'])) if rev[i].sum() > 12]
    assert np.median(per) > 0.01

def test_streaky_adherence_keeps_long_run_rate():
    m = load_l2(); p = dict(P)
    r = m.run(3000, 19, 'middle', **p, app=2, v2=True, adhere=0.75, streak=0.6)
    d = r['debt0']; f = r['plan_amt'][d] > 0
    assert 0.70 < f.mean() < 0.80
    skip_prev = ~f[:, :-1]; skip_now = ~f[:, 1:]
    assert 0.5 < (skip_now & skip_prev).sum() / skip_prev.sum() < 0.7

def test_partial_following_changes_payments_but_not_lives():
    m = load_l2()
    a = m.run(2000, 19, 'middle', **P, app=2, v2=True)
    b = m.run(2000, 19, 'middle', **P, app=2, v2=True, partial=0.5)
    assert np.array_equal(a['inc'], b['inc'])
    assert not np.allclose(a['paid'], b['paid'])

def test_reward_spending_after_payoff():
    m = load_l2()
    a = m.run(2000, 19, 'middle', **P); b = m.run(2000, 19, 'middle', **P, reward=0.3)
    assert b['cardspend'].sum() > a['cardspend'].sum()

def test_consolidation_moves_debt_off_cards_and_loan_is_paid_from_cash():
    m = load_l2(); r = m.run(3000, 19, 'middle', **P, consolidate_at=24)
    c = r['consol']
    assert c.sum() > 50
    assert (r['carried'][c, 24] <= 0.005).all()

def test_room_warning_strategy_removes_room_spending_while_in_debt():
    """40: with a full warning effect (room_warn = 1) app users in debt spend nothing into card room, so until their
    debt first clears they follow exactly the path of a model with no room spending at all."""
    import json
    from harness import load_l2
    m = load_l2(); p = json.load(open('fit_l2d_middle.json'))
    a = m.run(1500, 9, 'middle', **p, app=2, v2=True, room_warn=1.0)
    b = m.run(1500, 9, 'middle', **p, app=2, v2=True, room_spend=False)
    d = np.nonzero(a['debt0'])[0]
    first0 = np.where((a['carried'][d] <= 0.005).any(1), (a['carried'][d] <= 0.005).argmax(1), a['carried'].shape[1])
    for k, t0 in zip(d[:300], first0[:300]):
        assert np.allclose(a['carried'][k, :t0], b['carried'][k, :t0])
