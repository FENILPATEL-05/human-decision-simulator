"""
App layer: Runtime settings via environment variables.

``settings.py`` is the thin shim between raw environment variables and the
typed ``SimulationConfig``.  It is consumed by ``infrastructure/config_loader.py``
which does the actual parsing; this module simply re-exports the loader
function under a conventional ``get_settings()`` name for use in the
application and interface layers.
"""

from __future__ import annotations

from functools import lru_cache
from typing import Optional

from app.config import SimulationConfig
from infrastructure.config_loader import load_config


@lru_cache(maxsize=1)
def get_settings(env_file: Optional[str] = None) -> SimulationConfig:
    """Return the application-wide ``SimulationConfig`` (cached).

    The config is loaded once and memoised.  Call
    ``get_settings.cache_clear()`` in tests to force a reload.

    Args:
        env_file: Optional explicit path to a ``.env`` file.

    Returns:
        Fully populated ``SimulationConfig``.
    """
    return load_config(env_file=env_file)
