"""
Application layer: Feedback module.

After the agent executes an action and the state changes, this module
sends *reinforcement signals* back to NARS in the form of revised beliefs.

The feedback mechanism implements a simplified version of NARS's
procedural learning: if an action produced a *good* outcome it injects a
positive belief with a higher confidence; a *bad* outcome injects a
negative belief (lower frequency).  Over successive steps NARS performs
revision and gradually updates its world model.
"""

from __future__ import annotations

from application.ports import FeedbackPort
from domain.actions import ActionType
from domain.exceptions import FeedbackError
from domain.goals import GoalSet
from domain.state import AgentState
from infrastructure.logging.logger import get_logger

logger = get_logger("feedback")

_MIN_FEEDBACK_CONF = 0.50
_MAX_FEEDBACK_CONF = 0.95


class FeedbackService:
    """Sends reinforcement signals back to NARS after each executed action.

    Depends on ``FeedbackPort`` — any object that exposes ``inject(narsese)``
    qualifies, making this class trivially testable with a simple mock.
    """

    def __init__(self, port: FeedbackPort) -> None:
        if not isinstance(port, FeedbackPort):
            raise TypeError(
                f"Expected a FeedbackPort, got {type(port).__name__}. "
                "The port must implement inject(narsese: str) -> None."
            )
        self._port = port

    def send(
        self,
        action: ActionType,
        prev_state: AgentState,
        new_state: AgentState,
        goals: GoalSet,
    ) -> None:
        """Compute outcome quality and inject reinforcement beliefs into NARS.

        Args:
            action:     The action that was executed this step.
            prev_state: Agent state *before* the action.
            new_state:  Agent state *after* the action.
            goals:      Current goal set.

        Raises:
            FeedbackError: If the NARS injection fails.
        """
        outcome_score = _compute_outcome(prev_state, new_state, goals)
        try:
            _inject_feedback(self._port, action, outcome_score)
        except FeedbackError:
            raise
        except Exception as exc:
            raise FeedbackError(action.value, str(exc)) from exc


# ---------------------------------------------------------------------------
# Backward-compatible module-level shim (used by legacy call sites)
# ---------------------------------------------------------------------------

def send_feedback(
    nars: FeedbackPort,
    action: ActionType,
    prev_state: AgentState,
    new_state: AgentState,
    goals: GoalSet,
) -> None:
    """Thin wrapper kept for backward compatibility.

    Prefer constructing a ``FeedbackService`` instance directly.
    """
    FeedbackService(nars).send(action, prev_state, new_state, goals)


# ---------------------------------------------------------------------------
# Outcome computation
# ---------------------------------------------------------------------------


def _compute_outcome(
    prev: AgentState,
    new: AgentState,
    goals: GoalSet,
) -> float:
    """Compute a normalised outcome score in [-1, +1].

    Positive = the state improved toward goal satisfaction.
    Negative = the state deteriorated.

    Health composite:
        h = (energy + (100 - stress) + (100 - hunger)) / 300
    """
    h_prev = (prev.energy + (100.0 - prev.stress) + (100.0 - prev.hunger)) / 300.0
    h_new = (new.energy + (100.0 - new.stress) + (100.0 - new.hunger)) / 300.0
    delta_health = h_new - h_prev

    # Weight toward health vs. exam based on goal priorities
    health_goal = goals.goals.get(
        next(
            (k for k in goals.goals if k.value == "maintain_health"),
            list(goals.goals.keys())[0],
        )
    )
    health_priority = health_goal.priority if health_goal else 0.7
    exam_priority = 1.0 - health_priority

    # For STUDY: reward when deadline is high; for REST/EAT: reward health
    # We normalise to [-1, +1]
    score = delta_health * health_priority
    # Deadline urgency bonus: studying under high deadline is intrinsically good
    if new.deadline.urgency_score > 0.7 and prev.step == new.step - 1:
        from domain.actions import ActionType as AT

        if goals.goals:
            pass  # already captured by goal priorities

    return max(-1.0, min(1.0, score * 5.0))  # scale small deltas


# ---------------------------------------------------------------------------
# Belief injection
# ---------------------------------------------------------------------------


def _inject_feedback(
    nars: FeedbackPort,
    action: ActionType,
    outcome: float,
) -> None:
    """Build and inject a feedback Narsese sentence.

    Positive outcome  → ``<action --> good_outcome>. %1.00;c%``
    Negative outcome  → ``<action --> good_outcome>. %0.10;c%``
    Neutral outcome   → no injection (nothing to revise).

    The confidence *c* scales with the magnitude of the outcome so that
    strong outcomes cause stronger belief revisions.
    """
    if abs(outcome) < 0.05:
        # Outcome too small to update beliefs meaningfully
        logger.debug("Feedback: outcome %.3f ≈ 0, skipping injection.", outcome)
        return

    magnitude = abs(outcome)
    confidence = round(
        min(_MAX_FEEDBACK_CONF, _MIN_FEEDBACK_CONF + magnitude * 0.4), 2
    )

    if outcome > 0:
        freq = 1.0
        label = "good_outcome"
    else:
        freq = 0.1
        label = "good_outcome"

    sentence = (
        f"<{action.value} --> [{label}]>. %{freq:.2f};{confidence:.2f}%"
    )
    nars.inject(sentence)

    logger.info(
        "Feedback injected: action=%s outcome=%.3f sentence=%s",
        action.value,
        outcome,
        sentence,
    )
