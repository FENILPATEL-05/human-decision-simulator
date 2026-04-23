"""
Tests: Agent loop integration tests.

Verifies the end-to-end behaviour of AgentLoop — setup, stepping,
scenario loading, history recording, and graceful shutdown.
"""

from __future__ import annotations

import sys
from pathlib import Path

# Ensure project root on path
_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_ROOT))

import pytest

from app.config import NARSConfig, SimulationConfig
from application.agent import AgentLoop, SCENARIOS, StepResult
from domain.exceptions import AgentNotInitialisedError, InvalidScenarioError


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture()
def fast_config() -> SimulationConfig:
    """A SimulationConfig tuned for fast unit tests."""
    return SimulationConfig(
        max_steps=5,
        step_delay_ms=0,
        nars=NARSConfig(reasoning_cycles=5, use_opennars=False),
    )


@pytest.fixture()
def loop(fast_config: SimulationConfig) -> AgentLoop:
    agent = AgentLoop(config=fast_config, scenario="default")
    agent.setup()
    yield agent
    agent.teardown()


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------


class TestAgentLoopSetup:
    def test_setup_does_not_raise(self, fast_config: SimulationConfig) -> None:
        agent = AgentLoop(config=fast_config)
        agent.setup()
        agent.teardown()

    def test_initial_state_matches_scenario(self, fast_config: SimulationConfig) -> None:
        agent = AgentLoop(config=fast_config, scenario="exhausted")
        agent.setup()
        state = agent.state
        assert state.energy == pytest.approx(20.0)
        assert state.stress == pytest.approx(70.0)
        agent.teardown()


class TestAgentStep:
    def test_single_step_returns_result(self, loop: AgentLoop) -> None:
        result = loop.step()
        assert result is not None
        assert isinstance(result, StepResult)

    def test_step_increments_counter(self, loop: AgentLoop) -> None:
        assert loop.step_count == 0
        loop.step()
        assert loop.step_count == 1

    def test_step_action_is_valid(self, loop: AgentLoop) -> None:
        from domain.actions import ActionType
        result = loop.step()
        assert result.action in list(ActionType)

    def test_step_confidence_in_range(self, loop: AgentLoop) -> None:
        result = loop.step()
        assert 0.0 <= result.confidence <= 1.0

    def test_new_state_differs_from_prev(self, loop: AgentLoop) -> None:
        result = loop.step()
        # At least one state variable must have changed
        changed = (
            result.prev_state.energy != result.new_state.energy
            or result.prev_state.stress != result.new_state.stress
            or result.prev_state.hunger != result.new_state.hunger
        )
        assert changed

    def test_step_returns_none_after_max(self, loop: AgentLoop) -> None:
        for _ in range(loop._config.max_steps):
            loop.step()
        result = loop.step()
        assert result is None

    def test_history_grows_each_step(self, loop: AgentLoop) -> None:
        loop.step()
        loop.step()
        assert len(loop.history) == 2


class TestAgentRun:
    def test_run_yields_correct_count(self, fast_config: SimulationConfig) -> None:
        agent = AgentLoop(config=fast_config, scenario="default")
        agent.setup()
        results = list(agent.run())
        agent.teardown()
        assert len(results) == fast_config.max_steps

    def test_run_generator_can_be_stopped(self, fast_config: SimulationConfig) -> None:
        fast_config.max_steps = 20
        agent = AgentLoop(config=fast_config)
        agent.setup()
        count = 0
        for result in agent.run():
            count += 1
            if count == 3:
                agent.stop()
        agent.teardown()
        # Stopped after 3 or 4 (race condition window), but well below 20
        assert count <= 5


class TestScenarioLoading:
    def test_all_scenarios_load_without_error(
        self, fast_config: SimulationConfig
    ) -> None:
        for name in SCENARIOS:
            agent = AgentLoop(config=fast_config, scenario=name)
            agent.setup()
            agent.teardown()

    def test_load_scenario_resets_state(self, loop: AgentLoop) -> None:
        loop.step()  # Mutate state
        loop.load_scenario("starving")
        assert loop.state.hunger == pytest.approx(85.0)
        assert loop.step_count == 0
        assert loop.history == []

    def test_invalid_scenario_raises(self, loop: AgentLoop) -> None:
        with pytest.raises(InvalidScenarioError):
            loop.load_scenario("nonexistent_scenario")

    def test_reset_returns_to_initial(self, loop: AgentLoop) -> None:
        initial_energy = loop.state.energy
        loop.step()
        loop.reset()
        assert loop.state.energy == pytest.approx(initial_energy)


class TestStepCallback:
    def test_callback_called_on_each_step(self, fast_config: SimulationConfig) -> None:
        calls = []
        fast_config.max_steps = 3
        agent = AgentLoop(config=fast_config)
        agent.setup()
        agent.register_step_callback(lambda r: calls.append(r.step))
        list(agent.run())
        agent.teardown()
        assert calls == [1, 2, 3]
