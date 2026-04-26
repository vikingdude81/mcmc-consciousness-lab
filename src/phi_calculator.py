"""
phi_calculator.py
=================
Standalone PhiCalculator — refactored from iit_markov_simulation.py.

Computes an approximation of Integrated Information Theory (IIT) Phi (Φ)
for a Markov transition matrix without requiring a MarkovSystem wrapper.

The algorithm:
  1. Effective Information (EI) — average Shannon entropy of each row of the
     transition matrix.  This measures how much causal information each state
     injects into the future.
  2. Minimum Partition Information — smallest EI achievable by any bipartition
     of the state space (exhaustive for n ≤ 8, greedy otherwise).
  3. Φ = EI − min_partition_EI   (clamped ≥ 0)

Dependencies: numpy only.
"""

from __future__ import annotations

import logging
from itertools import product
from typing import List, Optional, Tuple

import numpy as np

log = logging.getLogger(__name__)


class PhiCalculator:
    """Compute IIT-style Phi for an arbitrary Markov transition matrix."""

    def __init__(self, epsilon: float = 1e-15):
        """
        Args:
            epsilon: Floor applied to probabilities before taking log to avoid
                     log(0).  Default 1e-15 is safely below float64 precision.
        """
        self.epsilon = epsilon

    # ------------------------------------------------------------------
    # Validation
    # ------------------------------------------------------------------

    def validate(self, matrix: np.ndarray) -> np.ndarray:
        """
        Return a normalised float64 copy of *matrix* or raise ValueError.

        Accepts any square 2-D array whose rows sum to 1 (±1e-5 tolerance).
        Rows that are all-zero are set to the uniform distribution so that the
        matrix is always stochastic.
        """
        M = np.array(matrix, dtype=np.float64)
        if M.ndim != 2 or M.shape[0] != M.shape[1]:
            raise ValueError(
                f"Transition matrix must be square 2-D, got shape {M.shape}"
            )
        if M.shape[0] < 2:
            raise ValueError("Matrix must have at least 2 states")
        if np.any(M < 0):
            raise ValueError("Transition matrix must have non-negative entries")

        row_sums = M.sum(axis=1)
        # Re-normalise rows that are non-trivially off (handles floating-point drift)
        bad = ~np.isclose(row_sums, 1.0, atol=1e-5)
        if bad.any():
            zero_rows = row_sums == 0
            if zero_rows.any():
                M[zero_rows] = 1.0 / M.shape[0]
                row_sums[zero_rows] = 1.0
            M[bad] = M[bad] / row_sums[bad, None]

        return M

    # ------------------------------------------------------------------
    # Core entropy helpers
    # ------------------------------------------------------------------

    def _row_entropy(self, row: np.ndarray) -> float:
        """Shannon entropy H(row) in bits."""
        p = np.clip(row, self.epsilon, 1.0)
        return float(-np.sum(p * np.log2(p)))

    def _effective_information(self, M: np.ndarray) -> float:
        """
        Average entropy across all rows — proxy for the whole-system EI.
        Each row represents the causal distribution from one state.
        """
        return float(np.mean([self._row_entropy(M[i]) for i in range(M.shape[0])]))

    # ------------------------------------------------------------------
    # Partition helpers
    # ------------------------------------------------------------------

    def _partition_ei(self, M: np.ndarray, partition: np.ndarray) -> float:
        """
        EI of a *bipartitioned* system.

        *partition* is a 1-D int array of length n_states where each element is
        0 or 1 (the group index).  We build sub-matrices for within-group
        transitions only and sum their EIs, weighted by group size.
        """
        n = M.shape[0]
        total_ei = 0.0
        for g in (0, 1):
            idx = np.where(partition == g)[0]
            if len(idx) == 0:
                continue
            sub = M[np.ix_(idx, idx)]
            # Re-normalise so rows sum to 1 within the partition
            rs = sub.sum(axis=1, keepdims=True)
            rs = np.where(rs == 0, 1.0, rs)
            sub = sub / rs
            group_ei = np.mean([self._row_entropy(sub[r]) for r in range(len(idx))])
            total_ei += group_ei * (len(idx) / n)
        return total_ei

    def _max_partition_ei(self, M: np.ndarray) -> float:
        """
        Maximum EI over all non-trivial bipartitions.

        Phi = EI(whole) − EI(best partition).  A system is integrated when
        *even the most information-preserving cut* still loses information
        relative to the whole.  A block-diagonal system has a natural partition
        that preserves all EI → best partition EI == EI(whole) → Phi = 0.

        For n ≤ 8 uses exhaustive search (2^n − 2 partitions).
        For n > 8 uses a greedy halving heuristic.
        """
        n = M.shape[0]
        max_ei = 0.0

        if n <= 8:
            # Enumerate all bipartitions (skip all-0 and all-1 — trivial)
            for bits in range(1, 2**n - 1):
                partition = np.array([(bits >> i) & 1 for i in range(n)], dtype=int)
                ei = self._partition_ei(M, partition)
                if ei > max_ei:
                    max_ei = ei
        else:
            # Greedy: try several balanced splits
            half = n // 2
            # Split 1: first-half / second-half
            p = np.zeros(n, dtype=int)
            p[half:] = 1
            max_ei = max(max_ei, self._partition_ei(M, p))
            # Split 2: alternating
            p2 = np.array([i % 2 for i in range(n)], dtype=int)
            max_ei = max(max_ei, self._partition_ei(M, p2))
            # Split 3: random sample
            rng = np.random.default_rng(42)
            for _ in range(10):
                p3 = rng.integers(0, 2, size=n)
                if 0 < p3.sum() < n:
                    max_ei = max(max_ei, self._partition_ei(M, p3))

        return max_ei

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def compute(self, transition_matrix: np.ndarray) -> float:
        """
        Compute Phi for *transition_matrix*.

        Args:
            transition_matrix: Square stochastic numpy array (rows sum to 1).

        Returns:
            Φ ≥ 0.  A fully disconnected system returns 0; a fully integrated
            system returns a value > 0.

        Raises:
            ValueError: If the matrix is not square, not 2-D, or has negative
                        entries.
        """
        M = self.validate(transition_matrix)
        ei_whole = self._effective_information(M)
        ei_max_part = self._max_partition_ei(M)
        phi = max(0.0, ei_whole - ei_max_part)
        log.debug("Phi=%.4f  EI_whole=%.4f  EI_max_part=%.4f", phi, ei_whole, ei_max_part)
        return phi

    def compute_with_details(self, transition_matrix: np.ndarray) -> dict:
        """
        Like :meth:`compute` but also returns intermediate values.

        Returns:
            dict with keys: ``phi``, ``ei_whole``, ``ei_min_partition``,
            ``n_states``, ``stationary_dist``.
        """
        M = self.validate(transition_matrix)
        ei_whole = self._effective_information(M)
        ei_max = self._max_partition_ei(M)
        phi = max(0.0, ei_whole - ei_max)

        # Stationary distribution via left eigenvector for eigenvalue 1
        eigenvalues, eigenvectors = np.linalg.eig(M.T)
        idx = int(np.argmin(np.abs(eigenvalues - 1.0)))
        pi = np.real(eigenvectors[:, idx])
        pi = np.abs(pi) / np.sum(np.abs(pi))

        return {
            "phi": phi,
            "ei_whole": ei_whole,
            "ei_max_partition": ei_max,
            "n_states": M.shape[0],
            "stationary_dist": pi.tolist(),
        }
