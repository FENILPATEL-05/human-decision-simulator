"""
Application layer: Perception module.

Translates raw ``AgentState`` values into Narsese belief sentences that
NARS can reason over.  The module also exposes salience weights that help
the decision engine break ties when NARS scores are nearly equal.
"""

from __future__ import annotations

from typing import Dict, List, Tuple

from domain.state import AgentState, DeadlineLevel

# ---------------------------------------------------------------------------
# Thresholds (calibrated on 0–100 scale)
# ---------------------------------------------------------------------------

ENERGY_LOW: float = 35.0       # Energy below this ⟹ need_rest
ENERGY_MEDIUM: float = 65.0    # Energy between low and medium = adequate
STRESS_HIGH: float = 65.0      # Stress above this ⟹ need_rest
HUNGER_HIGH: float = 60.0      # Hunger above this ⟹ need_food
HUNGER_CRITICAL: float = 80.0  # Hunger at critical ⟹ immediate eat


def state_to_narsese(state: AgentState) -> List[str]:
    """Convert agent state into a list of Narsese belief sentences.

    Each string is a well-formed Narsese sentence of the form::

        <subject --> predicate>. %frequency;confidence%

    The returned sentences encode *what is currently true* about the agent's
    internal status so that NARS can chain them with its rule base.

    Args:
        state: Current agent state (read-only).

    Returns:
        List of Narsese belief strings ordered from most salient to least.
    """
    sentences: List[str] = []

    # --- Energy beliefs ---
    if state.energy < ENERGY_LOW:
        sentences.append("<{self} --> [energy_low]>. %1.00;0.95%")
        sentences.append("<energy_low --> need_rest>. %1.00;0.90%")
    elif state.energy < ENERGY_MEDIUM:
        sentences.append("<{self} --> [energy_medium]>. %1.00;0.85%")
    else:
        sentences.append("<{self} --> [energy_high]>. %1.00;0.90%")

    # --- Stress beliefs ---
    if state.stress > STRESS_HIGH:
        sentences.append("<{self} --> [stress_high]>. %1.00;0.90%")
        sentences.append("<stress_high --> need_rest>. %1.00;0.85%")
    else:
        sentences.append("<{self} --> [stress_normal]>. %1.00;0.80%")

    # --- Hunger beliefs ---
    if state.hunger > HUNGER_CRITICAL:
        sentences.append("<{self} --> [hunger_critical]>. %1.00;0.95%")
        sentences.append("<hunger_high --> need_food>. %1.00;0.95%")
    elif state.hunger > HUNGER_HIGH:
        sentences.append("<{self} --> [hunger_high]>. %1.00;0.90%")
        sentences.append("<hunger_high --> need_food>. %1.00;0.90%")
    else:
        sentences.append("<{self} --> [hunger_low]>. %1.00;0.85%")

    # --- Deadline beliefs ---
    _deadline_sentences(state.deadline, sentences)

    return sentences


def _deadline_sentences(
    level: DeadlineLevel, sentences: List[str]
) -> None:
    """Append deadline-related Narsese sentences in-place."""
    if level == DeadlineLevel.HIGH:
        sentences.append("<deadline --> [high_urgency]>. %1.00;0.92%")
        sentences.append("<deadline_high --> urgency>. %1.00;0.90%")
    elif level == DeadlineLevel.MEDIUM:
        sentences.append("<deadline --> [medium_urgency]>. %1.00;0.80%")
    else:
        sentences.append("<deadline --> [low_urgency]>. %1.00;0.75%")


def compute_salience_weights(state: AgentState) -> Dict[str, float]:
    """Compute normalised salience (0–1) for each primary need.

    Used by the decision engine to break ties when NARS desirability
    scores are too close to distinguish.

    Keys:
        ``rest_need``:  How urgently the agent needs rest.
        ``food_need``:  How urgently the agent needs to eat.
        ``study_need``: How suitable conditions are for studying.

    Args:
        state: Current agent state.

    Returns:
        Dict mapping need name to salience in [0, 1].
    """
    rest_from_energy = max(
        0.0, (ENERGY_LOW - state.energy) / ENERGY_LOW
    )
    rest_from_stress = max(
        0.0, (state.stress - STRESS_HIGH) / (100.0 - STRESS_HIGH)
    )
    food_need = max(
        0.0, (state.hunger - HUNGER_HIGH) / (100.0 - HUNGER_HIGH)
    )
    energy_ratio = max(0.0, (state.energy - ENERGY_LOW) / (100.0 - ENERGY_LOW))
    study_need = state.deadline.urgency_score * energy_ratio

    return {
        "rest_need": min(1.0, max(rest_from_energy, rest_from_stress)),
        "food_need": min(1.0, food_need),
        "study_need": min(1.0, study_need),
    }


def describe_state(state: AgentState) -> str:
    """Return a one-line human-readable summary of the agent state."""
    energy_label = (
        "CRITICAL" if state.energy < ENERGY_LOW
        else "low" if state.energy < ENERGY_MEDIUM
        else "ok"
    )
    stress_label = "HIGH" if state.stress > STRESS_HIGH else "normal"
    hunger_label = (
        "CRITICAL" if state.hunger > HUNGER_CRITICAL
        else "high" if state.hunger > HUNGER_HIGH
        else "ok"
    )
    return (
        f"energy={state.energy:.0f}({energy_label}), "
        f"stress={state.stress:.0f}({stress_label}), "
        f"hunger={state.hunger:.0f}({hunger_label}), "
        f"deadline={state.deadline.value}"
    )
