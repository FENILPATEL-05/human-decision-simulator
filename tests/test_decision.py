"""
Tests: NARS decision engine and inference tests.

Covers truth value arithmetic, belief base operations, the Python NARS
inference engine, and the full decision pipeline.
"""

from __future__ import annotations

import sys
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(_ROOT))

import pytest

from infrastructure.nars.nars_interface import (
    TruthValue,
    Sentence,
    BeliefBase,
    PythonNARSEngine,
    NARSConfig,
    NARSInterface,
)


# ---------------------------------------------------------------------------
# TruthValue tests
# ---------------------------------------------------------------------------


class TestTruthValue:
    def test_expectation_formula(self) -> None:
        tv = TruthValue(frequency=1.0, confidence=0.9)
        # E = 0.9*(1.0 - 0.5) + 0.5 = 0.95
        assert tv.expectation == pytest.approx(0.95, abs=1e-5)

    def test_expectation_uncertain(self) -> None:
        tv = TruthValue(frequency=0.5, confidence=0.5)
        # E = 0.5*(0.5 - 0.5) + 0.5 = 0.5
        assert tv.expectation == pytest.approx(0.5, abs=1e-5)

    def test_revision_increases_confidence(self) -> None:
        tv1 = TruthValue(1.0, 0.6)
        tv2 = TruthValue(1.0, 0.6)
        revised = tv1.revision(tv2)
        assert revised.confidence > tv1.confidence

    def test_revision_preserves_frequency_when_equal(self) -> None:
        tv1 = TruthValue(0.8, 0.7)
        tv2 = TruthValue(0.8, 0.7)
        revised = tv1.revision(tv2)
        assert revised.frequency == pytest.approx(0.8, abs=1e-4)

    def test_deduction_reduces_confidence(self) -> None:
        tv1 = TruthValue(1.0, 0.9)
        tv2 = TruthValue(1.0, 0.9)
        derived = tv1.deduction(tv2)
        # c_ded = c1 * c2 * f2 = 0.9 * 0.9 * 1.0 = 0.81
        assert derived.confidence == pytest.approx(0.81, abs=1e-4)

    def test_deduction_frequency_product(self) -> None:
        tv1 = TruthValue(0.8, 0.9)
        tv2 = TruthValue(0.7, 0.8)
        derived = tv1.deduction(tv2)
        assert derived.frequency == pytest.approx(0.56, abs=1e-4)

    def test_frequency_clamped_to_unit_interval(self) -> None:
        tv = TruthValue(frequency=2.0, confidence=1.5)
        assert 0.0 <= tv.frequency <= 1.0
        assert 0.0 <= tv.confidence <= 0.999

    def test_confidence_never_reaches_one(self) -> None:
        tv = TruthValue(1.0, 1.0)
        assert tv.confidence < 1.0


# ---------------------------------------------------------------------------
# Sentence parsing tests
# ---------------------------------------------------------------------------


class TestSentenceParse:
    def test_parse_basic_belief(self) -> None:
        s = Sentence.parse("<study --> pass_exam>. %1.00;0.90%")
        assert s is not None
        assert s.subject == "study"
        assert s.predicate == "pass_exam"
        assert s.punct == "."
        assert s.truth.frequency == pytest.approx(1.0)
        assert s.truth.confidence == pytest.approx(0.9)

    def test_parse_goal_sentence(self) -> None:
        s = Sentence.parse("<pass_exam --> [goal]>! %1.00;0.85%")
        assert s is not None
        assert s.punct == "!"

    def test_parse_without_truth_value_uses_defaults(self) -> None:
        s = Sentence.parse("<energy_low --> need_rest>.")
        assert s is not None
        assert s.truth.frequency == pytest.approx(1.0)
        assert s.truth.confidence == pytest.approx(0.9)

    def test_parse_invalid_string_returns_none(self) -> None:
        assert Sentence.parse("not a narsese sentence") is None
        assert Sentence.parse("") is None

    def test_parse_with_set_predicate(self) -> None:
        s = Sentence.parse("<{self} --> [energy_low]>. %1.00;0.95%")
        assert s is not None
        assert s.subject == "{self}"
        assert s.predicate == "[energy_low]"


# ---------------------------------------------------------------------------
# BeliefBase tests
# ---------------------------------------------------------------------------


class TestBeliefBase:
    def test_add_and_retrieve(self) -> None:
        bb = BeliefBase()
        bb.add("study", "pass_exam", TruthValue(1.0, 0.9))
        tv = bb.get("study", "pass_exam")
        assert tv is not None
        assert tv.confidence == pytest.approx(0.9)

    def test_revision_on_duplicate_key(self) -> None:
        bb = BeliefBase()
        tv1 = TruthValue(1.0, 0.6)
        tv2 = TruthValue(1.0, 0.6)
        bb.add("A", "B", tv1)
        original_conf = bb.get("A", "B").confidence
        bb.add("A", "B", tv2)
        revised_conf = bb.get("A", "B").confidence
        assert revised_conf > original_conf

    def test_missing_key_returns_none(self) -> None:
        bb = BeliefBase()
        assert bb.get("X", "Y") is None

    def test_len_counts_beliefs(self) -> None:
        bb = BeliefBase()
        bb.add("A", "B", TruthValue(1.0, 0.9))
        bb.add("C", "D", TruthValue(0.8, 0.8))
        assert len(bb) == 2

    def test_clear_empties_base(self) -> None:
        bb = BeliefBase()
        bb.add("A", "B", TruthValue(1.0, 0.9))
        bb.clear()
        assert len(bb) == 0


# ---------------------------------------------------------------------------
# PythonNARSEngine tests
# ---------------------------------------------------------------------------


class TestPythonNARSEngine:
    @pytest.fixture()
    def engine(self) -> PythonNARSEngine:
        e = PythonNARSEngine()
        e.load_rules()
        return e

    def test_rules_loaded_on_init(self, engine: PythonNARSEngine) -> None:
        # Rules contain study --> pass_exam
        tv = engine.belief_base.get("study", "pass_exam")
        assert tv is not None

    def test_inject_adds_belief(self, engine: PythonNARSEngine) -> None:
        engine.inject("<custom_subject --> custom_pred>. %1.0;0.8%")
        tv = engine.belief_base.get("custom_subject", "custom_pred")
        assert tv is not None

    def test_run_cycles_derives_deduction_chain(self, engine: PythonNARSEngine) -> None:
        # study --> pass_exam (rule)
        # pass_exam --> [goal] (rule)
        # After deduction: study --> [goal] should be derived
        engine.run_cycles(5)
        tv_derived = engine.belief_base.get("study", "[goal]")
        assert tv_derived is not None, "study --> [goal] not derived"
        assert tv_derived.confidence > 0.0

    def test_compute_action_scores_returns_all_actions(
        self, engine: PythonNARSEngine
    ) -> None:
        engine.run_cycles(5)
        scores = engine.compute_action_scores({"pass_exam": 0.8, "maintain_health": 0.7})
        assert set(scores.keys()) == {"study", "rest", "eat"}

    def test_scores_are_non_negative(self, engine: PythonNARSEngine) -> None:
        engine.run_cycles(5)
        scores = engine.compute_action_scores({"pass_exam": 0.8})
        for v in scores.values():
            assert v >= 0.0

    def test_best_operation_returns_string_and_float(
        self, engine: PythonNARSEngine
    ) -> None:
        engine.run_cycles(5)
        action, score = engine.get_best_operation({"pass_exam": 0.8})
        assert isinstance(action, str)
        assert isinstance(score, float)

    def test_reset_episodic_clears_state_beliefs(
        self, engine: PythonNARSEngine
    ) -> None:
        engine.inject("<{self} --> [energy_low]>. %1.0;0.9%")
        assert engine.belief_base.get("{self}", "[energy_low]") is not None
        engine.reset_episodic()
        # State belief gone; rule beliefs re-loaded
        assert engine.belief_base.get("{self}", "[energy_low]") is None
        assert engine.belief_base.get("study", "pass_exam") is not None


# ---------------------------------------------------------------------------
# DecisionEngine integration tests
# ---------------------------------------------------------------------------


class TestDecisionEngineIntegration:
    def test_rest_chosen_when_energy_critical(self) -> None:
        from app.config import NARSConfig, SimulationConfig
        from application.decision_engine import DecisionEngine
        from domain.actions import ActionType
        from domain.goals import GoalSet
        from domain.state import AgentState

        nars = NARSInterface(NARSConfig(reasoning_cycles=10, use_opennars=False))
        nars.connect()
        engine = DecisionEngine(nars)
        state = AgentState(energy=10.0, stress=20.0, hunger=20.0)
        goals = GoalSet.default()
        action, conf, scores = engine.decide(state, goals)
        nars.disconnect()
        # With very low energy the agent should prefer rest
        assert action == ActionType.REST, f"Expected REST but got {action}"

    def test_eat_chosen_when_hunger_critical(self) -> None:
        from application.decision_engine import DecisionEngine
        from domain.actions import ActionType
        from domain.goals import GoalSet
        from domain.state import AgentState

        nars = NARSInterface(NARSConfig(reasoning_cycles=10, use_opennars=False))
        nars.connect()
        engine = DecisionEngine(nars)
        state = AgentState(energy=70.0, stress=20.0, hunger=90.0)
        goals = GoalSet.default()
        action, conf, scores = engine.decide(state, goals)
        nars.disconnect()
        assert action == ActionType.EAT, f"Expected EAT but got {action}"

    def test_study_chosen_under_high_deadline_normal_health(self) -> None:
        from application.decision_engine import DecisionEngine
        from domain.actions import ActionType
        from domain.goals import GoalSet
        from domain.state import AgentState, DeadlineLevel

        nars = NARSInterface(NARSConfig(reasoning_cycles=10, use_opennars=False))
        nars.connect()
        engine = DecisionEngine(nars)
        state = AgentState(
            energy=75.0, stress=25.0, hunger=25.0, deadline=DeadlineLevel.HIGH
        )
        goals = GoalSet.default()
        action, conf, scores = engine.decide(state, goals)
        nars.disconnect()
        assert action == ActionType.STUDY, f"Expected STUDY but got {action}"
