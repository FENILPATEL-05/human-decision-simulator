"""
Interface layer: CLI runner.

Human Decision Simulator — NARS Cognitive Agent
© 2026 Fenil Patel. All rights reserved.
https://github.com/FENILPATEL-05/human-decision-simulator

Provides a rich, colour-coded terminal interface for the Human Decision
Simulator.  The runner accepts command-line arguments to select scenarios,
set the number of steps, control refresh rate, and enable verbose NARS
inference traces.

NOTICE: This software is proprietary and confidential. Unauthorized copying,
modification, or distribution is strictly prohibited. For licensing inquiries,
please contact: fenilpatel5211@gmail.com

Usage::

    python -m interfaces.cli.cli_runner
    python -m interfaces.cli.cli_runner --scenario exam_pressure --steps 20
    python -m interfaces.cli.cli_runner --verbose --delay 1.0
"""

from __future__ import annotations

import argparse
import sys
import time
from typing import List

from application.agent import SCENARIOS, AgentLoop, StepResult
from app.config import SimulationConfig
from infrastructure.config_loader import load_config

# ANSI colour codes (works on most POSIX terminals and Windows 10+)
_C = {
    "reset": "\033[0m",
    "bold": "\033[1m",
    "green": "\033[32m",
    "yellow": "\033[33m",
    "cyan": "\033[36m",
    "red": "\033[31m",
    "magenta": "\033[35m",
    "blue": "\033[34m",
    "white": "\033[37m",
    "dim": "\033[2m",
}

_ACTION_COLORS = {
    "study": _C["cyan"],
    "rest": _C["green"],
    "eat": _C["yellow"],
}

_BAR_WIDTH = 30


# ---------------------------------------------------------------------------
# Rendering helpers
# ---------------------------------------------------------------------------


def _progress_bar(value: float, max_val: float = 100.0, width: int = _BAR_WIDTH) -> str:
    """Render a coloured ASCII progress bar."""
    ratio = max(0.0, min(1.0, value / max_val))
    filled = int(ratio * width)
    bar = "█" * filled + "░" * (width - filled)
    pct = ratio * 100.0
    if pct < 30:
        color = _C["red"]
    elif pct < 60:
        color = _C["yellow"]
    else:
        color = _C["green"]
    return f"{color}[{bar}]{_C['reset']} {value:5.1f}"


def _render_state_panel(result: StepResult) -> List[str]:
    """Return lines for the state display panel."""
    s = result.new_state
    lines = [
        f"{_C['bold']}{_C['white']}╔══════════════════════════════════════════════╗{_C['reset']}",
        f"{_C['bold']}{_C['white']}║         AGENT STATE — STEP {result.step:>4d}              ║{_C['reset']}",
        f"{_C['bold']}{_C['white']}╚══════════════════════════════════════════════╝{_C['reset']}",
        f"  Energy   {_progress_bar(s.energy)}",
        f"  Stress   {_progress_bar(s.stress)}",
        f"  Hunger   {_progress_bar(s.hunger)}",
        f"  Deadline {_C['magenta']}{s.deadline.value.upper()}{_C['reset']}",
    ]
    return lines


def _render_decision_panel(result: StepResult) -> List[str]:
    """Return lines for the decision / scores panel."""
    ac = _ACTION_COLORS.get(result.action.value, "")
    lines = [
        "",
        f"{_C['bold']}  Decision:{_C['reset']} {ac}{result.action.value.upper()}{_C['reset']}  "
        f"(confidence={result.confidence:.3f})",
        "",
        f"  {_C['dim']}Action desirability scores:{_C['reset']}",
    ]
    for action_name, score in sorted(
        result.scores.items(), key=lambda x: -x[1]
    ):
        bar_len = int(score * 20)
        bar = "▓" * bar_len + "░" * (20 - bar_len)
        color = _ACTION_COLORS.get(action_name, "")
        lines.append(
            f"    {color}{action_name:<8}{_C['reset']}  [{bar}]  {score:.4f}"
        )
    lines.append(
        f"  {_C['dim']}Elapsed: {result.elapsed_ms:.1f} ms{_C['reset']}"
    )
    return lines


def _render_inference_panel(result: StepResult, verbose: bool) -> List[str]:
    """Return NARS inference trace lines (only if verbose)."""
    if not verbose:
        return []
    lines = ["", f"  {_C['dim']}NARS inferences:{_C['reset']}"]
    # Show last 5 inferences to avoid flooding the terminal
    inferences = result.nars_inferences[-5:]
    for inf in inferences:
        lines.append(f"  {_C['dim']}  {inf}{_C['reset']}")
    if not inferences:
        lines.append(f"  {_C['dim']}  (no new inferences){_C['reset']}")
    return lines


def _print_header(scenario: str, config: SimulationConfig) -> None:
    width = 56
    title = "HUMAN DECISION SIMULATOR — NARS AGENT"
    print()
    print(f"{_C['bold']}{_C['cyan']}{'═' * width}{_C['reset']}")
    print(f"{_C['bold']}{_C['cyan']}  {title}{_C['reset']}")
    print(f"{_C['cyan']}{'═' * width}{_C['reset']}")
    print(f"  Scenario   : {_C['yellow']}{scenario}{_C['reset']}")
    print(f"  Max steps  : {config.max_steps}")
    print(f"  Cycles/step: {config.nars.reasoning_cycles}")
    print(f"  NARS mode  : {_C['green']}Python engine (NARS fallback){_C['reset']}")
    print(f"{_C['cyan']}{'─' * width}{_C['reset']}")
    print()


def _print_footer(loop: AgentLoop) -> None:
    actions = [r.action.value for r in loop.history]
    from collections import Counter
    counts = Counter(actions)
    print()
    print(f"{_C['bold']}{_C['cyan']}{'═' * 56}{_C['reset']}")
    print(f"{_C['bold']}  Simulation complete  ({loop.step_count} steps){_C['reset']}")
    print(f"  Action distribution:")
    for action, count in sorted(counts.items(), key=lambda x: -x[1]):
        color = _ACTION_COLORS.get(action, "")
        print(f"    {color}{action:<8}{_C['reset']}  {count:3d} times")
    final = loop.state
    print(f"  Final state: energy={final.energy:.1f}  "
          f"stress={final.stress:.1f}  hunger={final.hunger:.1f}")
    print(f"{_C['cyan']}{'═' * 56}{_C['reset']}")
    print()
    print(f"{_C['dim']}  Human Decision Simulator — NARS Cognitive Agent{_C['reset']}")
    print(f"{_C['dim']}  © 2026 Fenil Patel. All rights reserved.{_C['reset']}")
    print(f"{_C['dim']}  github.com/FENILPATEL-05/human-decision-simulator{_C['reset']}")
    print()


# ---------------------------------------------------------------------------
# Main runner
# ---------------------------------------------------------------------------


def run_cli(
    scenario: str = "default",
    steps: int = 20,
    delay: float = 0.5,
    verbose: bool = False,
    config: SimulationConfig | None = None,
) -> None:
    """Run the simulation with CLI output.

    Args:
        scenario: Scenario name (see ``SCENARIOS`` in agent.py).
        steps:    Number of simulation steps.
        delay:    Seconds to pause between steps.
        verbose:  If True, print NARS inference traces.
        config:   Optional config override.
    """
    if config is None:
        config = load_config()
    config.max_steps = steps

    loop = AgentLoop(config=config, scenario=scenario)
    loop.setup()

    try:
        _print_header(scenario, config)
        for result in loop.run(step_delay=0.0):
            lines = (
                _render_state_panel(result)
                + _render_decision_panel(result)
                + _render_inference_panel(result, verbose)
            )
            for line in lines:
                print(line)
            print()
            if delay > 0:
                time.sleep(delay)
        _print_footer(loop)
    except KeyboardInterrupt:
        print(f"\n{_C['yellow']}  Interrupted by user.{_C['reset']}")
    finally:
        loop.teardown()


# ---------------------------------------------------------------------------
# Argument parser
# ---------------------------------------------------------------------------


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="cli_runner",
        description="Human Decision Simulator — NARS Agent (CLI)",
    )
    parser.add_argument(
        "--scenario",
        choices=list(SCENARIOS.keys()),
        default="default",
        help="Simulation scenario preset (default: 'default').",
    )
    parser.add_argument(
        "--steps",
        type=int,
        default=20,
        metavar="N",
        help="Number of simulation steps (default: 20).",
    )
    parser.add_argument(
        "--delay",
        type=float,
        default=0.5,
        metavar="SECS",
        help="Pause between steps in seconds (default: 0.5).",
    )
    parser.add_argument(
        "--verbose",
        action="store_true",
        help="Print NARS inference traces at each step.",
    )
    return parser


def main(argv: list[str] | None = None) -> None:
    """CLI entry point."""
    parser = _build_parser()
    args = parser.parse_args(argv)
    run_cli(
        scenario=args.scenario,
        steps=args.steps,
        delay=args.delay,
        verbose=args.verbose,
    )


if __name__ == "__main__":
    main()
