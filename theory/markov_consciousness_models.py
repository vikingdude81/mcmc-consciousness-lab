"""
markov_consciousness_models.py

Module implementing basic Markovian models of consciousness concepts.
Designed for the 'consciousness-emergence-agi' project research phase.

Intended Path: E:\\consciousness-emergence-agi\\src\\markov_consciousness_models.py

References:
    - Tononi, G. (2008). "Integration of information and the unity of consciousness."
      In The Oxford Handbook of Philosophy of Consciousness.
    - Dehaene, S., et al. (2011). "Consciousness and global workspace theory."
      Trends in Cognitive Sciences.
    - Friston, K. (2010). "The free energy principle: a unified brain theory?"
      Nature Reviews Neuroscience.
"""

import numpy as np
from dataclasses import dataclass, field
from typing import List, Dict, Optional, Tuple, Union
from enum import Enum


# ==============================================================================
# 1. MarkovConsciousnessState
# ==============================================================================

@dataclass(frozen=True)
class MarkovConsciousnessState:
    """
    Represents a conscious state as a node in a Markov chain.
    
    Attributes:
        state_id: Unique identifier for the state (e.g., 'alpha', 'beta').
        probability_distribution: Vector of probabilities for transitioning to 
                                  other states (sums to 1).
        qualia_vector: High-dimensional vector representing subjective experience 
                       (IIT Qualia Space).
        workspace_accessibility: Float [0, 1] indicating likelihood of entering 
                                 global workspace (GWT).
    """
    state_id: str
    probability_distribution: np.ndarray = field(default_factory=lambda: np.array([0.0]))
    qualia_vector: np.ndarray = field(default_factory=lambda: np.zeros(768))
    workspace_accessibility: float = 0.0

    def __post_init__(self):
        # Ensure probability distribution is normalized
        if self.probability_distribution.ndim == 1:
            dist = np.array(self.probability_distribution)
            if not np.isclose(dist.sum(), 1.0, atol=1e-5):
                dist = dist / dist.sum()
            object.__setattr__(self, 'probability_distribution', dist)
        
        # Ensure qualia vector is normalized for similarity comparison
        qv = np.array(self.qualia_vector)
        if np.linalg.norm(qv) > 0:
            qv = qv / np.linalg.norm(qv)
        object.__setattr__(self, 'qualia_vector', qv)

    def get_effective_information(self) -> float:
        """
        Calculate a simplified effective information metric.
        
        Based on IIT principles where higher integration leads to higher 
        effective information (Tononi 2008).
        
        Returns:
            float: Approximate effective information value.
        """
        # Simplified heuristic: Higher workspace accessibility + unique qualia norm
        return self.workspace_accessibility * np.linalg.norm(self.qualia_vector)


# ==============================================================================
# 2. IntegratedInformationMDP
# ==============================================================================

class IntegratedInformationMDP:
    """
    Implements basic φ (Phi) calculation for small networks using IIT min-cut logic.
    
    This class approximates the Integrated Information Theory measure by 
    evaluating the information loss when partitioning a system into subsets.
    
    References:
        - Tononi, G. (2008). Integration of information and the unity of consciousness.
    """

    def __init__(self, states: List[MarkovConsciousnessState], adjacency_matrix: Optional[np.ndarray] = None):
        """
        Initialize the MDP with conscious states and connectivity.
        
        Args:
            states: List of MarkovConsciousnessState objects.
            adjacency_matrix: NxN matrix representing causal connectivity 
                              between states (0-1). If None, a
... (truncated, 14749 chars total)