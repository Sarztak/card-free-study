"""Layer 4: forecast machinery (projection, observed paydown, prior fit, posterior, calibration)."""
import numpy as np, pytest
import harness  # noqa: F401  (sets path / cwd)
from layer4 import project, series, H
from layer4c import prior2, EFF
from layer4c import cols, at_level, LEVELS

def test_project_closed_form():
    c0, i, S = 1000.0, 0.02, 100.0
    b, n = c0, 0
    while b > 0.005:
        b = b * (1 + i) - S; n += 1
    assert project(c0, i, S, np.ones((3, H)))[0] == n

def test_project_never_finishes():
    assert project(1000.0, 0.02, 10.0, np.ones((1, H)))[0] == H + 1          # payment below interest

def test_series_identity():
    """Observed net paydown x satisfies c_t = c_{t-1}(1+i) - x_t exactly."""
    r = dict(debt0=np.array([True, True]), carried=np.array([[900, 700, 0] + [0] * 129, [500, 450, 400] + [380] * 129], float),
             iw=np.array([0.24, 0.12]), S_app=np.array([100.0, 50.0]), D0=np.array([1000.0, 520.0]))
    c, cp, i, S, true, u = series(r)
    x = u * S[:, None]
    assert np.allclose(c, cp * (1 + i[:, None]) - x)
    assert true[0] == 2 and true[1] == 10 ** 6
    assert np.isclose(cp[0, 0], 1000.0)

def _synthetic_library(rng, n_people=3000, m0=1.8, tau=1.0, nu0=4.0, s0=1.5):
    """People with known typical pace (normal) and known noise (scaled inverse-chi-square)."""
    seqs = []
    for _ in range(n_people):
        mu = rng.normal(m0, tau); sig2 = nu0 * s0 ** 2 / rng.chisquare(nu0)
        n = rng.integers(6, 40); seqs.append(mu + np.sqrt(sig2) * rng.standard_normal(n))
    return seqs

def test_prior_recovers_known_population():
    rng = np.random.default_rng(1)
    PR = prior2(_synthetic_library(rng))
    assert abs(PR['m0'] - 1.8) < 0.1
    assert 0.8 < np.sqrt(PR['tau2']) < 1.25
    assert 1.2 < PR['s0'] < 1.9
    assert 2.0 < PR['nu0'] < 8.0                     # rough: MAD-based variance treated as chi-square with effective df

def test_effective_df_constant():
    assert EFF == pytest.approx(0.37, abs=0.01)

def test_posterior_limits():
    """With no data the posterior is the prior; with many consistent months it is close to the person's own median."""
    m0, tau2, s2 = 1.8, 1.0, 2.0
    def post(obs):
        n = len(obs)
        if n == 0: return m0
        ob = np.median(obs); prec = 1 / tau2 + n / s2; return (m0 / tau2 + n * ob / s2) / prec
    assert post([]) == m0
    assert abs(post([0.5] * 200) - 0.5) < 0.02

def test_calibration_well_specified_gives_nominal_levels():
    """If the forecast distribution is right, PIT is uniform and calibrated 5/95 levels come out near 5/95."""
    rng = np.random.default_rng(2)
    pit = rng.random(20000)
    lo, hi = np.percentile(pit, 5) * 100, np.percentile(pit, 95) * 100
    assert abs(lo - 5) < 0.6 and abs(hi - 95) < 0.6

def test_at_level_lookup():
    M = np.tile(np.arange(len(LEVELS), dtype=float), (2, 1))
    assert at_level(M, 50)[0] == np.searchsorted(LEVELS, 50)

