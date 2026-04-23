"""
Interface layer: Streamlit web GUI.

Human Decision Simulator — NARS Cognitive Agent
© 2026 Fenil Patel. All rights reserved.
https://github.com/FENILPATEL-05/human-decision-simulator

Provides a real-time dashboard for the Human Decision Simulator:
  - Live progress bars for energy, stress, and hunger.
  - Current decision with confidence score.
  - Per-action desirability bar chart.
  - Scrollable inference log.
  - Scenario selector, start / stop, and reset controls.

Run with::

    streamlit run interfaces/web/streamlit_app.py

from the ``nars_decision_agent`` directory.

NOTICE: This software is proprietary and confidential. Unauthorized copying,
modification, or distribution is strictly prohibited. For licensing inquiries,
please contact: fenilpatel5211@gmail.com

See LICENSE file for complete terms.
"""

from __future__ import annotations

import queue as _queue
import sys
import threading
import time
from pathlib import Path
from typing import List, Optional

import pandas as pd
import streamlit as st

# Ensure the project root is on sys.path when run directly
_ROOT = Path(__file__).resolve().parents[2]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))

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
    menu_items={
        "About": (
            "Human Decision Simulator — NARS Cognitive Agent\n"
            "Version 1.0 | © 2026 Fenil Patel"
        )
    },
)

# ---------------------------------------------------------------------------
# CSS
# ---------------------------------------------------------------------------

st.markdown(
    """
    <style>
    [data-testid="stMetric"] {
        background-color: rgba(15, 76, 117, 0.05);
        padding: 1.5rem;
        border-radius: 8px;
        border-left: 4px solid #3282B8;
    }
    .status-badge {
        display: inline-block;
        padding: 0.4rem 1rem;
        border-radius: 20px;
        font-weight: 600;
        font-size: 0.85rem;
        color: white;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# ---------------------------------------------------------------------------
# Session-state initialisation
# ---------------------------------------------------------------------------


def _init_state() -> None:
    """Bootstrap Streamlit session-state keys on first run."""
    defaults: dict = {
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
    """Worker executed in a background thread.

    Pushes StepResult objects onto result_queue; sends None as a sentinel
    when the simulation ends.  Never touches st.session_state.
    """
    for result in loop.run(step_delay=0.0):
        if stop_event.is_set():
            break
        result_queue.put(result)
        time.sleep(delay)
    result_queue.put(None)


# ---------------------------------------------------------------------------
# Sidebar
# ---------------------------------------------------------------------------

_SCENARIO_DESCRIPTIONS = {
    "default":       "Balanced state — good for initial exploration",
    "exam_pressure": "High stress & deadline — challenging scenario",
    "exhausted":     "Low energy — recovery scenario",
    "starving":      "High hunger — survival priority",
    "conflict":      "Extreme conflict — all needs critical",
}


def _render_sidebar() -> None:
    with st.sidebar:
        st.markdown("### ⚙️ Simulation Controls")

        running = st.session_state["running"]
        badge_color = "#06A77D" if running else "#888888"
        badge_text  = "▶ RUNNING" if running else "⏸ IDLE"
        st.markdown(
            f'<span class="status-badge" style="background:{badge_color};">'
            f"{badge_text}</span>",
            unsafe_allow_html=True,
        )

        st.markdown("---")

        st.markdown("#### 🎯 Scenario Setup")
        scenario = st.selectbox(
            "Select Scenario",
            options=list(SCENARIOS.keys()),
            index=list(SCENARIOS.keys()).index(st.session_state["scenario"]),
            help="Choose a pre-configured initial state.",
        )
        st.caption(f"💡 {_SCENARIO_DESCRIPTIONS.get(scenario, '')}")

        st.markdown("---")

        st.markdown("#### ⏱️ Timing & Steps")
        col_steps, col_delay = st.columns(2)
        with col_steps:
            max_steps = st.number_input(
                "Max Steps",
                min_value=5, max_value=100,
                value=st.session_state["max_steps"], step=5,
                help="Total simulation steps",
            )
        with col_delay:
            step_delay = st.number_input(
                "Delay (s)",
                min_value=0.1, max_value=3.0,
                value=st.session_state["step_delay"], step=0.1,
                format="%.1f",
                help="Pause between steps",
            )

        st.markdown("---")

        st.markdown("#### 🎮 Actions")
        col1, col2, col3 = st.columns(3)
        start_clicked = col1.button(
            "▶ Start",
            disabled=running,
            use_container_width=True,
        )
        stop_clicked = col2.button(
            "⏹ Stop",
            disabled=not running,
            use_container_width=True,
        )
        reset_clicked = col3.button("↺ Reset", use_container_width=True)

        st.markdown("---")

        st.markdown("#### ℹ️ Backend Info")
        st.info(
            "**NARS Engine**: Python\n\n"
            "For OpenNARS: Set `NARS_USE_OPENNARS=true` in `.env`"
        )

        st.markdown("---")

        st.markdown("#### ⚖️ Legal")
        st.caption(
            "**© 2026 Fenil Patel**\n\n"
            "Proprietary Software · All rights reserved\n\n"
            "📧 [Contact](mailto:fenilpatel5211@gmail.com)"
        )

    # ── Button actions (outside `with st.sidebar` so they apply globally) ──

    if start_clicked and not running:
        st.session_state.update(
            scenario=scenario,
            max_steps=max_steps,
            step_delay=step_delay,
            history=[],
            log_lines=[],
            step_count=0,
            current_result=None,
        )
        loop = _make_loop(scenario, max_steps)
        st.session_state["loop"] = loop
        q: _queue.Queue[Optional[StepResult]] = _queue.Queue()
        ev = threading.Event()
        st.session_state["result_queue"] = q
        st.session_state["stop_event"] = ev
        st.session_state["running"] = True
        t = threading.Thread(
            target=_run_simulation,
            args=(loop, step_delay, q, ev),
            daemon=True,
        )
        st.session_state["thread"] = t
        t.start()

    if stop_clicked:
        st.session_state["running"] = False
        ev = st.session_state.get("stop_event")
        if ev:
            ev.set()
        if st.session_state["loop"]:
            st.session_state["loop"].stop()

    if reset_clicked:
        st.session_state["running"] = False
        if st.session_state["loop"]:
            st.session_state["loop"].stop()
        st.session_state.update(
            loop=None,
            history=[],
            log_lines=[],
            step_count=0,
            current_result=None,
        )
        st.rerun()


# ---------------------------------------------------------------------------
# Dashboard panels
# ---------------------------------------------------------------------------

_DEADLINE_EMOJI = {"low": "🟢", "medium": "🟡", "high": "🔴"}
_ACTION_EMOJI   = {"study": "📚", "rest": "😴", "eat": "🍽️"}
_ACTION_COLOR   = {"study": "#667eea", "rest": "#764ba2", "eat": "#f093fb"}


def _render_state_metrics(result: Optional[StepResult]) -> None:
    st.subheader("📊 Agent Internal State")
    if result is None:
        st.info("👉 Start a simulation to visualize the agent state in real-time.", icon="ℹ️")
        return

    s  = result.new_state
    ps = result.prev_state

    # ── Top metric row ─────────────────────────────────────────────
    c1, c2, c3, c4 = st.columns(4)
    c1.metric(
        f"{'🟢' if s.energy > 50 else '🟡' if s.energy > 25 else '🔴'} Energy",
        f"{s.energy:.0f}",
        delta=f"{s.energy - ps.energy:+.0f}",
    )
    c2.metric(
        f"{'🟢' if s.stress < 40 else '🟡' if s.stress < 70 else '🔴'} Stress",
        f"{s.stress:.0f}",
        delta=f"{s.stress - ps.stress:+.0f}",
        delta_color="inverse",
    )
    c3.metric(
        f"{'🟢' if s.hunger < 50 else '🟡' if s.hunger < 75 else '🔴'} Hunger",
        f"{s.hunger:.0f}",
        delta=f"{s.hunger - ps.hunger:+.0f}",
        delta_color="inverse",
    )
    c4.metric(
        f"{_DEADLINE_EMOJI.get(s.deadline.value, '❓')} Deadline",
        s.deadline.value.upper(),
    )

    # ── Progress bars ──────────────────────────────────────────────
    st.markdown("##### 📈 Detailed Metrics")
    st.progress(s.energy / 100.0, text=f"Energy: {s.energy:.1f} / 100")
    st.progress(s.stress / 100.0, text=f"Stress: {s.stress:.1f} / 100")
    st.progress(s.hunger / 100.0, text=f"Hunger: {s.hunger:.1f} / 100")


def _render_decision_panel(result: Optional[StepResult]) -> None:
    st.subheader("🎯 Decision Analysis")
    if result is None:
        st.warning("👈 Start simulation to see decisions", icon="⚠️")
        return

    action  = result.action.value
    emoji   = _ACTION_EMOJI.get(action, "❓")
    color   = _ACTION_COLOR.get(action, "#667eea")
    conf    = int(result.confidence * 100)

    # Single-line HTML avoids Streamlit's 4-space code-block quirk
    st.markdown(
        f'<div style="background:linear-gradient(135deg,{color}99,{color}55);'
        f'padding:2rem;border-radius:12px;text-align:center;border:2px solid {color};margin:1rem 0;">'
        f'<div style="font-size:4rem;">{emoji}</div>'
        f'<div style="font-size:1.8rem;font-weight:bold;color:white;">{action.upper()}</div>'
        f'<div style="font-size:0.95rem;color:rgba(255,255,255,0.9);">Confidence: <strong>{conf}%</strong></div>'
        f'<div style="font-size:0.85rem;color:rgba(255,255,255,0.8);margin-top:0.5rem;">'
        f'Step {result.step} / {st.session_state["max_steps"]}</div>'
        f'</div>',
        unsafe_allow_html=True,
    )

    st.markdown("##### 📊 Action Desirability Scores")
    scores_df = (
        pd.DataFrame({"Action": list(result.scores.keys()), "Score": list(result.scores.values())})
        .sort_values("Score", ascending=False)
        .set_index("Action")
    )
    st.bar_chart(scores_df, height=250)


def _render_history_chart() -> None:
    history: List[StepResult] = st.session_state.get("history", [])
    if len(history) < 2:
        return
    st.subheader("📈 State History")
    df = pd.DataFrame(
        [{"Step": r.step, "Energy": r.new_state.energy,
          "Stress": r.new_state.stress, "Hunger": r.new_state.hunger}
         for r in history]
    ).set_index("Step")
    st.line_chart(df, height=250)


def _render_nars_inference(result: Optional[StepResult]) -> None:
    if result is None:
        return
    with st.expander("🔍 NARS Inference Traces (last step)", expanded=False):
        inferences = result.nars_inferences[-10:]
        if inferences:
            for inf in inferences:
                st.code(inf, language=None)
        else:
            st.caption("No new inferences for this step.")


def _render_log_panel() -> None:
    st.subheader("📋 Simulation Log")
    log_lines: List[str] = st.session_state.get("log_lines", [])
    if not log_lines:
        st.caption("Log is empty. Start the simulation.")
        return
    st.code("\n".join(log_lines[-50:]), language=None)


# ---------------------------------------------------------------------------
# App entry point
# ---------------------------------------------------------------------------


def main() -> None:
    st.title("🧠 Human Decision Simulator — NARS Cognitive Agent")
    st.caption(
        "An autonomous agent that selects between **study**, **rest**, and **eat** "
        "using Non-Axiomatic Reasoning (NARS) under uncertainty and conflicting goals. "
        "| © 2026 [Fenil Patel](mailto:fenilpatel5211@gmail.com) · All rights reserved."
    )

    _render_sidebar()

    # Drain results from the background thread (safe: main Streamlit thread only)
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
                st.session_state["log_lines"].append(
                    f"Step {item.step:3d} | "
                    f"{item.action.value.upper():<5} "
                    f"(conf={item.confidence:.3f}) | "
                    f"E={item.new_state.energy:.0f} "
                    f"S={item.new_state.stress:.0f} "
                    f"H={item.new_state.hunger:.0f}"
                )
            except _queue.Empty:
                break

    if st.session_state["running"]:
        time.sleep(0.3)
        st.rerun()

    result: Optional[StepResult] = st.session_state.get("current_result")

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

    st.markdown("---")
    st.caption(
        "**Human Decision Simulator — NARS Cognitive Agent** · "
        "© 2026 Fenil Patel · Proprietary Software · "
        "[Contact](mailto:fenilpatel5211@gmail.com) · "
        "[GitHub](https://github.com/FENILPATEL-05/human-decision-simulator)"
    )


main()
