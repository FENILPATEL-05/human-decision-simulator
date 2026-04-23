"""
App layer: Main entry point.

Dispatches to the appropriate interface (CLI or Streamlit) based on
command-line arguments.

Usage::

    # Run CLI simulation (default)
    python app/main.py

    # Run CLI with options
    python app/main.py cli --scenario exam_pressure --steps 30 --verbose

    # Launch Streamlit GUI (delegates to `streamlit run`)
    python app/main.py gui
"""

from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

# ---------------------------------------------------------------------------
# Ensure project root is on sys.path when run directly
# ---------------------------------------------------------------------------

_PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(_PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(_PROJECT_ROOT))

# ---------------------------------------------------------------------------
# Sub-command handlers
# ---------------------------------------------------------------------------


def _run_cli(args: argparse.Namespace) -> None:
    """Invoke the CLI runner with parsed arguments."""
    from interfaces.cli.cli_runner import run_cli

    run_cli(
        scenario=args.scenario,
        steps=args.steps,
        delay=args.delay,
        verbose=args.verbose,
    )


def _run_gui(args: argparse.Namespace) -> None:
    """Launch Streamlit on the web GUI module."""
    gui_path = _PROJECT_ROOT / "interfaces" / "web" / "streamlit_app.py"
    if not gui_path.exists():
        print(f"ERROR: Streamlit app not found at {gui_path}", file=sys.stderr)
        sys.exit(1)

    port = getattr(args, "port", 8501)
    cmd = [
        sys.executable, "-m", "streamlit", "run",
        str(gui_path),
        "--server.port", str(port),
        "--server.address", "localhost",
    ]
    print(f"Starting Streamlit GUI on http://localhost:{port} …")
    try:
        subprocess.run(cmd, check=True)
    except KeyboardInterrupt:
        print("\nStreamlit server stopped.")


# ---------------------------------------------------------------------------
# Argument parser
# ---------------------------------------------------------------------------


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="main",
        description=(
            "Human Decision Simulator — NARS Cognitive Agent\n"
            "Run `main.py cli --help` or `main.py gui --help` for details."
        ),
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    sub = parser.add_subparsers(dest="command", metavar="COMMAND")

    # ---- CLI sub-command ----
    from application.agent import SCENARIOS

    cli_parser = sub.add_parser("cli", help="Run simulation in the terminal.")
    cli_parser.add_argument(
        "--scenario",
        choices=list(SCENARIOS.keys()),
        default="default",
        help="Scenario preset (default: 'default').",
    )
    cli_parser.add_argument(
        "--steps", type=int, default=20, metavar="N",
        help="Number of simulation steps (default: 20).",
    )
    cli_parser.add_argument(
        "--delay", type=float, default=0.5, metavar="SECS",
        help="Seconds between steps (default: 0.5).",
    )
    cli_parser.add_argument(
        "--verbose", action="store_true",
        help="Print NARS inference traces.",
    )

    # ---- GUI sub-command ----
    gui_parser = sub.add_parser("gui", help="Launch Streamlit dashboard.")
    gui_parser.add_argument(
        "--port", type=int, default=8501,
        help="Port for Streamlit server (default: 8501).",
    )

    return parser


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------


def main(argv: list[str] | None = None) -> None:
    parser = _build_parser()
    args = parser.parse_args(argv)

    if args.command == "gui":
        _run_gui(args)
    else:
        # Default to CLI (also handles bare `python main.py` with no subcommand)
        if args.command is None:
            args.scenario = "default"
            args.steps = 20
            args.delay = 0.5
            args.verbose = False
        _run_cli(args)


if __name__ == "__main__":
    main()
