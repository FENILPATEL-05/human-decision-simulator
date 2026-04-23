"""
Application layer: Decision engine.

The decision engine orchestrates the full NARS-based reasoning pipeline:
  1. Reset episodic beliefs in NARS (keep world-knowledge rules).
  2. Inject perceptual Narsese sentences derived from the current state.
  3. Inject current goal sentences.
  4. Run NARS inference cycles.
  5. Read back action desirability scores.
  6. Apply salience-based tie-breaking.
  7. Return the winning action and a confidence score.
"""

from __future__ import annotations

from typing import Dict, List, Optional, Tuple

from application.perception import compute_salience_weights, state_to_narsese
from application.ports import ReasoningPort
from domain.actions import ActionType
from domain.exceptions import NARSInferenceError
from domain.goals import GoalSet
from domain.state import AgentState
from infrastructure.logging.logger import get_logger

logger = get_logger("decision_engine")

# How much salience can sway the final score if NARS scores are close.
# 0.35 gives physiological urgency enough weight to override NARS goal-seeking
# in critical states (e.g. energy=10 → rest wins over study).
_SALIENCE_BLEND_WEIGHT = 0.35

# Minimum NARS confidence threshold to use a score (below ⟹ random).
_MIN_SCORE_THRESHOLD = 0.0


def _build_goal_priorities(goals: GoalSet) -> Dict[str, float]:
    """Build a goal-name → priority dict consumed by the NARS interface."""
    return {
        goal.goal_type.value: goal.priority
        for goal in goals.goals.values()
        if goal.active
    }


class DecisionEngine:
    """Orchestrates NARS-based decision-making for a single step.

    Depends on ``ReasoningPort`` — any object satisfying that protocol is
    accepted, making the engine trivially testable with mock backends.

    The engine is stateless: it does not store state between calls.
    """

    def __init__(self, nars: ReasoningPort) -> None:
        if not isinstance(nars, ReasoningPort):
            raise TypeError(
                f"Expected a ReasoningPort, got {type(nars).__name__}. "
                "The NARS backend must implement reset_episodic, inject, "
                "run_cycles, get_action_scores, and get_derived_log."
            )
        self._nars: ReasoningPort = nars

    # ------------------------------------------------------------------
    # Public API
    # ------------------------------------------------------------------

    def decide(
        self,
        state: AgentState,
        goals: GoalSet,
        reasoning_cycles: Optional[int] = None,
    ) -> Tuple[ActionType, float, Dict[str, float]]:
        """Run one full NARS decision cycle and return the chosen action.

        The method performs these steps in order:
            1. Reset NARS episodic memory.
            2. Inject state perceptions.
            3. Inject goal sentences.
            4. Run inference.
            5. Compute action scores.
            6. Blend with salience weights.
            7. Return winner.

        Args:
            state:            Current agent state.
            goals:            Current goal set.
            reasoning_cycles: Override the engine default cycle count.

        Returns:
            Tuple of:
                - ``ActionType``: the chosen action.
                - ``float``: final confidence score (0–1).
                - ``Dict[str, float]``: per-action scores for logging.
        """
        # Step 1 — clear stale episodic beliefs
        self._nars.reset_episodic()

        # Step 2 — inject perceptual beliefs
        perceptions = state_to_narsese(state)
        for sentence in perceptions:
            self._nars.inject(sentence)
        logger.debug("Injected %d perceptual sentences", len(perceptions))

        # Step 3 — inject active goal directives
        for goal_sentence in goals.narsese_goals():
            self._nars.inject(goal_sentence)

        # Step 4 — run inference
        try:
            derived = self._nars.run_cycles(reasoning_cycles)
        except Exception as exc:
            cycles = reasoning_cycles or 0
            raise NARSInferenceError(cycles, str(exc)) from exc
        if derived:
            logger.debug("NARS derived %d conclusions", len(derived))

        # Step 5 — read raw action scores
        goal_priorities = _build_goal_priorities(goals)
        raw_scores = self._nars.get_action_scores(goal_priorities)

        # Step 6 — blend with salience for tie-breaking
        salience = compute_salience_weights(state)
        blended = _blend_scores(raw_scores, salience)

        # Step 7 — pick winner
        best_name = max(blended, key=lambda a: blended[a])
        confidence = blended[best_name]
        action = ActionType(best_name)

        logger.info(
            "Decision: action=%s confidence=%.3f",
            action.value,
            confidence,
            extra={
                "step": state.step,
                "scores": {k: round(v, 4) for k, v in blended.items()},
                "nars_raw": {k: round(v, 4) for k, v in raw_scores.items()},
            },
        )
        return action, confidence, blended

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def explain(
        self,
        state: AgentState,
        goals: GoalSet,
    ) -> List[str]:
        """Return a list of NARS inference traces for the last cycle.

        Useful for GUI display and debugging.
        """
        return self._nars.get_derived_log()


# ---------------------------------------------------------------------------
# Score blending logic
# ---------------------------------------------------------------------------


def _blend_scores(
    nars_scores: Dict[str, float],
    salience: Dict[str, float],
) -> Dict[str, float]:
    """Combine NARS desirability scores with perceptual salience weights.

    The salience map uses three keys that correspond to actions::

        rest_need  → rest
        food_need  → eat
        study_need → study

    The blend formula is:
        blended(a) = (1 - w) * nars(a) + w * salience(a)

    where w = ``_SALIENCE_BLEND_WEIGHT``.

    If all NARS scores are zero (engine produced no valid conclusions),
    the method falls back to pure salience ordering.
    """
    action_salience = {
        "study": salience.get("study_need", 0.0),
        "rest": salience.get("rest_need", 0.0),
        "eat": salience.get("food_need", 0.0),
    }

    all_zero = all(v == 0.0 for v in nars_scores.values())
    w = _SALIENCE_BLEND_WEIGHT if not all_zero else 1.0

    blended: Dict[str, float] = {}
    for action in ("study", "rest", "eat"):
        nars_val = nars_scores.get(action, 0.0)
        sal_val = action_salience[action]
        blended[action] = (1.0 - w) * nars_val + w * sal_val

    return blended
