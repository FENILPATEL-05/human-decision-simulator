"""
Domain layer: Agent goals and their satisfaction tracking.

Goals are the *motivational* layer of the agent: they determine what the
agent is trying to achieve and how urgently.  The application layer reads
goal states to bias NARS belief injection and to interpret reasoning results.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import Enum
from typing import Dict, List


class GoalType(str, Enum):
    """Named cognitive goals pursued by the agent."""

    PASS_EXAM = "pass_exam"
    MAINTAIN_HEALTH = "maintain_health"


@dataclass
class Goal:
    """A single cognitive goal with dynamic satisfaction tracking.

    Attributes:
        goal_type:    Identifier for this goal (maps to a Narsese term).
        priority:     Importance weight in [0, 1].  Higher = agent cares more.
        satisfaction: Current degree to which the goal is being met [0, 1].
        active:       Whether the goal is currently relevant.
    """

    goal_type: GoalType
    priority: float = 0.7
    satisfaction: float = 0.5
    active: bool = True

    # ------------------------------------------------------------------
    # Derived properties
    # ------------------------------------------------------------------

    @property
    def urgency(self) -> float:
        """Urgency = priority × unsatisfied fraction.

        Higher when a goal is important AND still unmet.
        """
        return self.priority * (1.0 - self.satisfaction) if self.active else 0.0

    def is_critical(self) -> bool:
        """Return True if the goal is high-priority and badly unsatisfied."""
        return self.active and self.priority > 0.6 and self.satisfaction < 0.4

    def to_narsese_goal(self) -> str:
        """Return a Narsese goal sentence (!) for this goal."""
        conf = round(0.7 + 0.2 * self.priority, 2)
        return f"<{self.goal_type.value} --> [goal]>! %1.00;{conf:.2f}%"


@dataclass
class GoalSet:
    """Container that manages the complete set of agent goals.

    Provides helpers to update satisfactions from the agent state and to
    query which goal is currently most urgent.
    """

    goals: Dict[GoalType, Goal]

    # ------------------------------------------------------------------
    # Factory
    # ------------------------------------------------------------------

    @classmethod
    def default(cls) -> GoalSet:
        """Create the default goal configuration."""
        return cls(
            goals={
                GoalType.PASS_EXAM: Goal(
                    goal_type=GoalType.PASS_EXAM,
                    priority=0.80,
                    satisfaction=0.50,
                ),
                GoalType.MAINTAIN_HEALTH: Goal(
                    goal_type=GoalType.MAINTAIN_HEALTH,
                    priority=0.70,
                    satisfaction=0.70,
                ),
            }
        )

    # ------------------------------------------------------------------
    # Updates
    # ------------------------------------------------------------------

    def update_from_state(
        self,
        energy: float,
        stress: float,
        hunger: float,
    ) -> None:
        """Recompute goal satisfaction scores from the current agent state.

        ``MAINTAIN_HEALTH`` satisfaction reflects the average of normalised
        energy, low-stress, and low-hunger scores.  ``PASS_EXAM`` is not
        automatically updated here — it is driven by higher-level simulation
        logic (e.g., deadline proximity and completed study sessions).

        Args:
            energy: Current energy level (0–100).
            stress: Current stress level (0–100).
            hunger: Current hunger level (0–100).
        """
        health_score = (
            energy / 100.0
            + (100.0 - stress) / 100.0
            + (100.0 - hunger) / 100.0
        ) / 3.0
        self.goals[GoalType.MAINTAIN_HEALTH].satisfaction = round(
            health_score, 3
        )

    # ------------------------------------------------------------------
    # Queries
    # ------------------------------------------------------------------

    def get_dominant_goal(self) -> Goal:
        """Return the goal with the highest current urgency score."""
        return max(self.goals.values(), key=lambda g: g.urgency)

    def to_list(self) -> List[Goal]:
        """Return all goals as a list (insertion order preserved)."""
        return list(self.goals.values())

    def narsese_goals(self) -> List[str]:
        """Return Narsese goal sentences for all active goals."""
        return [g.to_narsese_goal() for g in self.goals.values() if g.active]
