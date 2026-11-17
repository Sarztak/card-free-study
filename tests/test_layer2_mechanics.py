"""Layer 2 card mechanics on deterministic, hand-checkable households (expected values worked out by hand)."""
import numpy as np, pytest
from harness import load_l2, set_household, set_cards, go, T

@pytest.fixture
def m():
    return load_l2()

def test_revolving_balances_by_hand(m):
    set_household(m, 1, inc=5000, reg=3000, Bstar=50000); set_cards(m, [[1000]], [[0.24]], [[5000]], fr=0.10)
    r = go(m); b = 1000.0; want = []
    for _ in range(5):
        mn = max(25, b * 0.03); pay = max(0.10 * b, mn); b = b - pay + (b - 0.3 * pay) * 0.02; want.append(b)
    assert np.allclose(r['carried'][0, :5], want, atol=0.01)
    assert np.isclose(r['interest'][0, 0], (1000 - 30) * 0.02, atol=0.01)

def test_minimum_formula(m):
    set_household(m, 1, inc=5000, reg=3000, Bstar=50000)
    set_cards(m, [[2000]], [[0.24]], [[5000]], fr=0.0); assert np.isclose(go(m)['paid'][0, 0], 60.0)
    set_cards(m, [[500]], [[0.24]], [[5000]], fr=0.0); assert np.isclose(go(m)['paid'][0, 0], 25.0)      # $25 floor
    set_cards(m, [[20]], [[0.24]], [[5000]], fr=0.0); r = go(m)
    assert np.isclose(r['paid'][0, 0], 20.0) and r['carried'][0, 0] == 0                                # floor capped at balance

def test_missed_payments_fees_penalty_chargeoff(m):
    set_household(m, 1, inc=0, reg=0, Bstar=0); set_cards(m, [[1000]], [[0.24]], [[5000]], fr=0.1)
    r = go(m)
    assert list(r['fees'][0, :3]) == [30, 41, 41]
    assert list(r['marks'][0, :6]) == [1] * 6
    b1 = 1000 * 1.02 + 30; b2 = b1 * 1.02 + 41                     # penalty applies from the month AFTER the 2nd miss
    b3 = b2 * (1 + 0.2999 / 12) + 41
    assert np.allclose(r['carried'][0, :3], [b1, b2, b3], atol=0.01)
    assert (r['carried'][0, 5:] == 0).all() and r['chargedoff'][0] > 1000

def test_minimum_covers_interest_under_penalty(m):
    """Regression: minimums must use the rate in force, so a minimum payer under penalty doesn't fall further behind."""
    arr = np.full(T, 5000.0); arr[:2] = 0.0                         # two missed months, then plenty of cash
    set_household(m, 1, inc=5000, reg=3000, Bstar=0, inc_arr=arr); set_cards(m, [[1000]], [[0.24]], [[5000]], fr=0.0)
    r = go(m, arrears=False)                                         # card mechanics only: no other bills coming back
    c = r['carried'][0]
    assert c[2] < c[1] - 1                                           # month 3: paying min + past due shrinks it
    assert all(c[k + 1] < c[k] for k in range(2, 8) if c[k] > 0)    # minimum-only under penalty still shrinks the balance

def test_full_payer_no_interest(m):
    """Regression: a statement paid in full is not charged interest (grace period)."""
    set_household(m, 1, inc=5000, reg=3000, Bstar=20000); set_cards(m, [[0]], [[0.24]], [[5000]], rev=False, debt0=False)
    r = go(m, card_share=0.3)
    assert r['carried'][0].max() == 0 and r['interest'][0].sum() == 0
    assert np.allclose(r['paid'][0, 1:4], 900)

def test_trailing_interest_when_revolver_pays_off(m):
    """A card that carried a balance into the cycle and is now paid in full is charged its trailing interest once."""
    set_household(m, 1, inc=5000, reg=3000, Bstar=20000); set_cards(m, [[1000]], [[0.24]], [[5000]], rev=False)
    r = go(m)                                                        # pays the full 1000 in month 1
    assert r['carried'][0, 0] == 0 and np.isclose(r['interest'][0, 0], (1000 - 300) * 0.02, atol=0.01)
    assert r['interest'][0, 1:].sum() == 0

def test_app_plan_closed_form(m):
    set_household(m, 1, inc=5000, reg=3000, Bstar=20000, s=0.04); set_cards(m, [[2000]], [[0.24]], [[5000]])
    r = go(m, app=2, s=0.04)
    b, n = 2000.0, 0
    while True:
        n += 1; pay = min(max(200, max(25, b * 0.03)), b)
        if pay >= b - 0.005: break
        b = b - pay + (b - 0.3 * pay) * 0.02
    assert int(np.argmax(r['carried'][0] <= 0.005)) + 1 == n

def test_app_highest_rate_first(m):
    set_household(m, 1, inc=5000, reg=3000, Bstar=20000, s=0.04)
    set_cards(m, [[1000, 1000]], [[0.15, 0.30]], [[5000, 5000]])
    r = go(m, app=2, s=0.04)
    m15 = max(25, 1000 * 0.15 / 12 + 10); p30 = 200 - m15
    want = (1000 - m15 + (1000 - 0.3 * m15) * 0.15 / 12) + (1000 - p30 + (1000 - 0.3 * p30) * 0.30 / 12)
    assert np.isclose(r['carried'][0, 0], want, atol=0.01)

@pytest.mark.parametrize('v2,fee', [(True, 30.0), (False, 41.0)])
def test_short_month_rule(m, v2, fee):
    arr = np.full(T, 3065.0); arr[0] = 3030.0
    set_household(m, 1, inc=3030, reg=3000, Bstar=0, inc_arr=arr); set_cards(m, [[1000, 1000]], [[0.24, 0.24]], [[5000, 5000]])
    r = go(m, app=2, v2=v2, s=0.0)
    assert r['fees'][0, 1] == fee

def test_charges_never_exceed_limit(m):
    """New charges never exceed the room left on the card (the balance can pass the limit only through interest and fees)."""
    set_household(m, 1, inc=3000, reg=3500, Bstar=0); set_cards(m, [[900]], [[0.24]], [[1000]], fr=0.0)
    r = go(m, card_share=0.5, to_card=1.0)
    assert np.isclose(r['newcharge'][0, 0], 100.0)            # room was 1000 - 900
    assert r['newcharge'][0, 1:].sum() == 0                   # late from month 1 -> blocked afterwards

def test_no_new_charges_on_late_card(m):
    set_household(m, 1, inc=0, reg=100, Bstar=0); set_cards(m, [[500]], [[0.24]], [[5000]], fr=0.0)
    r = go(m, card_share=1.0, to_card=1.0)
    assert r['newcharge'][0, 1:6].sum() == 0               # past due from month 1 -> blocked

def test_chargeoff_charges_do_not_vanish(m):
    """Regression: spending charged in the month a card is charged off is not free: it comes out of cash or is left unpaid."""
    set_household(m, 1, inc=0, reg=200, Bstar=0); set_cards(m, [[500]], [[0.24]], [[5000]], fr=0.0)
    r = go(m, card_share=1.0, block_late=False)
    t = 5                                                     # 6th consecutive miss -> charge-off this month
    assert r['carried'][0, t] == 0 and r['chargedoff'][0] > 0
    assert r['newcharge'][0, t] == 0                          # nothing counted as charged on the dead card
    assert r['unpaid'][0, t] >= 199                           # the month's 200 of spending became an unpaid bill

def test_finding_the_money_is_all_or_nothing(m):
    """37: when cash is short of the card minimum, the person finds the WHOLE gap with chance q (never a fraction).
    q = 1: never late, the gap is recorded as other bills left unpaid; q = 0: late every month, same as min_priority = 0."""
    set_household(m, 1, inc=0, reg=0, Bstar=0); set_cards(m, [[1000]], [[0.24]], [[5000]], fr=0.0)
    r1 = go(m, cover_q=1.0)
    assert r1['marks'][0, :12].sum() == 0 and r1['unpaid'][0, 0] > 0
    r0 = go(m, cover_q=0.0); rp = go(m, min_priority=0.0)
    assert np.array_equal(r0['marks'], rp['marks']) and r0['marks'][0, :6].sum() == 6

def test_fraction_form_cannot_save_a_one_card_household(m):
    """Why the old form was replaced: covering 90% of the gap on a single card still leaves it late."""
    set_household(m, 1, inc=0, reg=0, Bstar=0); set_cards(m, [[1000]], [[0.24]], [[5000]], fr=0.0)
    assert go(m, min_priority=0.9)['marks'][0, 0] == 1

def test_chance_is_drawn_per_household(m):
    """With q = 0.5 about half of identical short households find the money in a given month."""
    set_household(m, 4000, inc=0, reg=0, Bstar=0); set_cards(m, [[1000]] * 4000, [[0.24]] * 4000, [[5000]] * 4000, fr=0.0)
    r = go(m, N=4000, cover_q=0.5)
    assert 0.46 < 1 - r['marks'][:, 0].mean() < 0.54

def test_chargeoff_still_counts_as_owed(m):
    """38: a charge-off clears the card but not the debt; the amount owed at the end includes the written-off balance."""
    set_household(m, 1, inc=0, reg=0, Bstar=0); set_cards(m, [[1000]], [[0.24]], [[5000]], fr=0.1)
    r = go(m)
    assert r['carried'][0, -1] == 0 and r['chargedoff'][0] > 1000
    assert m.owed_at_end(r)[0] >= r['chargedoff'][0]
    set_household(m, 1, inc=5000, reg=3000, Bstar=50000); set_cards(m, [[1000]], [[0.24]], [[5000]], fr=1.0)
    assert m.owed_at_end(go(m))[0] < 0.01                     # a full payer with cash owes nothing at the end

def test_idle_card_closure(m):
    """39: only idle cards close (zero balance, not past due), the least-used one first, and never a household's last card."""
    set_household(m, 1, inc=5000, reg=0, Bstar=50000)
    set_cards(m, [[0, 1000, 0]], [[0.2, 0.2, 0.2]], [[5000, 5000, 5000]], fr=0.0)
    r = go(m, card_share=None, p_close=1.0, new_cards=True, room_spend=False)   # no spending lands on the idle cards
    assert r['n_open'][0, 0] == 2 and r['n_open'][0, 1] == 1        # one idle card a month, then only the indebted card is left
    assert (r['carried'][0, :12] > 0).all()                          # the card carrying debt was never closed
    set_cards(m, [[0]], [[0.2]], [[5000]], fr=1.0)
    assert (go(m, card_share=None, p_close=1.0, new_cards=True)['n_open'][0] >= 1).all()   # never the last card

def test_open_cards_stay_level(m):
    """39: with openings and closures together the number of open cards stays roughly level over the 10 years."""
    import json
    mm = load_l2(); p = json.load(open('fit_l2d_middle.json'))
    n = mm.run(3000, 3, 'middle', **p)['n_open']
    assert abs(n[:, -1].mean() - n[:, 12].mean()) < 0.5

def test_unpaid_bills_come_back_next_month(m):
    """41: bills left unpaid in a short month are owed the next month, with a late fee; nothing disappears."""
    arr = np.full(T, 5000.0); arr[0] = 0.0
    set_household(m, 1, inc=0, reg=1000, Bstar=0, inc_arr=arr); set_cards(m, [[0]], [[0.2]], [[5000]], fr=1.0, rev=False, debt0=False)
    r = go(m)
    assert r['unpaid'][0, 0] > 999 and r['billfee'][0, 1] == 35
    assert np.isclose(r['spend'][0, 1], 1000 + 1000 + 35, atol=1)     # this month's bills + last month's + the fee
    assert go(m, arrears=False)['spend'][0, 1] < 1001                  # the old behaviour: last month's bills vanished

def test_found_money_partly_owed(m):
    """41: of the money found to pay a card minimum, the share carry_found comes back next month as a bill."""
    arr = np.full(T, 0.0); arr[1:] = 5000.0
    set_household(m, 1, inc=0, reg=0, Bstar=0, inc_arr=arr); set_cards(m, [[1000]], [[0.24]], [[5000]], fr=0.0)
    found = go(m, cover_q=1.0, carry_found=0.0)['unpaid'][0, 0]
    s1 = go(m, cover_q=1.0, carry_found=1.0)['spend'][0, 1]; s0 = go(m, cover_q=1.0, carry_found=0.0)['spend'][0, 1]
    s7 = go(m, cover_q=1.0, carry_found=0.7)['spend'][0, 1]
    assert found > 25 and np.isclose(s1 - s0, found + 35, atol=0.5) and np.isclose(s7 - s0, 0.7 * found + 35, atol=0.5)

def test_charged_off_debt_is_partly_collected(m):
    """42: after a charge-off the person pays collectors rec_share of the balance over COLL_MONTHS, like a bill."""
    arr = np.full(T, 0.0); arr[6:] = 8000.0
    set_household(m, 1, inc=0, reg=0, Bstar=0, inc_arr=arr); set_cards(m, [[1000]], [[0.24]], [[5000]], fr=0.1)
    r = go(m, rec_share=0.3)
    assert r['chargedoff'][0] > 1000 and np.isclose(r['collected'][0], 0.3 * r['chargedoff'][0], rtol=1e-6)
    assert np.isclose(m.owed_at_end(r)[0], 0.7 * r['chargedoff'][0], rtol=1e-6)
    assert go(m, rec_share=0.0)['collected'][0] == 0

def test_line_increases_only_in_good_standing(m):
    """44: limits rise only on cards with no late payment in the last 12 months."""
    set_household(m, 1, inc=6000, reg=3000, Bstar=50000)
    set_cards(m, [[1000]], [[0.24]], [[5000]], fr=0.2)                 # pays on time, keeps a balance
    old = m.P_LIM_UP; m.P_LIM_UP = 1.0
    try:
        up = go(m, lim_up=0.25)['util'][0, :6]; flat = go(m, lim_up=0.0)['util'][0, :6]
        set_household(m, 1, inc=0, reg=0, Bstar=0); set_cards(m, [[1000]], [[0.24]], [[5000]], fr=0.0)
        late_up = go(m, lim_up=0.25)['util'][0, :6]; late_flat = go(m, lim_up=0.0)['util'][0, :6]
    finally:
        m.P_LIM_UP = old
    assert (up[1:] < flat[1:]).all() and np.allclose(late_up, late_flat)

def test_chargeoff_lowers_new_card_approval_for_years(m):
    """43: after a charge-off, new cards are approved with P_APPROVE_CO for CO_YEARS (not just 12 months after a late)."""
    arr = np.full(T, 0.0); arr[6:] = 8000.0; N = 3000
    set_household(m, N, inc=0, reg=0, Bstar=0, inc_arr=arr); set_cards(m, [[1000]] * N, [[0.24]] * N, [[5000]] * N, fr=0.1)
    old = m.P_APPROVE_CO
    try:
        n = {}
        for pco in (0.15, 0.80):
            m.P_APPROVE_CO = pco; n[pco] = go(m, N=N, card_share=None, room_spend=False, p_close=0.0)['n_open'][:, 60].mean()
    finally:
        m.P_APPROVE_CO = old
    assert n[0.15] < 0.5 * n[0.80]
