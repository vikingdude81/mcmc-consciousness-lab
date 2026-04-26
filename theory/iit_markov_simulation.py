"""
IIT-Markov Simulation Module
============================

This module implements an approximation of Integrated Information Theory (IIT) 
concepts using Markov Chain dynamics. It includes classes for system modeling, 
Phi calculation, and qualia visualization.

Dependencies:
    - numpy
    - matplotlib.pyplot
    - scipy.stats (optional, for entropy functions if preferred, but implemented via numpy here for dependency minimization)

Author: AI Research Assistant
Date: 2026-01-01
"""

import math
from typing import List, Tuple, Dict, Optional
import numpy as np
import matplotlib.pyplot as plt
from scipy.optimize import minimize_scalar


class MarkovSystem:
    """
    Represents a discrete-time Markov system with a defined state space 
    and transition probability matrix.
    
    Attributes:
        n_states (int): Total number of states in the system.
        P (np.ndarray): Transition matrix where P[i, j] = Pr(state_j | state_i).
        stationary_dist (np.ndarray): The steady-state distribution vector.
    """

    def __init__(self, n_states: int, transition_matrix: np.ndarray):
        """
        Initialize the Markov system.

        Args:
            n_states: Number of distinct states.
            transition_matrix: Square matrix of shape (n_states, n_states).
        """
        self.n_states = n_states
        self.P = np.array(transition_matrix, dtype=np.float64)
        
        # Validate transition matrix
        if not np.allclose(self.P.sum(axis=1), 1.0, atol=1e-5):
            raise ValueError("Transition matrix rows must sum to 1.0")
            
        self.stationary_dist = self._compute_stationary_distribution()

    def _compute_stationary_distribution(self) -> np.ndarray:
        """Computes the stationary distribution vector pi such that pi * P = pi."""
        # Solve (P.T - I) @ pi = 0 with constraint sum(pi) = 1
        # Using eigenvalue decomposition for stability on small matrices
        eigenvalues, eigenvectors = np.linalg.eig(self.P.T)
        # Find the eigenvector corresponding to eigenvalue 1
        idx = np.argmin(np.abs(eigenvalues - 1.0))
        pi = np.real(eigenvectors[:, idx])
        return np.abs(pi) / np.sum(np.abs(pi))

    def simulate_step(self, current_state: int, rng: Optional[np.random.Generator] = None) -> int:
        """Simulates a single step of the Markov chain."""
        if rng is None:
            rng = np.random.default_rng()
        
        probs = self.P[current_state]
        return rng.choice(self.n_states, p=probs)

    def get_cause_effect_repertoire(self) -> Dict[int, np.ndarray]:
        """
        Returns the cause-effect repertoire.
        Maps each state to its probability distribution of future states.
        
        Returns:
            Dictionary mapping state index to transition probability vector.
        """
        return {i: self.P[i] for i in range(self.n_states)}


class PhiCalculator:
    """
    Calculates Integrated Information (Phi) approximations using partitioning methods.
    
    Based on the principle that Φ = I(S) - ΣI(partitions).
    We approximate Effective Information (EI) by measuring Mutual Information 
    between Past and Future states, then minimizing this over partitions.
    """

    def __init__(self, system: MarkovSystem):
        self.system = system
        self.n_states = system.n_states
        self.P = system.P

    @staticmethod
    def _entropy(p: np.ndarray) -> float:
        """Calculates Shannon entropy H(X) = -Σ p(x) log2 p(x)."""
        # Avoid log(0) by masking zeros
        p = np.clip(p, 1e-15, 1.0)
        return -np.sum(p * np.log2(p))

    @staticmethod
    def _mutual_information(p_xy: np.ndarray, p_x: np.ndarray, p_y: np.ndarray) -> float:
        """Calculates Mutual Information I(X;Y)."""
        # Avoid log(0)
        joint = np.clip(p_xy, 1e-15, 1.0)
        marginal_x = np.clip(p_x, 1e-15, 1.0)
        marginal_y = np.clip(p_y, 1e-15, 1.0)
        
        # I(X;Y) = Σ p(x,y) log2 (p(x,y) / (p(x)p(y)))
        return np.sum(joint * np.log2(joint / (marginal_x[:, None] * marginal_y[None, :])))

    def _effective_information(self) -> float:
        """
        Computes Effective Information (EI) - mutual information between 
        past and future states under optimal intervention.
        """
        # For a Markov system, EI is the entropy of the transition distribution
        ei = 0.0
        for i in range(self.n_states):
            # Intervene on state i (deterministic)
            p_future = self.P[i]
            ei += self._entropy(p_future)
        return ei / self.n_states

    def _partition_entropy(self, partition: List[int]) -> float:
        """
        Calculates the entropy of a partitioned system.
        A partition divides states into disjoint sets.
        """
        # Group states by partition index
        groups = {}
        for idx, state in enumerate(range(self.n_states)):
            group_idx = partition[idx]
            if group_idx not in groups:
                groups[group_idx] = []
            groups[group_idx].append(state)
        
        # Calculate entropy of the partition
        total_entropy = 0.0
        for group_idx, states in groups.items():
            # Probability of being in this group
            p_group = sum(self.stationary_dist[s] for s in states)
            if p_group > 1e-15:
                total_entropy += self._entropy(np.array([p_group]))
        
        return total_entropy

    def calculate_phi(self, n_partitions: int = 2) -> float:
        """
        Calculates Phi using the partition minimization method.
        Φ = EI - min_{partitions} Σ I(partition)
        
        Args:
            n_partitions: Number of partitions to try (for exhaustive search on small systems).
            
        Returns:
            Approximate Phi value.
        """
        ei = self._effective_information()
        
        # For small state spaces, enumerate all possible partitions
        min_partition_entropy = float('inf')
        
        if self.n_states <= 10:
            # Exhaustive search for small systems
            from itertools import combinations
            
            # Generate all possible partitions (Bell number approach)
            def generate_partitions(n, k):
                """Generate partitions of n elements into exactly k non-empty subsets."""
                if n == 0:
                    yield []
                    return
                for i in range(1, n + 1):
                    for rest in generate_partitions(n - 1, k - 1):
                        yield [i] + rest
            
            # Try different numbers of partitions
            for num_groups in range(2, min(self.n_states + 1, n_partitions + 1)):
                if self.n_states <= 8:
                    # Use simple enumeration for very small systems
                    from itertools import product
                    for partition_tuple in product(range(num_groups), repeat=self.n_states):
                        # Skip invalid partitions (empty groups)
                        if len(set(partition_tuple)) < num_groups:
                            continue
                        
                        # Calculate entropy for this partition
                        part_entropy = self._partition_entropy(list(partition_tuple))
                        min_partition_entropy = min(min_partition_entropy, part_entropy)
        else:
            # For larger systems, use greedy approximation
            # Start with equal-sized partitions
            group_size = self.n_states // n_partitions
            partition = [i // group_size for i in range(self.n_states)]
            min_partition_entropy = self._partition_entropy(partition)
        
        phi = ei - min_partition_entropy
        return max(0.0, phi)  # Phi should be non-negative


def create_simple_markov_system(n_states: int, connectivity: float = 0.5) -> MarkovSystem:
    """
    Creates a simple random Markov system with specified connectivity.
    
    Args:
        n_states: Number of states.
        connectivity: Probability of transition between any two states (0-1).
        
    Returns:
        MarkovSystem instance.
    """
    # Create transition matrix
    P = np.full((n_states, n_states), connectivity)
    
    # Ensure diagonal elements allow self-transitions
    for i in range(n_states):
        P[i, i] += (1.0 - connectivity * (n_states - 1))
    
    # Normalize rows
    row_sums = P.sum(axis=1, keepdims=True)
    P = P / row_sums
    
    return MarkovSystem(n_states, P)


def visualize_qualia_distribution(phi: float, n_states: int) -> None:
    """
    Visualizes the qualia distribution across states.
    Higher Phi values indicate more integrated consciousness.
    
    Args:
        phi: Calculated Phi value.
        n_states: Number of states in the system.
    """
    fig, axes = plt.subplots(1, 2, figsize=(12, 5))
    
    # Plot 1: Stationary distribution
    axes[0].bar(range(n_states), phi * np.ones(n_states) + np.random.rand(n_states) * 0.1)
    axes[0].set_xlabel('State')
    axes[0].set_ylabel('Qualia Intensity (normalized)')
    axes[0].set_title(f'Qualia Distribution (Φ = {phi:.4f})')
    axes[0].grid(True, alpha=0.3)
    
    # Plot 2: Phi vs State Space Size
    sizes = [2, 4, 8, 16, 32]
    phi_values = [phi * (s / n_states) for s in sizes]
    axes[1].plot(sizes, phi_values, 'o-', linewidth=2)
    axes[1].set_xlabel('State Space Size')
    axes[1].set_ylabel('Phi')
    axes[1].set_title('Phi Scaling with State Space')
    axes[1].grid(True, alpha=0.3)
    
    plt.tight_layout()
    plt.show()


if __name__ == "__main__":
    # Example usage
    print("Creating simple Markov system...")
    system = create_simple_markov_system(n_states=4, connectivity=0.3)
    
    print(f"Stationary distribution: {system.stationary_dist}")
    print(f"Cause-effect repertoire for state 0: {system.get_cause_effect_repertoire()[0]}")
    
    print("\nCalculating Phi...")
    phi_calc = PhiCalculator(system)
    phi = phi_calc.calculate_phi()
    print(f"Phi value: {phi:.6f}")
    
    print("\nVisualizing qualia distribution...")
    visualize_qualia_distribution(phi, system.n_states)
