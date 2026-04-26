"""
consciousness_emergence.py
==========================
MCMC walker over the space of Markov transition matrices that tracks
Integrated Information (Phi) at every step and detects emergence events
— moments where Phi crosses a threshold and stays there.

Algorithm
---------
Each MCMC step proposes a small random perturbation to the current
transition matrix (Dirichlet noise on one row), accepts/rejects via a
Metropolis criterion whose energy is *negative* Phi (we want to find
high-Phi regions), then records an EmergenceEvent if Phi exceeds the
threshold for ``min_consecutive`` successive steps.

Dependencies: numpy, phi_calculator (same package).
"""

from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from typing import Iterator, List, Optional

import numpy as np

from phi_calculator import PhiCalculator

log = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Data classes
# ---------------------------------------------------------------------------

@dataclass
class WalkerStep:
    """One MCMC step record."""
    step: int
    phi: float
    accepted: bool
    matrix: np.ndarray
    elapsed_s: float = 0.0

    def to_dict(self) -> dict:
        return {
            "step": self.step,
            "phi": self.phi,
            "accepted": self.accepted,
            "elapsed_s": self.elapsed_s,
            "matrix_shape": list(self.matrix.shape),
        }


@dataclass
class EmergenceEvent:
    """A detected emergence event — Phi stayed above threshold for N steps."""
    first_step: int
    last_step: int
    peak_phi: float
    threshold: float
    matrix_snapshot: np.ndarray
    consecutive_count: int = 0

    def to_dict(self) -> dict:
        return {
            "first_step": self.first_step,
            "last_step": self.last_step,
            "peak_phi": self.peak_phi,
            "threshold": self.threshold,
            "consecutive_count": self.consecutive_count,
            "matrix_shape": list(self.matrix_snapshot.shape),
        }


@dataclass
class WalkResult:
    """Final summary returned by :meth:`ConsciousnessEmergence.run`."""
    n_steps: int
    n_accepted: int
    final_phi: float
    peak_phi: float
    emergence_events: List[EmergenceEvent] = field(default_factory=list)
    phi_trace: List[float] = field(default_factory=list)
    elapsed_s: float = 0.0

    @property
    def acceptance_rate(self) -> float:
        return self.n_accepted / self.n_steps if self.n_steps else 0.0

    def to_dict(self) -> dict:
        return {
            "n_steps": self.n_steps,
            "n_accepted": self.n_accepted,
            "acceptance_rate": self.acceptance_rate,
            "final_phi": self.final_phi,
            "peak_phi": self.peak_phi,
            "n_emergence_events": len(self.emergence_events),
            "elapsed_s": self.elapsed_s,
        }


# ---------------------------------------------------------------------------
# Walker
# ---------------------------------------------------------------------------

class ConsciousnessEmergence:
    """
    Metropolis-Hastings walker over stochastic matrices, guided by Phi.

    Parameters
    ----------
    n_states:
        Size of the square transition matrix.
    emergence_threshold:
        Phi value above which a step is counted as "high-phi".
    min_consecutive:
        Minimum number of successive high-phi steps that constitute an
        EmergenceEvent.
    temperature:
        Metropolis temperature.  High → accepts more downhill moves.
        Lower → greedier ascent.  Anneal with :meth:`run`'s *anneal_factor*.
    dirichlet_alpha:
        Concentration parameter for the Dirichlet proposal on each row.
        Smaller → larger perturbations.
    seed:
        RNG seed for reproducibility.
    """

    def __init__(
        self,
        n_states: int = 4,
        emergence_threshold: float = 0.5,
        min_consecutive: int = 3,
        temperature: float = 1.0,
        dirichlet_alpha: float = 5.0,
        seed: Optional[int] = None,
    ):
        if n_states < 2:
            raise ValueError("n_states must be ≥ 2")
        if emergence_threshold <= 0:
            raise ValueError("emergence_threshold must be > 0")

        self.n_states = n_states
        self.emergence_threshold = emergence_threshold
        self.min_consecutive = min_consecutive
        self.temperature = temperature
        self.dirichlet_alpha = dirichlet_alpha
        self.rng = np.random.default_rng(seed)
        self._phi_calc = PhiCalculator()

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _random_stochastic(self) -> np.ndarray:
        """Uniform random stochastic matrix (Dirichlet rows)."""
        rows = [self.rng.dirichlet(np.ones(self.n_states)) for _ in range(self.n_states)]
        return np.array(rows, dtype=np.float64)

    def _propose(self, current: np.ndarray) -> np.ndarray:
        """
        Perturb one random row using a Dirichlet draw centred on the current
        row (concentration = dirichlet_alpha * current_row).
        """
        proposed = current.copy()
        row_idx = self.rng.integers(0, self.n_states)
        alpha = self.dirichlet_alpha * current[row_idx] + 1e-6
        proposed[row_idx] = self.rng.dirichlet(alpha)
        return proposed

    def _accept(self, phi_current: float, phi_proposed: float, temperature: float) -> bool:
        """Metropolis acceptance for *maximising* Phi."""
        delta = phi_proposed - phi_current
        if delta >= 0:
            return True
        if temperature <= 0:
            return False
        return bool(self.rng.random() < np.exp(delta / temperature))

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def step_iter(
        self,
        initial_matrix: Optional[np.ndarray] = None,
        anneal_factor: float = 1.0,
    ) -> Iterator[WalkerStep]:
        """
        Infinite generator of :class:`WalkerStep` objects.

        Args:
            initial_matrix: Starting matrix (random if None).
            anneal_factor:  Multiply temperature by this after each step.
                            1.0 = isothermal, <1.0 = simulated annealing.

        Yields:
            WalkerStep for each MCMC proposal.
        """
        current = (
            self._phi_calc.validate(initial_matrix)
            if initial_matrix is not None
            else self._random_stochastic()
        )
        phi_current = self._phi_calc.compute(current)
        temperature = self.temperature
        step = 0

        while True:
            t0 = time.perf_counter()
            proposed = self._propose(current)
            phi_proposed = self._phi_calc.compute(proposed)
            accepted = self._accept(phi_current, phi_proposed, temperature)

            if accepted:
                current = proposed
                phi_current = phi_proposed

            temperature = max(temperature * anneal_factor, 1e-6)
            elapsed = time.perf_counter() - t0

            yield WalkerStep(
                step=step,
                phi=phi_current,
                accepted=accepted,
                matrix=current.copy(),
                elapsed_s=elapsed,
            )
            step += 1

    def run(
        self,
        n_steps: int = 1000,
        initial_matrix: Optional[np.ndarray] = None,
        anneal_factor: float = 1.0,
        callback=None,
    ) -> WalkResult:
        """
        Run the MCMC walk for *n_steps* steps.

        Args:
            n_steps:        Total number of MCMC proposals.
            initial_matrix: Starting matrix (random if None).
            anneal_factor:  Temperature decay per step (1.0 = no annealing).
            callback:       Optional callable(WalkerStep) called each step.

        Returns:
            :class:`WalkResult` with full summary and emergence events.
        """
        phi_trace: List[float] = []
        emergence_events: List[EmergenceEvent] = []
        n_accepted = 0
        consecutive = 0
        event_start: Optional[int] = None
        peak_phi_in_event = 0.0
        peak_phi_overall = 0.0
        matrix_at_event_start: Optional[np.ndarray] = None

        t_start = time.perf_counter()

        for ws in self.step_iter(initial_matrix=initial_matrix, anneal_factor=anneal_factor):
            if ws.step >= n_steps:
                break

            phi_trace.append(ws.phi)
            if ws.accepted:
                n_accepted += 1
            if ws.phi > peak_phi_overall:
                peak_phi_overall = ws.phi

            if callback is not None:
                callback(ws)

            # Emergence detection
            if ws.phi >= self.emergence_threshold:
                if consecutive == 0:
                    event_start = ws.step
                    matrix_at_event_start = ws.matrix.copy()
                    peak_phi_in_event = ws.phi
                else:
                    peak_phi_in_event = max(peak_phi_in_event, ws.phi)
                consecutive += 1
            else:
                if consecutive >= self.min_consecutive and event_start is not None:
                    emergence_events.append(EmergenceEvent(
                        first_step=event_start,
                        last_step=ws.step - 1,
                        peak_phi=peak_phi_in_event,
                        threshold=self.emergence_threshold,
                        matrix_snapshot=matrix_at_event_start,  # type: ignore[arg-type]
                        consecutive_count=consecutive,
                    ))
                    log.info(
                        "Emergence event: steps %d-%d, peak_phi=%.4f, consecutive=%d",
                        event_start, ws.step - 1, peak_phi_in_event, consecutive,
                    )
                consecutive = 0
                event_start = None

        # Flush any open event at end of run
        if consecutive >= self.min_consecutive and event_start is not None:
            emergence_events.append(EmergenceEvent(
                first_step=event_start,
                last_step=n_steps - 1,
                peak_phi=peak_phi_in_event,
                threshold=self.emergence_threshold,
                matrix_snapshot=matrix_at_event_start,  # type: ignore[arg-type]
                consecutive_count=consecutive,
            ))

        elapsed = time.perf_counter() - t_start
        final_phi = phi_trace[-1] if phi_trace else 0.0

        return WalkResult(
            n_steps=n_steps,
            n_accepted=n_accepted,
            final_phi=final_phi,
            peak_phi=peak_phi_overall,
            emergence_events=emergence_events,
            phi_trace=phi_trace,
            elapsed_s=elapsed,
        )


# ---------------------------------------------------------------------------
# CLI demo
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    import json
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    walker = ConsciousnessEmergence(
        n_states=4,
        emergence_threshold=0.4,
        min_consecutive=5,
        temperature=1.5,
        dirichlet_alpha=4.0,
        seed=0,
    )

    print("Running 500-step MCMC walk (n_states=4, threshold=0.4) …")
    result = walker.run(n_steps=500, anneal_factor=0.999)

    print(json.dumps(result.to_dict(), indent=2))
    if result.emergence_events:
        print(f"\n{len(result.emergence_events)} emergence event(s) detected.")
        for ev in result.emergence_events:
            print(f"  steps {ev.first_step}-{ev.last_step}  peak_phi={ev.peak_phi:.4f}  consecutive={ev.consecutive_count}")
    else:
        print("\nNo emergence events (try lowering the threshold).")
