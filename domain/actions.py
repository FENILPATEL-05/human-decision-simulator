"""
Domain layer: Actions available to the agent.

Defines the set of executable actions and their deterministic effects on
the AgentState.  Effects are modelled as additive deltas so they compose
naturally inside the agent loop.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Dict

from domain.state import AgentState


class ActionType(str, Enum):
    """All actions the agent can perform in a simulation step."""

    STUDY = "study"
    REST = "rest"
    EAT = "eat"


@dataclass(frozen=True)
class ActionEffect:
    """Immutable description of how one action mutates the agent state.

    Deltas are applied additively; positive values increase the variable,
    negative values decrease it.  After application the state is clamped
    to [0, 100].

    Attributes:
        energy_delta: Change applied to ``AgentState.energy``.
        stress_delta: Change applied to ``AgentState.stress``.
        hunger_delta: Change applied to ``AgentState.hunger``.
        description:  Human-readable explanation of the effect.
    """

    energy_delta: float = 0.0
    stress_delta: float = 0.0
    hunger_delta: float = 0.0
    description: str = ""


# ---------------------------------------------------------------------------
# World knowledge: how each action affects the internal state
# ---------------------------------------------------------------------------

ACTION_EFFECTS: Dict[ActionType, ActionEffect] = {
    ActionType.STUDY: ActionEffect(
        energy_delta=-10.0,
        stress_delta=+15.0,
        hunger_delta=+8.0,
        description=(
            "Studying drains physical energy, raises cognitive stress, "
            "and slowly increases hunger."
        ),
    ),
    ActionType.REST: ActionEffect(
        energy_delta=+20.0,
        stress_delta=-20.0,
        hunger_delta=+5.0,
        description=(
            "Resting restores energy and significantly reduces stress; "
            "metabolism keeps hunger slowly rising."
        ),
    ),
    ActionType.EAT: ActionEffect(
        energy_delta=+10.0,
        stress_delta=-5.0,
        hunger_delta=-30.0,
        description=(
            "Eating satisfies hunger strongly and grants a mild energy boost "
            "with slight stress relief."
        ),
    ),
}


def apply_action(action: ActionType, state: AgentState) -> AgentState:
    """Apply *action* to *state* and return a new, clamped ``AgentState``.

    The source state is **not** mutated.  The returned state has its ``step``
    counter incremented and its ``timestamp`` refreshed by the caller via the
    agent loop.

    Args:
        action: The action selected by the decision engine.
        state:  The current agent state (read-only).

    Returns:
        A new ``AgentState`` with deltas applied and values clamped.
    """
    import time

    effect = ACTION_EFFECTS[action]
    new_state = state.clone()
    new_state.energy += effect.energy_delta
    new_state.stress += effect.stress_delta
    new_state.hunger += effect.hunger_delta
    new_state.step += 1
    new_state.timestamp = time.time()
    new_state.clamp()
    return new_state
