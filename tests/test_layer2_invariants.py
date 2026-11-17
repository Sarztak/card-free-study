"""Layer 2/3 invariants on the real (random) simulation, every world and every app strategy."""
import json, numpy as np, pytest
from harness import load_l2, T, WARM

STRATS = {'no app': dict(app=0), 'app1': dict(app=1), 'plan': dict(app=2, v2=True), 'buffer': dict(app=3, v2=True),
          'stop card': dict(app=5, v2=True), 'debit': dict(app=6, v2=True), 'debit+ask': dict(app=6, v2=True, ask=True)}
HARSH = dict(pre_share=0.5, arrears=True, p_cut=0.005, quit_a=0.0473, quit_k=1, ret=0.05, over=0.5)
N = 1500
_cache = {}
def sim(world, strat, harsh=False, **extra):
    key = (world, strat, harsh, tuple(sorted(extra.items())))
    if key not in _cache:
        m = load_l2(); p = json.load(open(f'fit_l2d_{world}.json'))
        kw = {**STRATS[strat], **(HARSH if harsh else {}), **extra}
        if strat == 'no app': kw = {k: v for k, v in kw.items() if k not in ('quit_a', 'quit_k', 'ret', 'over')}
        _cache[key] = m.run(N, 13, world, **p, **kw)
    return _cache[key]

WORLDS = ['calm', 'middle', 'rough', 'stress']
CASES = [(w, s, h) for w in WORLDS for s in STRATS for h in (False, True)]

@pytest.mark.parametrize('w,s,h', CASES)
def test_finite_nonnegative(w, s, h):
    r = sim(w, s, h)
    for k in ('cash', 'carried', 'paid', 'interest', 'fees', 'unpaid', 'newcharge'):
        assert np.isfinite(r[k]).all(), k
        assert (r[k] >= -1e-6).all(), (k, r[k].min())

@pytest.mark.parametrize('w,s,h', CASES)
def test_pays_no_more_than_owed(w, s, h):
    r = sim(w, s, h)
    stmt = np.concatenate([r['D0'][:, None], (r['carried'] + r['newcharge'])[:, :-1]], axis=1)   # what the statement can be
    assert (r['paid'] <= stmt + 2 + r['interest'] + r['fees']).all()

@pytest.mark.parametrize('w', WORLDS)
def test_same_lives_across_strategies(w):
    """Income is identical across strategies, and households without debt at month 0 (whom the app never touches)
    have identical outcomes. Catches random-stream misalignment (e.g. limit cuts drawn from the app's stream)."""
    base = sim(w, 'no app', True)
    for s in STRATS:
        r = sim(w, s, True)
        assert np.array_equal(r['inc'], base['inc']), s
        nd = ~base['debt0']
        for k in ('cash', 'carried', 'paid', 'interest', 'unpaid'):
            assert np.allclose(r[k][nd], base[k][nd]), (s, k)

@pytest.mark.parametrize('s', ['plan', 'debit', 'debit+ask', 'stop card'])
def test_causality(s):
    """Outcomes in months before 60 cannot change when income in month 60 changes (no peeking ahead)."""
    m = load_l2(); p = json.load(open('fit_l2d_middle.json'))
    orig = m.life
    def life2(*a, **k):
        L = orig(*a, **k); L['inc'] = L['inc'].copy(); L['inc'][:, 60] += 3000.0; return L
    r1 = m.run(800, 17, 'middle', **p, **STRATS[s])
    m.life = life2
    r2 = m.run(800, 17, 'middle', **p, **STRATS[s])
    for k in ('cash', 'carried', 'paid', 'newcharge', 'unpaid', 'interest'):
        assert np.allclose(r1[k][:, :60], r2[k][:, :60]), k

def test_full_payers_pay_no_interest_in_real_sim():
    """Household-months that start with nothing carried and end with nothing carried record zero interest."""
    for s in ('no app', 'plan', 'debit+ask'):
        r = sim('middle', s)
        clean = (r['carried'][:, :-1] <= 0.005) & (r['carried'][:, 1:] <= 0.005)
        assert clean.sum() > 1000
        assert r['interest'][:, 1:][clean].sum() == 0, s

def test_baseline_matches_fitted_card_data():
    from harness import load_l2
    m = load_l2(); p = json.load(open('fit_l2d_middle.json'))
    mm = m.measure(m.run(8000, 7, 'middle', **p))
    assert 0.42 < mm['revolving'] < 0.52                          # agreed rule (17 Nov): within 10% of 0.47 on a fresh sample
    assert 0.08 < mm['minonly'] < 0.13
    assert 0.012 < mm['dpd_acct'] < 0.022
    assert 0.55 < mm['age12'] < 0.67 and 0.16 < mm['age60'] < 0.26

def test_quitting_matches_dmp_pattern():
    r = sim('middle', 'plan', False, quit_a=0.0473)
    assert 0.58 < r['fol'][12] < 0.70 and 0.44 < r['fol'][24] < 0.57

def test_app_beats_no_app_middle():
    from harness import load_l2
    m = load_l2(); p = json.load(open('fit_l2d_middle.json'))
    a = m.measure(m.run(4000, 7, 'middle', **p)); b = m.measure(m.run(4000, 7, 'middle', **p, app=2, v2=True))
    assert b['b_total_med'] < a['b_total_med'] and b['b_debtfree_end'] > a['b_debtfree_end']

def test_roll_rate_matches_independent_data():
    """Independent check (not fitted): share of accounts one payment late that are two payments late the next month.
    FICO, 11 UK issuers: 15.5%."""
    m = load_l2(); p = json.load(open('fit_l2d_middle.json'))
    r = m.run(8000, 7, 'middle', **p)
    roll = r['n_l2'][:, WARM + 1:].sum() / r['n_l1'][:, WARM:-1].sum()
    assert 0.10 < roll < 0.22, roll
