"""
Interface layer: Streamlit web GUI.

Provides a real-time dashboard for the Human Decision Simulator:
  - Live progress bars for energy, stress, and hunger.
  - Current decision with confidence score.
  - Per-action desirability bar chart.
  - Scrollable inference log.
  - Scenario selector, start / stop, and reset controls.

Run with::

    streamlit run interfaces/web/streamlit_app.py

from the ``nars_decision_agent`` directory.
"""

from __future__ import annotations

import sys
import time
import queue as _queue
import threading
from pathlib import Path
from typing import List, Optional

# Ensure the project root is on sys.path when run directly
_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

import streamlit as st

from app.config import SimulationConfig
from application.agent import SCENARIOS, AgentLoop, StepResult
from infrastructure.config_loader import load_config

# ---------------------------------------------------------------------------
# Page configuration
# ---------------------------------------------------------------------------

st.set_page_config(
    page_title="NARS Decision Simulator",
    page_icon="🧠",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------------------------------------------------------
# Session-state initialisation
# ---------------------------------------------------------------------------


def _init_state() -> None:
    """Bootstrap Streamlit session-state keys on first run."""
    defaults = {
        "loop": None,
        "history": [],
        "running": False,
        "step_count": 0,
        "current_result": None,
        "scenario": "default",
        "max_steps": 30,
        "step_delay": 0.5,
        "config": None,
        "log_lines": [],
        "thread": None,
        "result_queue": None,
        "stop_event": None,
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val


_init_state()

# ---------------------------------------------------------------------------
# Helper: build + initialise a fresh AgentLoop
# ---------------------------------------------------------------------------


def _make_loop(scenario: str, max_steps: int) -> AgentLoop:
    config: SimulationConfig = load_config()
    config.max_steps = max_steps
    loop = AgentLoop(config=config, scenario=scenario)
    loop.setup()
    return loop


# ---------------------------------------------------------------------------
# Background simulation thread
# ---------------------------------------------------------------------------


def _run_simulation(
    loop: AgentLoop,
    delay: float,
    result_queue: "_queue.Queue[Optional[StepResult]]",
    stop_event: threading.Event,
) -> None:
    """Worker function executed in a background thread.

    Receives all inputs as arguments so it never touches
    ``st.session_state`` (which is not accessible outside the Streamlit
    script-run context).  Results are pushed onto a thread-safe queue;
    the main Streamlit thread drains that queue on each rerun.
    """
    for result in loop.run(step_delay=0.0):
        if stop_event.is_set():
            break
        result_queue.put(result)
        time.sleep(delay)
    result_queue.put(None)  # sentinel — signals simulation finished


# ---------------------------------------------------------------------------
# Sidebar controls
# ---------------------------------------------------------------------------


def _render_sidebar() -> None:
    with st.sidebar:
        st.title("🧠 NARS Agent Controls")
        st.markdown("---")

        # Scenario selector
        scenario = st.selectbox(
            "Scenario",
            options=list(SCENARIOS.keys()),
            index=list(SCENARIOS.keys()).index(st.session_state["scenario"]),
            help="Select a pre-configured initial state scenario.",
        )

        # Simulation parameters
        max_steps = st.slider(
            "Max Steps", min_value=5, max_value=100,
            value=st.session_state["max_steps"], step=5,
        )
        step_delay = st.slider(
            "Step Delay (s)", min_value=0.1, max_value=3.0,
            value=st.session_state["step_delay"], step=0.1,
        )

        st.markdown("---")

        # Start / Stop / Reset
        col1, col2 = st.columns(2)
        start_clicked = col1.button(
            "▶ Start",
            disabled=st.session_state["running"],
            use_container_width=True,
        )
        stop_clicked = col2.button(
            "⏹ Stop",
            disabled=not st.session_state["running"],
            use_container_width=True,
        )
        reset_clicked = st.button("↺ Reset", use_container_width=True)

        st.markdown("---")
        st.caption(
            "**NARS backend**: Python engine\n\n"
            "Set `NARS_USE_OPENNARS=true` in `.env` to use OpenNARS JAR."
        )

    # ---- Handle button actions ----
    if start_clicked and not st.session_state["running"]:
        st.session_state["scenario"] = scenario
        st.session_state["max_steps"] = max_steps
        st.session_state["step_delay"] = step_delay
        st.session_state["history"] = []
        st.session_state["log_lines"] = []
        st.session_state["step_count"] = 0
        st.session_state["current_result"] = None
        loop = _make_loop(scenario, max_steps)
        st.session_state["loop"] = loop
        result_queue: _queue.Queue[Optional[StepResult]] = _queue.Queue()
        stop_event = threading.Event()
        st.session_state["result_queue"] = result_queue
        st.session_state["stop_event"] = stop_event
        st.session_state["running"] = True
        thread = threading.Thread(
            target=_run_simulation,
            args=(loop, step_delay, result_queue, stop_event),
            daemon=True,
        )
        st.session_state["thread"] = thread
        thread.start()

    if stop_clicked:
        st.session_state["running"] = False
        stop_ev = st.session_state.get("stop_event")
        if stop_ev:
            stop_ev.set()
        if st.session_state["loop"]:
            st.session_state["loop"].stop()

    if reset_clicked:
        st.session_state["running"] = False
        if st.session_state["loop"]:
            st.session_state["loop"].stop()
        st.session_state["loop"] = None
        st.session_state["history"] = []
        st.session_state["log_lines"] = []
        st.session_state["step_count"] = 0
        st.session_state["current_result"] = None
        st.rerun()


# ---------------------------------------------------------------------------
# Main dashboard
# ---------------------------------------------------------------------------


def _render_state_metrics(result: Optional[StepResult]) -> None:
    """Render top-row state metrics."""
    st.subheader("🔵 Agent Internal State")
    if result is None:
        st.info("Run a simulation to see the agent state.")
        return

    s = result.new_state
    col1, col2, col3, col4 = st.columns(4)
    col1.metric("⚡ Energy", f"{s.energy:.1f}", delta=f"{s.energy - result.prev_state.energy:+.1f}")
    col2.metric("😰 Stress", f"{s.stress:.1f}", delta=f"{s.stress - result.prev_state.stress:+.1f}", delta_color="inverse")
    col3.metric("🍔 Hunger", f"{s.hunger:.1f}", delta=f"{s.hunger - result.prev_state.hunger:+.1f}", delta_color="inverse")
    col4.metric("📅 Deadline", s.deadline.value.upper())

    # Progress bars
    st.progress(s.energy / 100.0, text=f"Energy  {s.energy:.1f} / 100")
    st.progress(s.stress / 100.0, text=f"Stress  {s.stress:.1f} / 100")
    st.progress(s.hunger / 100.0, text=f"Hunger  {s.hunger:.1f} / 100")


def _render_decision_panel(result: Optional[StepResult]) -> None:
    """Render the current decision and scores."""
    st.subheader("🧠 Current Decision")
    if result is None:
        st.info("No decision yet.")
        return

    action_emoji = {"study": "📚", "rest": "😴", "eat": "🍽️"}
    emoji = action_emoji.get(result.action.value, "❓")
    st.markdown(
        f"### {emoji} **{result.action.value.upper()}**  "
        f"— confidence `{result.confidence:.3f}`"
    )
    st.markdown(f"*Step {result.step} of {st.session_state['max_steps']}*")

    # Bar chart of action scores
    import pandas as pd

    scores_df = pd.DataFrame(
        {
            "Action": list(result.scores.keys()),
            "Score": list(result.scores.values()),
        }
    )
    scores_df = scores_df.sort_values("Score", ascending=False)
    st.bar_chart(scores_df.set_index("Action"), height=200)


def _render_log_panel() -> None:
    """Render the scrollable simulation log."""
    st.subheader("📋 Simulation Log")
    log_lines: List[str] = st.session_state.get("log_lines", [])
    if not log_lines:
        st.caption("Log is empty. Start the simulation.")
        return
    # Show most-recent 50 lines in a code block
    display = "\n".join(log_lines[-50:])
    st.code(display, language=None)


def _render_history_chart() -> None:
    """Render a line chart of state variable history."""
    history: List[StepResult] = st.session_state.get("history", [])
    if len(history) < 2:
        return
    import pandas as pd

    st.subheader("📈 State History")
    rows = []
    for r in history:
        rows.append(
            {
                "Step": r.step,
                "Energy": r.new_state.energy,
                "Stress": r.new_state.stress,
                "Hunger": r.new_state.hunger,
            }
        )
    df = pd.DataFrame(rows).set_index("Step")
    st.line_chart(df, height=250)


def _render_nars_inference(result: Optional[StepResult]) -> None:
    """Render the most recent NARS inference traces."""
    if result is None:
        return
    with st.expander("🔍 NARS Inference Traces (last step)", expanded=False):
        inferences = result.nars_inferences[-10:]
        if inferences:
            for inf in inferences:
                st.code(inf, language=None)
        else:
            st.caption("No new inferences for this step.")


# ---------------------------------------------------------------------------
# App entry point
# ---------------------------------------------------------------------------


def main() -> None:
    """Streamlit app entry point."""
    st.title("🧠 Human Decision Simulator — NARS Cognitive Agent")
    st.caption(
        "An autonomous agent that selects between **study**, **rest**, and **eat** "
        "using Non-Axiomatic Reasoning (NARS) under uncertainty and conflicting goals."
    )

    _render_sidebar()

    # Drain results produced by the background thread into session state.
    # This runs on the main Streamlit thread where session_state is safe to write.
    result_q: Optional[_queue.Queue] = st.session_state.get("result_queue")
    if result_q is not None:
        while True:
            try:
                item = result_q.get_nowait()
                if item is None:  # sentinel — simulation finished
                    st.session_state["running"] = False
                    break
                st.session_state["history"].append(item)
                st.session_state["current_result"] = item
                st.session_state["step_count"] = item.step
                log_entry = (
                    f"Step {item.step:3d} | "
                    f"{item.action.value.upper():<5} "
                    f"(conf={item.confidence:.3f}) | "
                    f"E={item.new_state.energy:.0f} "
                    f"S={item.new_state.stress:.0f} "
                    f"H={item.new_state.hunger:.0f}"
                )
                st.session_state["log_lines"].append(log_entry)
            except _queue.Empty:
                break

    # Auto-refresh while the simulation is running
    if st.session_state["running"]:
        time.sleep(0.3)
        st.rerun()

    result: Optional[StepResult] = st.session_state.get("current_result")

    # Layout
    col_left, col_right = st.columns([3, 2])

    with col_left:
        _render_state_metrics(result)
        st.markdown("---")
        _render_history_chart()

    with col_right:
        _render_decision_panel(result)
        st.markdown("---")
        _render_nars_inference(result)

    st.markdown("---")
    _render_log_panel()


main()
