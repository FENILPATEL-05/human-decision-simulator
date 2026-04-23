"""
Application layer: Port interfaces (dependency-inversion protocols).

Following the Ports-and-Adapters (Hexagonal Architecture) pattern, this
module defines abstract *ports* that the application layer depends on.
Concrete *adapters* (infrastructure implementations) must satisfy these
structural interfaces — checked at runtime by ``isinstance(obj, Port)``
or, where performance matters, implicitly via ``typing.Protocol``.

Ports defined here:
    ``ReasoningPort``  — what the decision engine needs from a NARS backend.
    ``FeedbackPort``   — what the feedback service needs from a NARS backend.
    ``LoggerPort``     — structural interface for any standard Python logger.

Why Protocols (not ABCs)?
    ``typing.Protocol`` enables *structural sub-typing*: any object that
    implements the required methods satisfies the port, even without explicit
    inheritance.  That makes it trivial to swap in mock implementations in
    tests without touching production code.
"""

from __future__ import annotations

from typing import Dict, List, Protocol, runtime_checkable


# ---------------------------------------------------------------------------
# Reasoning port
# ---------------------------------------------------------------------------


@runtime_checkable
class ReasoningPort(Protocol):
    """Port that the ``DecisionEngine`` depends on.

    Any object exposing these four methods satisfies this protocol, whether
    it wraps OpenNARS, the Python engine, or a test double.
    """

    def reset_episodic(self) -> None:
        """Clear state-derived beliefs; retain rule-knowledge beliefs."""
        ...

    def inject(self, narsese: str) -> None:
        """Inject one Narsese sentence into the belief base."""
        ...

    def run_cycles(self, n: int | None = None) -> List[str]:
        """Execute *n* inference cycles; return derived-belief log lines."""
        ...

    def get_action_scores(
        self, goal_priorities: Dict[str, float]
    ) -> Dict[str, float]:
        """Return desirability score for each action name."""
        ...

    def get_derived_log(self) -> List[str]:
        """Return all inferences derived so far."""
        ...


# ---------------------------------------------------------------------------
# Feedback port
# ---------------------------------------------------------------------------


@runtime_checkable
class FeedbackPort(Protocol):
    """Port that the ``FeedbackService`` depends on.

    A narrower view of the NARS backend — only belief injection is needed
    for sending reinforcement signals.
    """

    def inject(self, narsese: str) -> None:
        """Inject one Narsese sentence into the belief base."""
        ...


# ---------------------------------------------------------------------------
# Decision engine port (for AgentLoop)
# ---------------------------------------------------------------------------


@runtime_checkable
class DecisionPort(Protocol):
    """Port that ``AgentLoop`` depends on for decision-making.

    Decouples the orchestration layer from the concrete ``DecisionEngine``
    implementation, enabling easy substitution in tests.
    """

    def decide(
        self,
        state: object,
        goals: object,
        reasoning_cycles: int | None = None,
    ) -> tuple:
        """Return (ActionType, confidence: float, scores: Dict[str, float])."""
        ...

    def explain(self, state: object, goals: object) -> List[str]:
        """Return NARS inference traces for the last decision cycle."""
        ...
