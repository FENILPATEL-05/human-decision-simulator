"""
Infrastructure layer: NARS reasoning engine interface.

This module provides a unified façade (``NARSInterface``) over two backends:

1. **OpenNARSSubprocessBackend** — launches the OpenNARS JAR via Java and
   communicates through stdin/stdout.  Requires ``java`` on PATH and the JAR
   at the path configured in ``NARSConfig.jar_path``.

2. **PythonNARSEngine** (fallback) — a faithful Python implementation of the
   core NARS inference rules (truth functions, deduction, revision, forward
   chaining).  Activated automatically when OpenNARS is unavailable.

Both backends expose the same interface so the application layer never
needs to branch on which one is active.

Truth-value model used (NARS 1.6):
    - w+ (positive evidence count): ``c * f``
    - w- (negative evidence count): ``c * (1-f)``
    - w  (total evidence):          ``c / (1-c)``  (for c < 1)
    - Expectation: ``E = c*(f - 0.5) + 0.5``
"""

from __future__ import annotations

import os
import re
import subprocess
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from queue import Empty, Queue
from typing import Dict, List, Optional, Tuple

from domain.exceptions import NARSConnectionError, NARSInferenceError
from infrastructure.logging.logger import get_logger

_logger = get_logger("nars_interface")


# ===========================================================================
# Truth value arithmetic
# ===========================================================================


@dataclass
class TruthValue:
    """NARS truth value: a (frequency, confidence) pair.

    Both components live in the open interval (0, 1).
    Confidence is kept strictly below 1 to avoid division-by-zero during
    revision.
    """

    frequency: float = 1.0
    confidence: float = 0.9

    # Guard rail applied to every constructor
    def __post_init__(self) -> None:
        self.frequency = max(0.0, min(1.0, self.frequency))
        self.confidence = max(0.0, min(0.999, self.confidence))

    # ------------------------------------------------------------------
    # Derived quantities
    # ------------------------------------------------------------------

    @property
    def expectation(self) -> float:
        """NARS expectation: E = c(f - 0.5) + 0.5."""
        return self.confidence * (self.frequency - 0.5) + 0.5

    @property
    def w_total(self) -> float:
        """Total evidence w = c / (1 - c)."""
        return self.confidence / (1.0 - self.confidence + 1e-12)

    @property
    def w_plus(self) -> float:
        """Positive evidence w+ = w * f."""
        return self.w_total * self.frequency

    # ------------------------------------------------------------------
    # Truth functions
    # ------------------------------------------------------------------

    def revision(self, other: TruthValue) -> TruthValue:
        """Belief revision: merge two independent pieces of evidence.

        Formula (NARS):
            w+_new = w+_1 + w+_2
            w_new  = w_1  + w_2
            f_new  = w+_new / w_new
            c_new  = w_new / (w_new + 1)
        """
        w1 = self.w_total
        w2 = other.w_total
        w_plus_new = self.w_plus + other.w_plus
        w_new = w1 + w2
        f_new = w_plus_new / (w_new + 1e-12)
        c_new = w_new / (w_new + 1.0)
        return TruthValue(f_new, c_new)

    def deduction(self, other: TruthValue) -> TruthValue:
        """Deductive inference: <A→B> ∧ <B→C> ⟹ <A→C>.

        F_ded: f = f1 × f2,  c = c1 × c2 × f2
        """
        f = self.frequency * other.frequency
        c = self.confidence * other.confidence * other.frequency
        return TruthValue(f, c)

    def abduction(self, other: TruthValue) -> TruthValue:
        """Abductive inference: <M→P> ∧ <M→S> ⟹ <S→P>.

        F_abd: f = f2,  c = f1 × c1 × c2 / (f1 × c1 × c2 + 1)
        """
        k = 1.0  # evidential horizon
        c = (
            self.frequency
            * self.confidence
            * other.confidence
            / (self.frequency * self.confidence * other.confidence + k)
        )
        return TruthValue(other.frequency, c)

    def induction(self, other: TruthValue) -> TruthValue:
        """Inductive inference: <A→B> ∧ <A→C> ⟹ <B→C>.

        F_ind: f = f2,  c = c1 × c2 × f1 / (c1 × c2 × f1 + 1)
        """
        k = 1.0
        c = (
            self.confidence
            * other.confidence
            * self.frequency
            / (self.confidence * other.confidence * self.frequency + k)
        )
        return TruthValue(other.frequency, c)

    def __repr__(self) -> str:
        return f"%{self.frequency:.2f};{self.confidence:.2f}%"


# ===========================================================================
# Sentence / Belief representation
# ===========================================================================

# Regex for parsing a Narsese belief/goal line
_SENTENCE_RE = re.compile(
    r"<(?P<subject>[^>]+)\s+-->\s+(?P<predicate>[^>]+)>"
    r"(?P<punct>[.!?])"
    r"(?:\s+%(?P<freq>[0-9.]+);(?P<conf>[0-9.]+)%)?"
)


@dataclass
class Sentence:
    """A parsed Narsese sentence."""

    subject: str
    predicate: str
    punct: str  # '.' belief  '!' goal  '?' query
    truth: TruthValue = field(default_factory=TruthValue)

    @classmethod
    def parse(cls, text: str) -> Optional[Sentence]:
        """Parse a Narsese string into a ``Sentence``, or return None."""
        m = _SENTENCE_RE.search(text.strip())
        if not m:
            return None
        freq = float(m.group("freq") or 1.0)
        conf = float(m.group("conf") or 0.9)
        return cls(
            subject=m.group("subject").strip(),
            predicate=m.group("predicate").strip(),
            punct=m.group("punct"),
            truth=TruthValue(freq, conf),
        )

    def to_narsese(self) -> str:
        return (
            f"<{self.subject} --> {self.predicate}>"
            f"{self.punct} {self.truth}"
        )


# ===========================================================================
# Belief base
# ===========================================================================


class BeliefBase:
    """A simple working memory that stores beliefs keyed by (subject, predicate).

    When a belief already exists and new evidence arrives, the two truth
    values are merged via the revision rule.
    """

    def __init__(self) -> None:
        self._beliefs: Dict[Tuple[str, str], TruthValue] = {}

    def add(self, subject: str, predicate: str, tv: TruthValue) -> None:
        """Insert or revise a belief."""
        key = (subject, predicate)
        if key in self._beliefs:
            self._beliefs[key] = self._beliefs[key].revision(tv)
        else:
            self._beliefs[key] = TruthValue(tv.frequency, tv.confidence)

    def get(self, subject: str, predicate: str) -> Optional[TruthValue]:
        """Return the truth value for (subject, predicate), or None."""
        return self._beliefs.get((subject, predicate))

    def all_beliefs(self) -> List[Sentence]:
        """Return all stored beliefs as ``Sentence`` objects."""
        return [
            Sentence(s, p, ".", tv)
            for (s, p), tv in self._beliefs.items()
        ]

    def clear(self) -> None:
        """Remove all beliefs (used between simulation episodes)."""
        self._beliefs.clear()

    def __len__(self) -> int:
        return len(self._beliefs)


# ===========================================================================
# Python NARS Engine (fallback)
# ===========================================================================

#: All known action terms
_ACTIONS = ("study", "rest", "eat")

#: Goal terms whose satisfaction is tracked
_GOAL_TERMS = ("pass_exam", "maintain_health", "[goal]")


class PythonNARSEngine:
    """Pure-Python NARS inference engine.

    Implements forward-chaining deductive closure over the belief base for
    a configurable number of cycles.  Action desirability scores are derived
    by computing the maximum-expectation inference chain from each action to
    a recognised goal term.
    """

    def __init__(self, rule_file: Optional[Path] = None) -> None:
        self.belief_base = BeliefBase()
        self._derived_log: List[str] = []
        self._rule_file = rule_file or self._default_rule_file()
        self._rules_loaded = False

    @staticmethod
    def _default_rule_file() -> Path:
        return (
            Path(__file__).parent / "nars_rules.nal"
        )

    # ------------------------------------------------------------------
    # Initialisation
    # ------------------------------------------------------------------

    def load_rules(self) -> None:
        """Parse and inject the NAL rule file into the belief base."""
        if self._rules_loaded:
            return
        if not self._rule_file.exists():
            return
        with open(self._rule_file, "r", encoding="utf-8") as fh:
            for raw_line in fh:
                line = raw_line.strip()
                if not line or line.startswith("//"):
                    continue
                sentence = Sentence.parse(line)
                if sentence and sentence.punct == ".":
                    self.belief_base.add(
                        sentence.subject, sentence.predicate, sentence.truth
                    )
        self._rules_loaded = True

    def reset_episodic(self) -> None:
        """Clear only *state-derived* beliefs, keeping rule beliefs.

        This is called at the start of each decision cycle so that stale
        state perceptions do not pollute the next cycle.
        """
        # Re-bootstrap from the rule file only
        self.belief_base.clear()
        self._derived_log.clear()
        self._rules_loaded = False
        self.load_rules()

    # ------------------------------------------------------------------
    # Belief injection
    # ------------------------------------------------------------------

    def inject(self, narsese: str) -> None:
        """Parse a raw Narsese string and add it to the belief base."""
        sentence = Sentence.parse(narsese)
        if sentence and sentence.punct == ".":
            self.belief_base.add(
                sentence.subject, sentence.predicate, sentence.truth
            )

    # ------------------------------------------------------------------
    # Inference
    # ------------------------------------------------------------------

    def run_cycles(self, n: int = 10) -> List[str]:
        """Execute *n* forward-chaining deduction passes.

        Each pass attempts to derive new beliefs via deduction:
            (A → B) ∧ (B → C)  ⟹  (A → C)

        Newly derived beliefs are added back to the belief base so that
        multi-hop chains are discovered in subsequent passes.

        Returns:
            A list of human-readable derived-belief strings logged during
            this call.

        Raises:
            NARSInferenceError: If an unexpected error occurs during inference.
        """
        log: List[str] = []
        try:
            for cycle in range(n):
                snapshot = self.belief_base.all_beliefs()
                new_count = 0
                for b1 in snapshot:
                    for b2 in snapshot:
                        if b1.predicate == b2.subject:
                            derived_tv = b1.truth.deduction(b2.truth)
                            if derived_tv.confidence < 0.05:
                                continue
                            existing = self.belief_base.get(
                                b1.subject, b2.predicate
                            )
                            if existing is None or (
                                derived_tv.expectation > existing.expectation
                            ):
                                self.belief_base.add(
                                    b1.subject, b2.predicate, derived_tv
                                )
                                msg = (
                                    f"[Cycle {cycle}] DEDUCTION: "
                                    f"<{b1.subject}-->{b1.predicate}> ∧ "
                                    f"<{b2.subject}-->{b2.predicate}> "
                                    f"⟹ <{b1.subject}-->{b2.predicate}> "
                                    f"{derived_tv}"
                                )
                                log.append(msg)
                                self._derived_log.append(msg)
                                new_count += 1
                # Early stop if belief base stabilised
                if new_count == 0:
                    break
        except NARSInferenceError:
            raise
        except Exception as exc:
            raise NARSInferenceError(n, str(exc)) from exc
        return log

    # ------------------------------------------------------------------
    # Decision extraction
    # ------------------------------------------------------------------

    def compute_action_scores(
        self, goal_priorities: Dict[str, float]
    ) -> Dict[str, float]:
        """Compute a desirability score for each action.

        The score aggregates across goals:
            score(a) = Σ_g  priority(g) × expectation(belief(a, g))

        where the belief (a, g) may have been derived by multi-hop deduction
        in ``run_cycles``.

        Args:
            goal_priorities: Mapping of goal term → priority weight (0–1).

        Returns:
            Mapping of action name → desirability score.
        """
        scores: Dict[str, float] = {a: 0.0 for a in _ACTIONS}
        for action in _ACTIONS:
            for goal_term, priority in goal_priorities.items():
                tv = self.belief_base.get(action, goal_term)
                if tv is not None:
                    scores[action] += priority * tv.expectation
        return scores

    def get_best_operation(
        self, goal_priorities: Dict[str, float]
    ) -> Tuple[str, float]:
        """Return (action_name, score) for the highest-desirability action."""
        scores = self.compute_action_scores(goal_priorities)
        best = max(scores, key=lambda a: scores[a])
        return best, scores[best]

    def get_derived_log(self) -> List[str]:
        """Return human-readable log of all inferences made so far."""
        return list(self._derived_log)


# ===========================================================================
# OpenNARS subprocess backend
# ===========================================================================


class OpenNARSSubprocessBackend:
    """Communicates with OpenNARS via a long-lived Java subprocess.

    The JAR is launched once per session.  Narsese sentences are written to
    stdin; derived output is read from stdout in a background thread.

    Note:
        The JAR must accept input in the ``nars --shell`` mode where each
        line is either a Narsese sentence or a numeric cycle count ``N``
        (which triggers N inference steps and flushes derived output).
    """

    def __init__(self, jar_path: str, memory_mb: int = 512) -> None:
        self._jar_path = jar_path
        self._memory_mb = memory_mb
        self._process: Optional[subprocess.Popen] = None  # type: ignore[type-arg]
        self._stdout_q: Queue[str] = Queue()
        self._reader_thread: Optional[threading.Thread] = None
        self._running = False

    # ------------------------------------------------------------------
    # Life-cycle
    # ------------------------------------------------------------------

    def start(self) -> None:
        """Launch the OpenNARS JVM process.

        Raises:
            NARSConnectionError: If the JAR is missing or Java cannot start.
        """
        if not os.path.exists(self._jar_path):
            raise NARSConnectionError(
                "opennars-subprocess",
                f"JAR not found at '{self._jar_path}'. "
                "Download it from https://github.com/opennars/opennars/releases",
            )
        try:
            java_cmd = "java"
            self._process = subprocess.Popen(
                [java_cmd, f"-Xmx{self._memory_mb}m", "-jar", self._jar_path],
                stdin=subprocess.PIPE,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                text=True,
                bufsize=1,
            )
        except (FileNotFoundError, OSError) as exc:
            raise NARSConnectionError("opennars-subprocess", str(exc)) from exc
        self._running = True
        # Start non-blocking stdout reader
        self._reader_thread = threading.Thread(
            target=self._read_stdout, daemon=True
        )
        self._reader_thread.start()
        time.sleep(2.0)  # Allow JVM initialisation
        self._send("*volume=0\n")  # Suppress verbose output

    def stop(self) -> None:
        """Terminate the OpenNARS process."""
        self._running = False
        if self._process:
            try:
                self._process.stdin.close()
                self._process.terminate()
                self._process.wait(timeout=5)
            except Exception:
                pass

    def _read_stdout(self) -> None:
        """Background thread: drain process stdout into the queue."""
        assert self._process and self._process.stdout
        for line in self._process.stdout:
            if not self._running:
                break
            stripped = line.strip()
            if stripped:
                self._stdout_q.put(stripped)

    # ------------------------------------------------------------------
    # Communication
    # ------------------------------------------------------------------

    def _send(self, text: str) -> None:
        if self._process and self._process.stdin:
            self._process.stdin.write(text)
            self._process.stdin.flush()

    def inject(self, narsese: str) -> None:
        """Send one Narsese sentence to OpenNARS."""
        self._send(narsese.strip() + "\n")

    def run_cycles(self, n: int) -> List[str]:
        """Trigger *n* inference cycles and collect any derived outputs.

        Returns:
            Lines printed by OpenNARS during this cycle burst.
        """
        self._send(f"{n}\n")
        time.sleep(max(0.3, n * 0.02))
        results: List[str] = []
        while True:
            try:
                results.append(self._stdout_q.get_nowait())
            except Empty:
                break
        return results


# ===========================================================================
# Configuration for the NARS interface
# ===========================================================================


@dataclass
class NARSConfig:
    """Runtime configuration passed to ``NARSInterface``."""

    jar_path: str = "opennars.jar"
    use_opennars: bool = False  # Try OpenNARS first; fall back automatically
    reasoning_cycles: int = 20
    memory_mb: int = 512
    rule_file: Optional[str] = None


# ===========================================================================
# Unified NARS Interface (the public façade)
# ===========================================================================


class NARSInterface:
    """Unified façade over both NARS backends.

    Usage::

        nars = NARSInterface(NARSConfig())
        nars.connect()
        nars.load_rules()
        nars.inject("<{self} --> [energy_low]>. %1.0;0.9%")
        nars.run_cycles(20)
        action, score = nars.get_best_operation({"pass_exam": 0.8, ...})

    The instance can be used repeatedly across decision steps.  Call
    ``nars.reset_episodic()`` between steps to clear state-derived beliefs
    while retaining rule knowledge.
    """

    def __init__(self, config: Optional[NARSConfig] = None) -> None:
        self._config = config or NARSConfig()
        self._python_engine = PythonNARSEngine(
            rule_file=Path(self._config.rule_file)
            if self._config.rule_file
            else None
        )
        self._opennars: Optional[OpenNARSSubprocessBackend] = None
        self._use_opennars = False
        self._backend_name = "python-nars"

    # ------------------------------------------------------------------
    # Initialisation
    # ------------------------------------------------------------------

    def connect(self) -> None:
        """Attempt to connect.  Falls back to Python engine if OpenNARS fails."""
        self._python_engine.load_rules()
        if self._config.use_opennars:
            try:
                self._opennars = OpenNARSSubprocessBackend(
                    jar_path=self._config.jar_path,
                    memory_mb=self._config.memory_mb,
                )
                self._opennars.start()
                self._use_opennars = True
                self._backend_name = "opennars-subprocess"
            except NARSConnectionError as exc:
                _logger.warning(
                    "OpenNARS unavailable (%s); falling back to Python NARS engine.",
                    exc,
                )
                self._opennars = None
                self._use_opennars = False
                self._backend_name = "python-nars (OpenNARS unavailable)"

    def disconnect(self) -> None:
        """Shut down OpenNARS if running."""
        if self._opennars:
            self._opennars.stop()

    def load_rules(self) -> None:
        """(Re-)load world-knowledge rules into the Python engine."""
        self._python_engine.load_rules()

    # ------------------------------------------------------------------
    # Per-step API
    # ------------------------------------------------------------------

    def reset_episodic(self) -> None:
        """Clear state-derived beliefs; keep world-knowledge rules.

        Must be called at the start of each decision cycle.
        """
        self._python_engine.reset_episodic()

    def inject(self, narsese: str) -> None:
        """Inject one Narsese sentence into the active backend(s).

        The Python engine always receives the injection so that in mixed
        mode both engines stay synchronised.
        """
        self._python_engine.inject(narsese)
        if self._use_opennars and self._opennars:
            self._opennars.inject(narsese)

    def run_cycles(self, n: Optional[int] = None) -> List[str]:
        """Run *n* inference cycles and return derived output lines.

        The Python engine always runs.  If OpenNARS is active its output
        is appended to the Python engine's output.

        Args:
            n: Number of cycles.  Defaults to ``config.reasoning_cycles``.
        """
        cycles = n if n is not None else self._config.reasoning_cycles
        py_log = self._python_engine.run_cycles(cycles)
        nar_log: List[str] = []
        if self._use_opennars and self._opennars:
            nar_log = self._opennars.run_cycles(cycles)
        return py_log + nar_log

    def get_best_operation(
        self, goal_priorities: Dict[str, float]
    ) -> Tuple[str, float]:
        """Return (best_action_name, confidence_score).

        Decision is always driven by the Python engine's truth-value
        computations to guarantee deterministic, interpretable results.

        Args:
            goal_priorities: Goal term → priority weight (0–1).
        """
        return self._python_engine.get_best_operation(goal_priorities)

    def get_action_scores(
        self, goal_priorities: Dict[str, float]
    ) -> Dict[str, float]:
        """Return desirability scores for all actions."""
        return self._python_engine.compute_action_scores(goal_priorities)

    def get_derived_log(self) -> List[str]:
        """Return all inferences derived by the Python engine."""
        return self._python_engine.get_derived_log()

    @property
    def backend_name(self) -> str:
        """Human-readable name of the active backend."""
        return self._backend_name
