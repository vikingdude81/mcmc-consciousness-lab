"""
tests/test_phi.py
=================
Unit tests for PhiCalculator.

Covers:
  - Fully-connected matrix (high Phi)
  - Block-disconnected matrix (Phi ≈ 0)
  - Stationary distribution correctness
  - Identity / absorbing matrix edge cases
  - validate() rejection of bad inputs
"""

import sys
import os

# Allow imports from ../src without installing the package
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

import numpy as np
import pytest

from phi_calculator import PhiCalculator


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def calc() -> PhiCalculator:
    return PhiCalculator()


def uniform_matrix(n: int) -> np.ndarray:
    """Fully-connected (uniform) n×n stochastic matrix."""
    return np.full((n, n), 1.0 / n)


def block_diagonal(n: int) -> np.ndarray:
    """
    Two independent blocks of size n//2.  States never leave their block,
    so the system is causally decomposable → Phi should be 0.
    """
    half = n // 2
    M = np.zeros((n, n))
    M[:half, :half] = 1.0 / half
    M[half:, half:] = 1.0 / half
    return M


def identity_matrix(n: int) -> np.ndarray:
    """Absorbing identity: each state loops to itself."""
    return np.eye(n)


# ---------------------------------------------------------------------------
# Phi value tests
# ---------------------------------------------------------------------------

class TestPhiValues:

    def test_uniform_4x4_phi_positive(self, calc):
        """Fully-connected 4×4 matrix must yield Phi > 0."""
        M = uniform_matrix(4)
        phi = calc.compute(M)
        assert phi > 0.0, f"Expected phi > 0 for uniform matrix, got {phi}"

    def test_uniform_phi_greater_than_disconnected(self, calc):
        """Uniform matrix should have strictly higher Phi than block-disconnected."""
        phi_uniform = calc.compute(uniform_matrix(4))
        phi_block = calc.compute(block_diagonal(4))
        assert phi_uniform > phi_block, (
            f"Expected phi_uniform ({phi_uniform:.4f}) > phi_block ({phi_block:.4f})"
        )

    def test_block_diagonal_phi_zero(self, calc):
        """
        Block-diagonal matrix is causally reducible: partitioning along the block
        boundary loses no information, so Phi = 0.
        """
        M = block_diagonal(4)
        phi = calc.compute(M)
        assert phi == pytest.approx(0.0, abs=1e-6), (
            f"Expected phi ≈ 0 for block-diagonal matrix, got {phi}"
        )

    def test_identity_phi_zero(self, calc):
        """
        Identity matrix: every row is a delta function (H=0), so EI=0 → Phi=0.
        """
        M = identity_matrix(4)
        phi = calc.compute(M)
        assert phi == pytest.approx(0.0, abs=1e-6), (
            f"Expected phi=0 for identity matrix, got {phi}"
        )

    def test_phi_nonnegative(self, calc):
        """Phi must always be ≥ 0."""
        rng = np.random.default_rng(42)
        for _ in range(20):
            raw = rng.random((5, 5))
            M = raw / raw.sum(axis=1, keepdims=True)
            phi = calc.compute(M)
            assert phi >= 0.0, f"Phi went negative: {phi}"

    def test_phi_monotone_with_connectivity(self, calc):
        """
        Phi should (broadly) increase as off-diagonal mass increases.
        Compare a near-identity matrix vs a highly mixed matrix.
        """
        n = 4
        # Near-absorbing: 90% self-loop, 10% spread
        alpha = 0.1 / (n - 1)
        low_mix = np.full((n, n), alpha)
        np.fill_diagonal(low_mix, 0.9)

        # Near-uniform
        high_mix = uniform_matrix(n)

        phi_low = calc.compute(low_mix)
        phi_high = calc.compute(high_mix)
        assert phi_high >= phi_low, (
            f"Expected phi_high ({phi_high:.4f}) >= phi_low ({phi_low:.4f})"
        )


# ---------------------------------------------------------------------------
# Stationary distribution tests
# ---------------------------------------------------------------------------

class TestStationaryDistribution:

    def test_stationary_sums_to_one(self, calc):
        """Stationary distribution must sum to 1."""
        M = uniform_matrix(4)
        details = calc.compute_with_details(M)
        pi = np.array(details["stationary_dist"])
        assert pi.sum() == pytest.approx(1.0, abs=1e-6)

    def test_stationary_nonnegative(self, calc):
        """Stationary distribution must be non-negative."""
        M = block_diagonal(4)
        details = calc.compute_with_details(M)
        pi = np.array(details["stationary_dist"])
        assert np.all(pi >= 0)

    def test_uniform_matrix_stationary_is_uniform(self, calc):
        """For a uniform matrix, the stationary distribution should be uniform."""
        n = 4
        M = uniform_matrix(n)
        details = calc.compute_with_details(M)
        pi = np.array(details["stationary_dist"])
        expected = np.full(n, 1.0 / n)
        np.testing.assert_allclose(pi, expected, atol=1e-6)

    def test_details_keys_present(self, calc):
        """compute_with_details must return all expected keys."""
        details = calc.compute_with_details(uniform_matrix(3))
        for key in ("phi", "ei_whole", "ei_max_partition", "n_states", "stationary_dist"):
            assert key in details, f"Missing key: {key}"

    def test_details_n_states_matches(self, calc):
        """n_states in details must match the matrix size."""
        for n in (2, 3, 5):
            details = calc.compute_with_details(uniform_matrix(n))
            assert details["n_states"] == n


# ---------------------------------------------------------------------------
# Validation tests
# ---------------------------------------------------------------------------

class TestValidation:

    def test_non_square_raises(self, calc):
        with pytest.raises(ValueError, match="square"):
            calc.validate(np.ones((3, 4)))

    def test_1d_raises(self, calc):
        with pytest.raises(ValueError):
            calc.validate(np.array([0.5, 0.5]))

    def test_single_state_raises(self, calc):
        with pytest.raises(ValueError, match="at least 2"):
            calc.validate(np.array([[1.0]]))

    def test_negative_entries_raises(self, calc):
        M = np.array([[1.5, -0.5], [0.5, 0.5]])
        with pytest.raises(ValueError, match="non-negative"):
            calc.validate(M)

    def test_float_drift_tolerated(self, calc):
        """Rows that sum to 1 ± 1e-5 should be accepted (floating-point drift)."""
        M = np.array([[0.333334, 0.333333, 0.333333],
                      [0.5,      0.25,     0.25    ],
                      [0.1,      0.4,      0.5     ]])
        result = calc.validate(M)
        np.testing.assert_allclose(result.sum(axis=1), 1.0, atol=1e-6)

    def test_unnormalised_rows_are_renormalised(self, calc):
        """Rows that don't sum to 1 are renormalised by validate()."""
        M = np.array([[2.0, 2.0],
                      [1.0, 3.0]])
        result = calc.validate(M)
        np.testing.assert_allclose(result.sum(axis=1), 1.0, atol=1e-9)


# ---------------------------------------------------------------------------
# Size / stress tests
# ---------------------------------------------------------------------------

class TestSizes:

    @pytest.mark.parametrize("n", [2, 3, 4, 6, 8])
    def test_phi_computes_for_various_sizes(self, calc, n):
        """Phi should compute without error for matrices of various sizes."""
        phi = calc.compute(uniform_matrix(n))
        assert isinstance(phi, float)
        assert phi >= 0.0

    def test_large_matrix_greedy_path(self, calc):
        """Matrices with n > 8 use the greedy partition path — should not crash."""
        phi = calc.compute(uniform_matrix(12))
        assert phi >= 0.0


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
