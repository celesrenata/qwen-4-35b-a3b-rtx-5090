import pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[2] / "results/revised/scripts"))
import power

def test_known_case():
    assert power.n_paired(0.1) == 248  # ceil(6.185 * 0.1 / 0.0025)

def test_monotone_in_discordance():
    assert power.n_paired(0.2) > power.n_paired(0.1) > power.n_paired(0.05)

def test_cp_upper_known():
    # exact: P(X<=0 | n=10, p) = 0.2 -> p = 1 - 0.2**0.1
    assert abs(power.cp_upper(0, 10, 0.2) - (1 - 0.2 ** 0.1)) < 1e-9

def test_nonzero_true_difference_needs_more():
    assert power.n_paired(0.1, d=-0.02) > power.n_paired(0.1)

def test_simulation_power_near_nominal():
    n = power.n_paired(0.1)
    assert 0.72 <= power.simulate(n, 0.1, 0.0, 600, 5) <= 0.90
    assert power.simulate(n, 0.1, -0.05, 600, 6) <= 0.08
