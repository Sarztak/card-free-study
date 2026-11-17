"""Layer 1: households' income, spending and bank balance (no cards)."""
import json, numpy as np, pytest
from harness import layer1c, T, WARM
from layer1c import WK, BW, CAL

SW = {w: json.load(open(f'fit3_{w}.json'))['sw'] for w in ('calm', 'middle', 'rough')}
ARGS = dict(p_l=0.1, b_med_wk=2.0, b_sg=0.8)

@pytest.fixture(scope='module', params=['calm', 'middle', 'rough'])
def sim(request):
    w = request.param
    return w, layer1c.simulate(1500, 3, w, SW[w], **ARGS)

def test_shapes_and_finite(sim):
    _, r = sim
    for k in ('inc', 'spend', 'bal', 'setaside', 'unpaid'):
        assert r[k].shape == (1500, T), k
        assert np.isfinite(r[k]).all(), k

def test_deterministic_same_seed():
    a = layer1c.simulate(300, 9, 'middle', SW['middle'], **ARGS); b = layer1c.simulate(300, 9, 'middle', SW['middle'], **ARGS)
    for k in ('inc', 'spend', 'bal'): assert np.array_equal(a[k], b[k]), k

def test_no_negative_money(sim):
    _, r = sim
    assert (r['bal'] >= -1e-6).all(); assert (r['inc'] >= -1e-6).all(); assert (r['unpaid'] >= -1e-6).all()
    assert (r['setaside'] >= -1e-6).all()

def test_regular_spending_is_expected_budget(sim):
    """Regular spending R = expected income - expected bills - expected lumpy purchases - planned spare (s*Y), from
    alternative futures. It must be realistic (most of income) and leave a normal cash cushion, not a growing pile."""
    w, r = sim
    ratio = np.median(r['R'] / r['Y'])
    assert 0.6 < ratio < 1.0, (w, ratio)
    assert np.median(r['bal'][:, -1] / r['Y']) < 1.0          # no runaway cash pile

def test_real_spare_falls_short_of_plan_only_through_shocks(sim):
    """Real spare money is at most the plan on average (shocks only take away), and close to it in the calm world."""
    w, r = sim
    got = r['setaside'][:, WARM:].mean(1) + (r['bal'][:, -1] - r['bal'][:, WARM - 1]) / (T - WARM) - r['unpaid'][:, WARM:].mean(1)
    rel = got.sum() / (r['s'] * r['Y']).sum()
    assert rel < 1.05, (w, rel)
    assert rel > {'calm': 0.7, 'middle': 0.6, 'rough': 0.3}[w], (w, rel)

def test_setaside_never_above_s(sim):
    _, r = sim
    assert (r['setaside'] <= (r['s'] * r['Y'])[:, None] + 1e-6).all()

def test_paycounts():
    # weekly: 52 paydays a year at 12/52 of Y each -> 12 Y a year; biweekly: 26 at 12/26 -> 12 Y a year
    assert np.allclose(WK[:, :120].sum(1) / 10, 12, atol=0.25)
    assert np.allclose(BW[:, :120].sum(1) / 10, 12, atol=0.5)
    # biweekly: exactly 2 three-paycheque months a year on average
    three = (np.round(BW * 26 / 12) == 3).sum(1) / (T / 12)
    assert np.all((three > 1.5) & (three < 2.6))

def test_calendar_starts_january():
    assert CAL[0] == 0 and CAL[11] == 11 and CAL[12] == 0

def test_refunds_only_feb_to_apr():
    r = layer1c.simulate(800, 4, 'middle', SW['middle'], **ARGS)
    months = CAL[np.nonzero(r['refund'].sum(0))[0]]
    assert set(months.tolist()) <= {1, 2, 3}

def test_december_extra_only_in_december():
    r = layer1c.simulate(400, 5, 'calm', SW['calm'], **ARGS)
    # fixed spending includes december extra: mean fixed in December clearly above other months
    f = r['fixed'].mean(0); dec = f[CAL == 11].mean(); other = f[CAL != 11].mean()
    assert dec > other + 0.15 * np.median(r['Y'])

def test_causality_life():
    """Nothing in month t may depend on draws or outcomes after t: changing income in month 60 leaves months < 60 identical."""
    import types
    src = open('layer1c.py').read()
    r1 = layer1c.simulate(300, 6, 'middle', SW['middle'], **ARGS)
    anchor = "    X = _shocks(H, np.random.default_rng([seed, 1]), *sargs)                       # the real future\n"
    assert anchor in src
    m = types.ModuleType('l1t'); exec(compile(src.replace(anchor, anchor + "    X['inc'] = X['inc'].copy(); X['inc'][:, 60] += 5000.0\n"), 'l1t', 'exec'), m.__dict__)
    r2 = m.simulate(300, 6, 'middle', SW['middle'], **ARGS)
    for k in ('bal', 'spend', 'setaside', 'unpaid'):
        assert np.array_equal(r1[k][:, :60], r2[k][:, :60]), k
    assert not np.array_equal(r1['bal'][:, 60:], r2['bal'][:, 60:])

def test_worlds_ordered_by_volatility():
    from layer1c import measure
    cv = {w: measure(layer1c.simulate(2000, 8, w, SW[w], **ARGS))['s_cvmean'] for w in ('calm', 'middle', 'rough')}
    assert cv['calm'] < cv['middle'] < cv['rough'], cv

def test_spending_not_tuned_to_own_future():
    """A household's regular spending R must not depend on its own real future: swap the real path's random stream
    (same households, different future) and R must be identical, while the lives differ."""
    import types
    src = open('layer1c.py').read()
    anchor = "    X = _shocks(H, np.random.default_rng([seed, 1]), *sargs)                       # the real future\n"
    assert anchor in src
    m = types.ModuleType('l1f'); exec(compile(src.replace(anchor, anchor.replace('[seed, 1]', '[seed, 77]')), 'l1f', 'exec'), m.__dict__)
    a = layer1c.simulate(500, 12, 'middle', SW['middle'], **ARGS); b = m.simulate(500, 12, 'middle', SW['middle'], **ARGS)
    assert np.array_equal(a['R'], b['R']) and np.array_equal(a['Bstar'], b['Bstar'])
    assert not np.array_equal(a['inc'], b['inc'])
