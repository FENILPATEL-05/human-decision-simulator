"""
Domain layer: Agent state representation.

Defines the core state variables that drive the agent's decision-making.
All state values are bounded and validated here; no business logic leaks
into other layers.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from enum import Enum
from typing import Any, Dict


class DeadlineLevel(str, Enum):
    """Categorical deadline urgency level.

    Values map directly to Narsese predicates injected into NARS.
    """

    LOW = "low"
    MEDIUM = "medium"
    HIGH = "high"

    @property
    def urgency_score(self) -> float:
        """Numeric urgency score used for computation (0–1)."""
        return {"low": 0.2, "medium": 0.5, "high": 0.9}[self.value]


@dataclass
class AgentState:
    """Encapsulates all internal state variables of the cognitive agent.

    Attributes:
        energy:    Physical energy level (0–100). Low values indicate
                   the agent needs rest.
        stress:    Mental stress level (0–100). High values impair study.
        hunger:    Hunger level (0–100). High values demand eating.
        deadline:  Categorical urgency of the current task deadline.
        timestamp: Unix timestamp recording the last state mutation.
        step:      Monotonically-increasing simulation step counter.
    """

    energy: float = 70.0
    stress: float = 30.0
    hunger: float = 40.0
    deadline: DeadlineLevel = DeadlineLevel.MEDIUM
    timestamp: float = field(default_factory=time.time)
    step: int = 0

    # ------------------------------------------------------------------
    # Serialisation
    # ------------------------------------------------------------------

    def to_dict(self) -> Dict[str, Any]:
        """Return a plain dictionary representation of the state."""
        return {
            "energy": round(self.energy, 2),
            "stress": round(self.stress, 2),
            "hunger": round(self.hunger, 2),
            "deadline": self.deadline.value,
            "timestamp": self.timestamp,
            "step": self.step,
        }

    # ------------------------------------------------------------------
    # Mutation helpers
    # ------------------------------------------------------------------

    def clone(self) -> AgentState:
        """Return a deep copy without shared mutable references."""
        return AgentState(
            energy=self.energy,
            stress=self.stress,
            hunger=self.hunger,
            deadline=self.deadline,
            timestamp=self.timestamp,
            step=self.step,
        )

    def clamp(self) -> None:
        """Clamp all numeric state values to their valid [0, 100] range."""
        self.energy = max(0.0, min(100.0, self.energy))
        self.stress = max(0.0, min(100.0, self.stress))
        self.hunger = max(0.0, min(100.0, self.hunger))

    # ------------------------------------------------------------------
    # Validation
    # ------------------------------------------------------------------

    def is_valid(self) -> bool:
        """Return True if all values are within legal bounds."""
        return (
            0.0 <= self.energy <= 100.0
            and 0.0 <= self.stress <= 100.0
            and 0.0 <= self.hunger <= 100.0
        )

    # ------------------------------------------------------------------
    # Dunder helpers
    # ------------------------------------------------------------------

    def __str__(self) -> str:
        return (
            f"AgentState(energy={self.energy:.1f}, stress={self.stress:.1f}, "
            f"hunger={self.hunger:.1f}, deadline={self.deadline.value}, "
            f"step={self.step})"
        )
