---
title: MCMC Consciousness Lab
emoji: 🧠
colorFrom: purple
colorTo: pink
sdk: static
pinned: false
short_description: Metropolis-Hastings random walk maze navigation
---

# 🧠 MCMC Consciousness Lab: Conductance

An interactive visualization of **Markov Chain Monte Carlo (MCMC)** random walk dynamics, exploring how "blind" random walks compare to "guided" Metropolis-Hastings sampling through maze structures.

## 🎮 How to Use

### Main Views
- **GRID (Left)**: The maze structure with walker(s). Green = Start, Red = Target
- **FLOW (Center)**: Emergent vector field showing aggregate movement patterns
- **PROXIMITY (Right)**: Real-time distance-to-target metric over time

### Interactive Controls

**Click to Reposition:**
- **Left Click**: Move the START position (green)
- **Right Click** (or Shift+Click): Move the TARGET position (red)

**Presets:**
- **OFFLINE (Blind)**: Pure random walk with β=0 - walker has no knowledge of the goal
- **ONLINE (Guided)**: Metropolis-Hastings with β=1.5 - moves toward target are favored

**Parameters:**
| Control | Description |
|---------|-------------|
| Structure | Maze topology: Random maze, Bottleneck, or Filament/Dumbbell |
| Grid Density | Size of the maze grid (21-101 cells) |
| Heuristic_Beta | MCMC temperature parameter - higher = more goal-directed |
| Processing Cycles | Simulation speed (1/10x slowmo to 90x fast) |
| Trail_Fade | Visual persistence of walker trails |

**Modes:**
- **FOG_PROTOCOL**: Only reveals areas the walker has visited
- **SWARM**: Run 100 parallel walkers simultaneously

## 🔬 The Science

This demo illustrates key concepts from computational neuroscience and statistical physics:

### Metropolis-Hastings Algorithm
When β > 0, the walker uses the Metropolis acceptance criterion:
- **Accept ratio** = exp(-β × ΔDistance)
- Moves toward the target (ΔDistance < 0) are always accepted
- Moves away may be rejected probabilistically

### Conductance & Bottlenecks
The "Bottleneck" structure demonstrates how narrow passages in state space create **low conductance** regions - analogous to phase transitions in consciousness theories (IIT, GNW).

### Emergent Flow Fields
The center panel shows how individual random steps aggregate into coherent macro-scale "currents" - demonstrating emergence from microscopic chaos.

## 📊 Metrics

- **Cycle Count**: Total simulation steps (or active walkers in swarm mode)
- **System Entropy**: Information-theoretic measure of state distribution
- **Causal Power**: Displacement efficiency relative to steps taken

## 🧬 Connection to Consciousness Research

This visualization models concepts from:
- **Integrated Information Theory (IIT)**: System entropy and causal power
- **Global Neuronal Workspace**: Information flow through bottlenecks
- **Anesthesia research**: β=0 (offline) vs β>0 (online) processing modes

---

*Part of the Harmonic Field Consciousness research project*
