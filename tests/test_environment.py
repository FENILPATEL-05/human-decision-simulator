"""
Tests: Environment / domain model tests.

Verifies state mutation, action effects, goal satisfaction updates,
perceptual Narsese generation, and all domain invariants.
"""

from __future__ import annotations

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_ROOT))

import pytest

from domain.actions import ActionType, apply_action, ACTION_EFFECTS
from domain.goals import GoalSet, GoalType
from domain.state import AgentState, DeadlineLevel


# ---------------------------------------------------------------------------
# AgentState tests
# ---------------------------------------------------------------------------


class TestAgentState:
    def test_default_state_is_valid(self) -> None:
        state = AgentState()
        assert state.is_valid()

    def test_clone_is_independent(self) -> None:
        original = AgentState(energy=50.0, stress=30.0, hunger=40.0)
        copy = original.clone()
        copy.energy = 99.0
        assert original.energy == pytest.approx(50.0)

    def test_clamp_fixes_overflow(self) -> None:
        state = AgentState(energy=150.0, stress=-10.0, hunger=200.0)
        state.clamp()
        assert state.energy == pytest.approx(100.0)
        assert state.stress == pytest.approx(0.0)
        assert state.hunger == pytest.approx(100.0)

    def test_to_dict_contains_all_keys(self) -> None:
        state = AgentState()
        d = state.to_dict()
        for key in ("energy", "stress", "hunger", "deadline", "timestamp", "step"):
            assert key in d

    def test_deadline_urgency_scores(self) -> None:
        assert DeadlineLevel.LOW.urgency_score < DeadlineLevel.MEDIUM.urgency_score
        assert DeadlineLevel.MEDIUM.urgency_score < DeadlineLevel.HIGH.urgency_score


# ---------------------------------------------------------------------------
# Action effect tests
# ---------------------------------------------------------------------------


class TestApplyAction:
    def test_study_drains_energy(self) -> None:
        state = AgentState(energy=70.0)
        new_state = apply_action(ActionType.STUDY, state)
        assert new_state.energy < state.energy

    def test_study_increases_stress(self) -> None:
        state = AgentState(stress=30.0)
        new_state = apply_action(ActionType.STUDY, state)
        assert new_state.stress > state.stress

    def test_rest_restores_energy(self) -> None:
        state = AgentState(energy=20.0)
        new_state = apply_action(ActionType.REST, state)
        assert new_state.energy > state.energy

    def test_rest_reduces_stress(self) -> None:
        state = AgentState(stress=80.0)
        new_state = apply_action(ActionType.REST, state)
        assert new_state.stress < state.stress

    def test_eat_reduces_hunger(self) -> None:
        state = AgentState(hunger=90.0)
        new_state = apply_action(ActionType.EAT, state)
        assert new_state.hunger < state.hunger

    def test_action_does_not_mutate_source(self) -> None:
        original = AgentState(energy=60.0)
        _ = apply_action(ActionType.STUDY, original)
        assert original.energy == pytest.approx(60.0)

    def test_energy_clamped_at_zero(self) -> None:
        state = AgentState(energy=5.0)
        new_state = apply_action(ActionType.STUDY, state)
        assert new_state.energy >= 0.0

    def test_energy_clamped_at_hundred(self) -> None:
        state = AgentState(energy=99.0)
        new_state = apply_action(ActionType.REST, state)
        assert new_state.energy <= 100.0

    def test_step_counter_incremented(self) -> None:
        state = AgentState(step=5)
        new_state = apply_action(ActionType.EAT, state)
        assert new_state.step == 6

    def test_all_actions_produce_valid_states(self) -> None:
        state = AgentState(energy=50.0, stress=50.0, hunger=50.0)
        for action in ActionType:
            new_state = apply_action(action, state)
            assert new_state.is_valid(), f"State invalid after {action}"


# ---------------------------------------------------------------------------
# Goal tests
# ---------------------------------------------------------------------------


class TestGoalSet:
    def test_default_goals_active(self) -> None:
        goals = GoalSet.default()
        for goal in goals.goals.values():
            assert goal.active

    def test_health_goal_satisfaction_updates(self) -> None:
        goals = GoalSet.default()
        # High energy, low stress, low hunger → high health satisfaction
        goals.update_from_state(energy=90.0, stress=10.0, hunger=10.0)
        health = goals.goals[GoalType.MAINTAIN_HEALTH].satisfaction
        assert health > 0.8

    def test_health_goal_satisfaction_low_when_bad(self) -> None:
        goals = GoalSet.default()
        # Low energy, high stress, high hunger → low health satisfaction
        goals.update_from_state(energy=10.0, stress=90.0, hunger=90.0)
        health = goals.goals[GoalType.MAINTAIN_HEALTH].satisfaction
        assert health < 0.4

    def test_dominant_goal_changes_with_state(self) -> None:
        goals = GoalSet.default()
        # Degrade health to make it urgent
        goals.update_from_state(energy=5.0, stress=95.0, hunger=95.0)
        # With very low health satisfaction + moderate priority,
        # MAINTAIN_HEALTH should dominate.
        dominant = goals.get_dominant_goal()
        assert dominant.goal_type == GoalType.MAINTAIN_HEALTH

    def test_goal_urgency_zero_when_inactive(self) -> None:
        goals = GoalSet.default()
        goals.goals[GoalType.PASS_EXAM].active = False
        assert goals.goals[GoalType.PASS_EXAM].urgency == pytest.approx(0.0)

    def test_narsese_goals_not_empty(self) -> None:
        goals = GoalSet.default()
        narsese = goals.narsese_goals()
        assert len(narsese) >= 2
        assert all("!" in g for g in narsese)


# ---------------------------------------------------------------------------
# Perception tests
# ---------------------------------------------------------------------------


class TestPerception:
    def test_low_energy_produces_need_rest_belief(self) -> None:
        from application.perception import state_to_narsese

        state = AgentState(energy=20.0, stress=30.0, hunger=30.0)
        sentences = state_to_narsese(state)
        joined = " ".join(sentences)
        assert "energy_low" in joined
        assert "need_rest" in joined

    def test_high_hunger_produces_need_food_belief(self) -> None:
        from application.perception import state_to_narsese

        state = AgentState(energy=70.0, stress=30.0, hunger=85.0)
        sentences = state_to_narsese(state)
        joined = " ".join(sentences)
        assert "hunger_high" in joined or "hunger_critical" in joined
        assert "need_food" in joined

    def test_high_deadline_adds_urgency_belief(self) -> None:
        from application.perception import state_to_narsese

        state = AgentState(deadline=DeadlineLevel.HIGH)
        sentences = state_to_narsese(state)
        joined = " ".join(sentences)
        assert "urgency" in joined

    def test_normal_state_has_no_need_rest(self) -> None:
        from application.perception import state_to_narsese

        state = AgentState(energy=80.0, stress=20.0, hunger=30.0)
        sentences = state_to_narsese(state)
        # energy_low should NOT be injected
        assert not any("energy_low" in s for s in sentences)

    def test_salience_rest_high_when_energy_critical(self) -> None:
        from application.perception import compute_salience_weights

        state = AgentState(energy=10.0)
        weights = compute_salience_weights(state)
        assert weights["rest_need"] > 0.5

    def test_salience_food_high_when_hunger_critical(self) -> None:
        from application.perception import compute_salience_weights

        state = AgentState(hunger=90.0)
        weights = compute_salience_weights(state)
        assert weights["food_need"] > 0.5
