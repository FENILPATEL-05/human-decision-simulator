"""
Application layer: Agent orchestration.

``AgentLoop`` is the central use-case class. It wires together every other
layer — domain, perception, decision engine, feedback, and logging — into
the eight-step cognitive cycle described in the specification:

    1. Perceive  — convert state → Narsese
    2. Inject    — push sentences into NARS
    3. Reason    — run NARS inference cycles
    4. Extract   — retrieve best operation
    5. Map       — translate operation to ActonType
    6. Execute   — update state with action effects
    7. Feedback  — tell NARS about the outcome
    8. Log       — record everything structured

``AgentLoop`` emits ``StepResult`` objects that the interface layer (CLI /
Streamlit) can render without touching the domain or infrastructure directly.
"""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Callable, Dict, Generator, List, Optional

from app.config import SimulationConfig
from application.decision_engine import DecisionEngine
from application.feedback import FeedbackService, send_feedback
from application.perception import describe_state
from application.ports import DecisionPort
from domain.actions import ActionType, apply_action
from domain.exceptions import AgentNotInitialisedError, InvalidScenarioError
from domain.goals import GoalSet
from domain.state import AgentState, DeadlineLevel
from infrastructure.logging.logger import get_logger
from infrastructure.nars.nars_interface import NARSConfig, NARSInterface


logger = get_logger("agent")


# ---------------------------------------------------------------------------
# Step result value object
# ---------------------------------------------------------------------------


@dataclass
class StepResult:
    """Immutable snapshot of one completed agent-loop step.

    Returned by ``AgentLoop.step()`` and yielded by ``AgentLoop.run()``.

    Attributes:
        step:           Step index (1-based).
        prev_state:     State before the action.
        new_state:      State after the action.
        action:         The action chosen by the decision engine.
        confidence:     NARS confidence score for the chosen action (0–1).
        scores:         Per-action desirability scores.
        nars_inferences: Human-readable NARS inference traces.
        elapsed_ms:     Wall-clock time for this step (milliseconds).
    """

    step: int
    prev_state: AgentState
    new_state: AgentState
    action: ActionType
    confidence: float
    scores: Dict[str, float] = field(default_factory=dict)
    nars_inferences: List[str] = field(default_factory=list)
    elapsed_ms: float = 0.0

    def summary(self) -> str:
        """Return a one-line human-readable summary."""
        score_str = ", ".join(
            f"{k}={v:.3f}" for k, v in self.scores.items()
        )
        return (
            f"Step {self.step:3d} | {self.action.value:<5} "
            f"(conf={self.confidence:.3f}) | {score_str} | "
            f"{describe_state(self.new_state)}"
        )


# ---------------------------------------------------------------------------
# Scenario presets
# ---------------------------------------------------------------------------

SCENARIOS: Dict[str, Dict] = {
    "default": {
        "energy": 70.0,
        "stress": 30.0,
        "hunger": 40.0,
        "deadline": "medium",
    },
    "exam_pressure": {
        "energy": 65.0,
        "stress": 55.0,
        "hunger": 35.0,
        "deadline": "high",
    },
    "exhausted": {
        "energy": 20.0,
        "stress": 70.0,
        "hunger": 50.0,
        "deadline": "medium",
    },
    "starving": {
        "energy": 60.0,
        "stress": 40.0,
        "hunger": 85.0,
        "deadline": "low",
    },
    "conflict": {
        "energy": 25.0,
        "stress": 60.0,
        "hunger": 78.0,
        "deadline": "high",
    },
}


# ---------------------------------------------------------------------------
# Agent loop
# ---------------------------------------------------------------------------


class AgentLoop:
    """Cognitive agent that runs the full NARS-based decision-making loop.

    Usage::

        loop = AgentLoop(config)
        loop.setup()
        for result in loop.run():
            print(result.summary())
        loop.teardown()

    The loop can also be stepped manually::

        loop.setup()
        result = loop.step()
        loop.teardown()
    """

    def __init__(
        self,
        config: Optional[SimulationConfig] = None,
        scenario: str = "default",
        *,
        nars: Optional[NARSInterface] = None,
        decision_engine: Optional[DecisionPort] = None,
        feedback_service: Optional[FeedbackService] = None,
    ) -> None:
        """Initialise the agent loop.

        Args:
            config:           Simulation configuration. Defaults to
                              ``SimulationConfig()`` (env-driven defaults).
            scenario:         Named starting scenario (see ``SCENARIOS``).
            nars:             Pre-built NARS interface. When provided,
                              ``setup()`` skips creating a new one.
            decision_engine:  Pre-built decision engine. When provided,
                              ``setup()`` skips creating a new one.
            feedback_service: Pre-built feedback service. When provided,
                              ``setup()`` skips creating a new one.
        """
        self._config = config or SimulationConfig()
        self._scenario_name = scenario
        self._state: AgentState = self._build_initial_state()
        self._goals: GoalSet = GoalSet.default()
        # Injected or lazily initialised in setup()
        self._nars: Optional[NARSInterface] = nars
        self._engine: Optional[DecisionPort] = decision_engine
        self._feedback: Optional[FeedbackService] = feedback_service
        self._running = False
        self._step_count = 0
        self._history: List[StepResult] = []
        # Optional callback for streaming results to UI
        self._on_step: Optional[Callable[[StepResult], None]] = None

    # ------------------------------------------------------------------
    # Initialisation & teardown
    # ------------------------------------------------------------------

    def setup(self) -> None:
        """Initialise NARS, configure logging, and load rules.

        If ``nars``, ``decision_engine``, or ``feedback_service`` were
        provided to the constructor, those instances are reused.
        """
        if self._nars is None:
            nars_cfg = NARSConfig(
                jar_path=self._config.nars.jar_path,
                use_opennars=self._config.nars.use_opennars,
                reasoning_cycles=self._config.nars.reasoning_cycles,
                memory_mb=self._config.nars.memory_mb,
                rule_file=self._config.nars.rule_file or None,
            )
            self._nars = NARSInterface(nars_cfg)
            self._nars.connect()
        if self._engine is None:
            self._engine = DecisionEngine(self._nars)
        if self._feedback is None:
            self._feedback = FeedbackService(self._nars)
        logger.info(
            "AgentLoop initialised | backend=%s | scenario=%s | state=%s",
            self._nars.backend_name,
            self._scenario_name,
            self._state,
        )

    def teardown(self) -> None:
        """Shut down the NARS connection cleanly."""
        if self._nars:
            self._nars.disconnect()
        self._running = False
        logger.info(
            "AgentLoop terminated after %d steps.", self._step_count
        )

    def register_step_callback(
        self, callback: Callable[[StepResult], None]
    ) -> None:
        """Register a callback invoked after every completed step.

        Useful for Streamlit's real-time display.
        """
        self._on_step = callback

    # ------------------------------------------------------------------
    # Scenario management
    # ------------------------------------------------------------------

    def load_scenario(self, name: str) -> None:
        """Reset agent to a named scenario configuration."""
        if name not in SCENARIOS:
            raise InvalidScenarioError(name, list(SCENARIOS.keys()))
        self._scenario_name = name
        self._state = self._build_initial_state(name)
        self._goals = GoalSet.default()
        self._history.clear()
        self._step_count = 0
        logger.info("Loaded scenario: %s | %s", name, self._state)

    def reset(self) -> None:
        """Reset to the current scenario's initial state."""
        self.load_scenario(self._scenario_name)

    # ------------------------------------------------------------------
    # Step / run
    # ------------------------------------------------------------------

    def step(self) -> Optional[StepResult]:
        """Execute one full cognitive cycle.

        Returns:
            A ``StepResult`` or ``None`` if the simulation has ended.
        """
        if not self._nars or not self._engine or not self._feedback:
            raise AgentNotInitialisedError()
        if self._step_count >= self._config.max_steps:
            return None

        t_start = time.perf_counter()

        # ---- Step 1–5: Perceive → Inject → Reason → Extract → Map ----
        prev_state = self._state.clone()
        action, confidence, scores = self._engine.decide(
            self._state,
            self._goals,
            self._config.nars.reasoning_cycles,
        )

        # ---- Step 6: Execute ----
        self._state = apply_action(action, self._state)

        # ---- Step 7: Update goals based on new state ----
        self._goals.update_from_state(
            self._state.energy,
            self._state.stress,
            self._state.hunger,
        )

        # ---- Step 7b: Send feedback to NARS ----
        self._feedback.send(
            action,
            prev_state,
            self._state,
            self._goals,
        )

        elapsed_ms = (time.perf_counter() - t_start) * 1000.0
        self._step_count += 1

        result = StepResult(
            step=self._step_count,
            prev_state=prev_state,
            new_state=self._state.clone(),
            action=action,
            confidence=confidence,
            scores=scores,
            nars_inferences=self._engine.explain(self._state, self._goals),
            elapsed_ms=round(elapsed_ms, 2),
        )

        # ---- Step 8: Log ----
        logger.info(
            result.summary(),
            extra={
                "step": self._step_count,
                "action": action.value,
                "state": self._state.to_dict(),
                "scores": scores,
                "elapsed_ms": result.elapsed_ms,
            },
        )

        self._history.append(result)
        if self._on_step:
            self._on_step(result)

        return result

    def run(
        self,
        max_steps: Optional[int] = None,
        step_delay: float = 0.0,
    ) -> Generator[StepResult, None, None]:
        """Generator that runs the loop until ``max_steps`` is reached.

        Args:
            max_steps:   Override the config max steps.
            step_delay:  Sleep between steps (seconds). 0 = no delay.

        Yields:
            ``StepResult`` for each completed step.
        """
        limit = max_steps or self._config.max_steps
        self._running = True
        while self._running and self._step_count < limit:
            result = self.step()
            if result is None:
                break
            yield result
            if step_delay > 0:
                time.sleep(step_delay)
        self._running = False

    def stop(self) -> None:
        """Signal the ``run()`` generator to stop after the current step."""
        self._running = False

    # ------------------------------------------------------------------
    # State accessors
    # ------------------------------------------------------------------

    @property
    def state(self) -> AgentState:
        """Current agent state (read-only copy)."""
        return self._state.clone()

    @property
    def goals(self) -> GoalSet:
        """Current goal set."""
        return self._goals

    @property
    def history(self) -> List[StepResult]:
        """All completed step results in chronological order."""
        return list(self._history)

    @property
    def step_count(self) -> int:
        """Number of steps completed so far."""
        return self._step_count

    @property
    def is_running(self) -> bool:
        """True while the run generator is active."""
        return self._running

    # ------------------------------------------------------------------
    # Private
    # ------------------------------------------------------------------

    def _build_initial_state(self, scenario: Optional[str] = None) -> AgentState:
        name = scenario or self._scenario_name
        if name in SCENARIOS:
            cfg = SCENARIOS[name]
        else:
            cfg = {
                "energy": self._config.initial_energy,
                "stress": self._config.initial_stress,
                "hunger": self._config.initial_hunger,
                "deadline": self._config.initial_deadline,
            }
        return AgentState(
            energy=float(cfg["energy"]),
            stress=float(cfg["stress"]),
            hunger=float(cfg["hunger"]),
            deadline=DeadlineLevel(cfg["deadline"]),
        )


# ---------------------------------------------------------------------------
# Factory — wires all dependencies and returns a ready-to-use AgentLoop
# ---------------------------------------------------------------------------


class AgentFactory:
    """Constructs a fully-wired ``AgentLoop`` from a config and scenario.

    This keeps ``AgentLoop``'s constructor free of creation logic while
    still providing a single convenient entry point for the CLI and GUI.

    Usage::

        loop = AgentFactory.build(config, "exam_pressure")
        loop.setup()
        for result in loop.run():
            print(result.summary())
        loop.teardown()
    """

    @staticmethod
    def build(
        config: Optional[SimulationConfig] = None,
        scenario: str = "default",
    ) -> "AgentLoop":
        """Create an ``AgentLoop`` with no pre-built dependencies.

        ``setup()`` must still be called; this factory does not connect
        to the NARS backend.

        Args:
            config:   Simulation configuration (defaults to env-driven values).
            scenario: Starting scenario name.

        Returns:
            A configured but not yet setup ``AgentLoop``.
        """
        return AgentLoop(config=config, scenario=scenario)
