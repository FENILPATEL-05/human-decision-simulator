"""
Infrastructure layer: Configuration file loader.

Reads ``config.yaml`` / ``.env`` and builds the typed ``SimulationConfig``
used throughout the application.  ``python-dotenv`` handles ``.env`` parsing;
values are validated and coerced before the config object is returned.
"""

from __future__ import annotations

import os
from pathlib import Path
from typing import Optional

from dotenv import load_dotenv

from app.config import NARSConfig, SimulationConfig
from domain.exceptions import ConfigurationError

# State keys that must be in [0.0, 100.0]
_STATE_KEYS = {"INITIAL_ENERGY", "INITIAL_STRESS", "INITIAL_HUNGER"}
# Positive-integer keys
_POSITIVE_INT_KEYS = {"SIM_MAX_STEPS", "SIM_STEP_DELAY_MS", "NARS_REASONING_CYCLES", "NARS_MEMORY_MB"}


def load_config(
    env_file: Optional[str] = None,
    override_env: bool = False,
) -> SimulationConfig:
    """Load and validate the full simulation configuration.

    Priority order (highest wins):
        1. Environment variables already present in the process.
        2. ``.env`` file (loaded via ``python-dotenv``).
        3. Built-in defaults in ``SimulationConfig``.

    Args:
        env_file:     Path to the ``.env`` file.  Defaults to
                      ``<project_root>/.env``.
        override_env: If *True*, ``.env`` values override shell environment
                      variables (useful for testing).

    Returns:
        A fully populated ``SimulationConfig`` instance.
    """
    _resolve_env_file(env_file, override_env)

    sim = SimulationConfig(
        max_steps=_int("SIM_MAX_STEPS", 50),
        step_delay_ms=_int("SIM_STEP_DELAY_MS", 500),
        log_dir=_str("LOG_DIR", "logs"),
        log_level=_str("LOG_LEVEL", "INFO"),
        initial_energy=_float("INITIAL_ENERGY", 70.0),
        initial_stress=_float("INITIAL_STRESS", 30.0),
        initial_hunger=_float("INITIAL_HUNGER", 40.0),
        initial_deadline=_str("INITIAL_DEADLINE", "medium"),
        nars=NARSConfig(
            jar_path=_str("NARS_JAR_PATH", "opennars.jar"),
            use_opennars=_bool("NARS_USE_OPENNARS", False),
            reasoning_cycles=_int("NARS_REASONING_CYCLES", 20),
            memory_mb=_int("NARS_MEMORY_MB", 512),
            rule_file=_str("NARS_RULE_FILE", ""),
        ),
    )
    return sim


# ---------------------------------------------------------------------------
# Private helpers
# ---------------------------------------------------------------------------


def _resolve_env_file(env_file: Optional[str], override: bool) -> None:
    if env_file:
        load_dotenv(env_file, override=override)
        return
    # Auto-discover: walk up until we find a .env or hit filesystem root
    candidate = Path.cwd()
    for _ in range(6):
        dotenv_path = candidate / ".env"
        if dotenv_path.is_file():
            load_dotenv(str(dotenv_path), override=override)
            return
        parent = candidate.parent
        if parent == candidate:
            break
        candidate = parent


def _int(key: str, default: int) -> int:
    raw = os.environ.get(key)
    if raw is None:
        return default
    try:
        value = int(raw)
    except ValueError:
        raise ConfigurationError(key, f"expected an integer, got '{raw}'")
    if key in _POSITIVE_INT_KEYS and value < 1:
        raise ConfigurationError(key, f"must be >= 1, got {value}")
    return value


def _float(key: str, default: float) -> float:
    raw = os.environ.get(key)
    if raw is None:
        return default
    try:
        value = float(raw)
    except ValueError:
        raise ConfigurationError(key, f"expected a float, got '{raw}'")
    if key in _STATE_KEYS and not (0.0 <= value <= 100.0):
        raise ConfigurationError(key, f"must be in [0, 100], got {value}")
    return value


def _str(key: str, default: str) -> str:
    return os.environ.get(key, default)


def _bool(key: str, default: bool) -> bool:
    raw = os.environ.get(key)
    if raw is None:
        return default
    return raw.strip().lower() in ("1", "true", "yes", "on")
