"""
App layer: Typed configuration models.

These dataclasses are the single source of truth for every tuneable
parameter in the simulation.  They are populated by ``config_loader.py``
and consumed by the application layer.  Using dataclasses (rather than
plain dicts) gives IDE autocomplete and static-analysis support.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class NARSConfig:
    """Parameters that control the NARS reasoning backend.

    Attributes:
        jar_path:          Path to the OpenNARS JAR.  Only used when
                           ``use_opennars`` is True.
        use_opennars:      If True, try to launch OpenNARS via subprocess
                           before falling back to the Python engine.
        reasoning_cycles:  Number of NARS inference cycles per decision step.
        memory_mb:         JVM heap size (``-Xmx``) in megabytes.
        rule_file:         Override path for ``nars_rules.nal``.  Empty string
                           uses the default bundled file.
    """

    jar_path: str = "opennars.jar"
    use_opennars: bool = False
    reasoning_cycles: int = 20
    memory_mb: int = 512
    rule_file: str = ""  # empty = use default bundled file


@dataclass
class SimulationConfig:
    """Top-level simulation configuration.

    Attributes:
        max_steps:        Number of agent decision steps per episode.
        step_delay_ms:    Pause between steps in milliseconds (CLI / GUI).
        log_dir:          Directory for structured log files.
        log_level:        Python logging level name (DEBUG / INFO / WARNING …).
        initial_energy:   Starting energy (0–100).
        initial_stress:   Starting stress (0–100).
        initial_hunger:   Starting hunger (0–100).
        initial_deadline: Starting deadline level ("low" / "medium" / "high").
        nars:             Nested NARS backend configuration.
    """

    max_steps: int = 50
    step_delay_ms: int = 500
    log_dir: str = "logs"
    log_level: str = "INFO"

    # Initial state
    initial_energy: float = 70.0
    initial_stress: float = 30.0
    initial_hunger: float = 40.0
    initial_deadline: str = "medium"

    # Nested backend config
    nars: NARSConfig = field(default_factory=NARSConfig)

    # ------------------------------------------------------------------
    # Derived helpers
    # ------------------------------------------------------------------

    @property
    def step_delay_seconds(self) -> float:
        """Convert ``step_delay_ms`` to floating-point seconds."""
        return self.step_delay_ms / 1000.0

    def nars_rule_file_path(self) -> Optional[str]:
        """Return the configured rule file path, or None for the default."""
        return self.nars.rule_file or None
