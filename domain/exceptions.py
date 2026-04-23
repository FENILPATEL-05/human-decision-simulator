"""
Domain layer: Typed exception hierarchy for the NARS agent.

All exceptions inherit from ``NARSAgentError`` so callers can catch
the entire family with a single clause while still being able to
distinguish specific failure modes.

Hierarchy::

    NARSAgentError
    ├── ConfigurationError      – bad or missing configuration values
    ├── AgentNotInitialisedError – .setup() was not called before use
    ├── InvalidScenarioError    – unknown scenario name requested
    ├── StateValidationError    – state variable out of [0,100] bounds
    ├── NARSBackendError        – base for NARS-engine failures
    │   ├── NARSConnectionError – could not start / contact NARS
    │   └── NARSInferenceError  – inference cycle raised unexpectedly
    └── FeedbackError           – failure sending reinforcement signal
"""

from __future__ import annotations


class NARSAgentError(Exception):
    """Base exception for all NARS agent failures."""


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------


class ConfigurationError(NARSAgentError):
    """Raised when a configuration value is missing, out-of-range, or
    of the wrong type.

    Args:
        key:     Environment-variable or config-key name.
        message: Human-readable explanation.
    """

    def __init__(self, key: str, message: str) -> None:
        self.key = key
        super().__init__(f"[{key}] {message}")


# ---------------------------------------------------------------------------
# Agent lifecycle
# ---------------------------------------------------------------------------


class AgentNotInitialisedError(NARSAgentError):
    """Raised when an ``AgentLoop`` method is called before ``setup()``."""

    def __init__(self) -> None:
        super().__init__(
            "AgentLoop has not been initialised. "
            "Call AgentLoop.setup() before using the agent."
        )


class InvalidScenarioError(NARSAgentError):
    """Raised when a requested scenario name does not exist.

    Args:
        name:      The unrecognised scenario name.
        available: List of valid scenario names.
    """

    def __init__(self, name: str, available: list[str]) -> None:
        self.name = name
        self.available = available
        super().__init__(
            f"Unknown scenario '{name}'. "
            f"Available scenarios: {available}"
        )


class StateValidationError(NARSAgentError):
    """Raised when an ``AgentState`` contains values outside [0, 100].

    Args:
        field:   State field name (e.g. "energy").
        value:   The invalid value.
    """

    def __init__(self, field: str, value: float) -> None:
        self.field = field
        self.value = value
        super().__init__(
            f"State field '{field}' has invalid value {value}. "
            "All numeric state variables must be in [0, 100]."
        )


# ---------------------------------------------------------------------------
# NARS backend
# ---------------------------------------------------------------------------


class NARSBackendError(NARSAgentError):
    """Base class for NARS reasoning-engine failures."""


class NARSConnectionError(NARSBackendError):
    """Raised when the NARS backend cannot be started or contacted.

    Args:
        backend: Backend identifier (e.g. "opennars-subprocess").
        reason:  Low-level error message or exception string.
    """

    def __init__(self, backend: str, reason: str) -> None:
        self.backend = backend
        super().__init__(f"Cannot connect to NARS backend '{backend}': {reason}")


class NARSInferenceError(NARSBackendError):
    """Raised when a NARS inference cycle fails unexpectedly.

    Args:
        cycles: Number of cycles that were requested.
        reason: Low-level error message.
    """

    def __init__(self, cycles: int, reason: str) -> None:
        self.cycles = cycles
        super().__init__(
            f"NARS inference failed after requesting {cycles} cycles: {reason}"
        )


# ---------------------------------------------------------------------------
# Feedback
# ---------------------------------------------------------------------------


class FeedbackError(NARSAgentError):
    """Raised when the feedback/reinforcement-injection step fails.

    Args:
        action: The action name for which feedback was being sent.
        reason: Low-level error message.
    """

    def __init__(self, action: str, reason: str) -> None:
        self.action = action
        super().__init__(
            f"Failed to send feedback for action '{action}': {reason}"
        )
