"""Leakage and look-ahead guards (from the independent leakage review, 17 Nov 2026)."""
import json, re, glob, os, pickle, numpy as np, pytest
from harness import load_l2, set_household, set_cards, go, REF, T
import layer4, layer4c

# ---------------- app decisions use only information available at that moment ----------------
def _perturbed(month, s='plan', app_kw=None):
    m = load_l2(); p = json.load(open('fit_l2d_middle.json')); kw = app_kw or dict(app=6, v2=True, ask=True)
    r1 = m.run(800, 23, 'middle', **p, **kw)
    orig = m.life
    def life2(*a, **k):
        L = orig(*a, **k); L = dict(L)
        for key, add in (('inc', 4000.0), ('fixed', 1500.0)):
            L[key] = L[key].copy(); L[key][:, month] += add
        L['z'] = L['z'].copy(); L['z'][:, month] += 2.0
        return L
    m.life = life2
    return r1, m.run(800, 23, 'middle', **p, **kw)

@pytest.mark.parametrize('kw', [dict(app=6, v2=True, ask=True), dict(app=2, v2=True, ask=True), dict(app=3, v2=True)])
def test_same_month_plan_blind_to_this_months_shocks(kw):
    """The app's planned amount in month t cannot react to month t's actual income, bills or spending noise."""
    r1, r2 = _perturbed(60, app_kw=kw)
    assert np.allclose(r1['plan_amt'][:, :61], r2['plan_amt'][:, :61])

def test_debit_decision_blind_to_this_months_shocks():
    """'Debit when comfortable' decision in month t is made from start-of-month information only."""
    r1, r2 = _perturbed(60)
    assert np.array_equal(r1['debit'][:, :61], r2['debit'][:, :61])

def test_app_code_never_reads_hidden_or_future_variables():
    """Static check: the app's decision code references no hidden person traits (rev, fr, xr) and no actual-month
    life arrays (inc[, fixed[, z[)."""
    src = open(f'{REF}/layer2b.py').read()
    a = src.index('        if app:\n            rate_now'); b = src.index('        forgot = ')
    block = src[a:b] + src[src.index('        if app == 6:'):src.index('        extra = np.zeros(N)')]   # app's debit decision only; person spending follows
    block += src[src.index('    def app_split('):src.index('    for t in range(T):')]
    for bad in (r'\brev\b', r'\bfr\b', r'\bxr\b', r'inc\[', r'fixed\[', r'\bz\[', r'\bwant\['):
        assert not re.search(bad, block), bad

# ---------------- random streams ----------------
def test_all_streams_use_named_seed_sequences():
    """Every generator is seeded as [seed, purpose], so no two purposes can share a stream."""
    purposes = {}
    for f in ('layer1c.py', 'layer2b.py', 'layer4c.py'):
        for call in re.findall(r'default_rng\(([^)]*)\)', open(f'{REF}/{f}').read()):
            assert call.strip().startswith('['), (f, call)
            purposes.setdefault(call.split(',')[1].strip().rstrip(']'), []).append(f)
    assert len(purposes) == sum(len(v) for v in purposes.values())     # each purpose tag used once

def test_population_sets_disjoint():
    """Library (seed 11), calibration (31) and test (21) households share no one."""
    from layer1c import _households
    sw = json.load(open('fit3_middle.json'))['sw']
    ys = [set(np.round(_households(500, np.random.default_rng([sd, 0]), 0.75, 2, 0.8, 'middle', sw, 2.25)['Y'], 6)) for sd in (11, 21, 31)]
    assert not (ys[0] & ys[1]) and not (ys[0] & ys[2]) and not (ys[1] & ys[2])


def test_strategies_share_the_same_random_draws():
    """Leakage #7 (generator mismatch): changing the strategy must not shift anyone's random draws. Lives are identical,
    and households the app never touches (no debt at the start) follow exactly the same path under every strategy."""
    m = load_l2(); p = json.load(open('fit_l2d_middle.json'))
    r0 = m.run(1500, 5, 'middle', **p, app=0)
    for kw in (dict(app=2, v2=True), dict(app=6, v2=True, ask=True)):
        r1 = m.run(1500, 5, 'middle', **p, **kw)
        assert np.array_equal(r0['inc'], r1['inc']) and np.array_equal(r0['fr'], r1['fr'])
        u = ~r0['debt0']
        assert u.sum() > 100
        for k in ('carried', 'paid', 'n_open', 'unpaid', 'cash', 'marks'):
            assert np.array_equal(r0[k][u], r1[k][u]), k

# ---------------- forecaster uses only the past ----------------
def test_forecast_uses_only_past_checkins(monkeypatch):
    """Scramble everything from check-in month t onward: the forecast made at t must not change."""
    t = 6
    lib = [np.random.default_rng(i).normal(1.8, 1.0, 20) for i in range(300)]
    PR = layer4c.prior2(lib)
    real_series = layer4.series
    def scrambled(r):
        c, cp, i, S, true, u = real_series(r)
        rng = np.random.default_rng(99)
        c2, u2 = c.copy(), u.copy(); c2[:, t:] = rng.uniform(0, 5000, c[:, t:].shape); u2[:, t:] = rng.normal(0, 5, u[:, t:].shape)
        return c2, cp, i, S, true, u2
    monkeypatch.setattr(layer4c, 'AT', (t,))
    R1 = layer4c.forecasts('middle', PR, n_eval=60, P=100, seed=41)
    monkeypatch.setattr(layer4c, 'series', scrambled)
    R2 = layer4c.forecasts('middle', PR, n_eval=60, P=100, seed=41)
    NL = layer4c.NL
    assert R1.shape == R2.shape and np.allclose(R1[:, 3:4 + 2 * NL], R2[:, 3:4 + 2 * NL])

# ---------------- definitions ----------------
def test_chargeoff_is_never_card_free():
    m = load_l2(); set_household(m, 1, inc=0, reg=0, Bstar=0); set_cards(m, [[1000]], [[0.24]], [[5000]], fr=0.1)
    r = go(m)
    assert r['carried'][0, 6:].max() == 0 and r['co_n'][0].sum() == 1
    c, cp, i, S, true, u = layer4.series({**r, 'S_app': np.array([100.0])})
    assert true[0] == 10 ** 6
    mm = m.measure(r)
    assert mm['b_debtfree_end'] == 0 and mm['b_cleared'] == 0

def test_censored_truth_scored_as_later_than_run_end():
    NL = layer4c.NL; T_ = T
    C = np.tile(np.linspace(1, 200, NL), (2, 1))
    rows = np.zeros((2, 7 + 2 * NL)); rows[:, 1] = 24; rows[:, 2] = layer4.H + 1; rows[:, 4 + NL:4 + 2 * NL] = C; rows[:, -1] = 1
    rows[1, 4 + NL:4 + 2 * NL] = np.linspace(1, 50, NL)          # 'by' date well before the run ends -> late
    out = layer4c.score_by(rows, {t: 90.0 for t in layer4c.AT})[24]
    assert out['late'] == 0.5                                    # row 0's 'by' date (~180) is past T-24 -> not counted late

# ---------------- staleness ----------------
RESULTS = ['layer3v2_middle.json', 'layer3v5_middle.json', 'layer3v6_middle.json', 'sweep.json', 'l4c_levels.json', 'l4_main_scores.json', 'l4_sweep.json']
@pytest.mark.parametrize('f', RESULTS)
def test_results_not_stale(f):
    import stamp
    if not os.path.exists(f'{REF}/{f}'): pytest.skip('not produced yet')
    assert stamp.stale(f) == [], f'{f} was produced by older code/fits: {stamp.stale(f)}'
