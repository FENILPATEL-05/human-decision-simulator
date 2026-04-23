<div align="center">

# 🧠 Human Decision Simulator - NARS Cognitive Agent

[![GitHub](https://img.shields.io/badge/GitHub-FENILPATEL--05-181717?logo=github)](https://github.com/FENILPATEL-05/human-decision-simulator)
[![License](https://img.shields.io/badge/License-Proprietary-red)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.10%2B-blue?logo=python)](https://www.python.org/)
[![Streamlit](https://img.shields.io/badge/Streamlit-1.35%2B-FF4B4B?logo=streamlit)](https://streamlit.io/)
[![Status](https://img.shields.io/badge/Status-Active-brightgreen)](README.md)

An advanced cognitive simulation engine that models human-like decisions under uncertainty,
combining NARS-based reasoning, dynamic goal arbitration, and real-time interactive visualization.

🚀 [Quick Start](#setup) | 🧩 [Key Features](#key-features) | 🏗️ [Architecture](#architecture) | 📖 [Documentation](#project-structure)

</div>

---

## 📋 Table of Contents

- [Overview](#overview)
- [Key Features](#key-features)
- [Architecture](#architecture)
- [Project Structure](#project-structure)
- [Setup](#setup)
- [Running the CLI](#running-the-cli)
- [Running the Streamlit GUI](#running-the-streamlit-gui)
- [Example Output](#example-output)
- [Configuration](#configuration)
- [Using OpenNARS](#using-opennars)
- [Running Tests](#running-tests)
- [License](#license)
- [Contact](#contact)

---

## 📋 Overview

The agent maintains three internal state variables (energy, stress, hunger) and one
categorical variable (deadline urgency). At each simulation step it must choose
between three actions:

| Action  | Effect |
|---------|--------|
| **study** | −10 energy, +15 stress, +8 hunger |
| **rest**  | +20 energy, −20 stress, +5 hunger |
| **eat**   | +10 energy, −5 stress, −30 hunger |

Two goals compete at all times:
- **pass_exam** — succeed academically (priority 0.8)
- **maintain_health** — stay physically well (priority 0.7)

The NARS engine performs multi-hop deductive inference over these goals and the
agent's current perceptual state to derive the most desirable action.

---

## Key Features

✅ **NARS-Powered Reasoning** — Non-Axiomatic Reasoning System for bounded rationality  
✅ **Multi-Goal Arbitration** — Dynamic priority balancing between competing objectives  
✅ **Realistic State Management** — Energy, stress, hunger with realistic action effects  
✅ **Layered Architecture** — Clean separation of concerns (domain, application, infrastructure)  
✅ **Real-Time GUI** — Interactive Streamlit dashboard with live visualizations  
✅ **CLI Interface** — Rich terminal UI for headless operation  
✅ **Extensible Rules** — Define custom NARS rules in Narsese notation  
✅ **Comprehensive Testing** — Unit tests, integration tests, and example test cases  
✅ **Production-Ready** — Proper logging, error handling, and configuration management  

---

## Architecture

The project follows a strict **layered architecture** where dependencies flow
inward (interface → application → domain) and outward (infrastructure adapts
domain models for external systems).

```
┌────────────────────────────────────┐
│         interfaces/                │  CLI & Streamlit — user-facing I/O
│   cli/cli_runner.py                │
│   web/streamlit_app.py             │
├────────────────────────────────────┤
│         application/               │  Use-cases — agent loop orchestration
│   agent.py          ← AgentLoop   │
│   perception.py     ← State→Narsese│
│   decision_engine.py← NARS decide │
│   feedback.py       ← Reinforce   │
├────────────────────────────────────┤
│         domain/                    │  Business logic — pure Python, no I/O
│   state.py    ← AgentState        │
│   actions.py  ← ActionType+effects│
│   goals.py    ← GoalSet           │
├────────────────────────────────────┤
│         infrastructure/            │  Technical adapters
│   nars/nars_interface.py ← NARS  │
│   nars/nars_rules.nal    ← Rules  │
│   logging/logger.py      ← Logs   │
│   config_loader.py       ← Env    │
└────────────────────────────────────┘
```

### NARS Reasoning Loop

```
AgentState
    │
    ▼ perception.py
Narsese sentences  ──────► BeliefBase (rules + percepts)
                                │
                                ▼ PythonNARSEngine.run_cycles()
                           Forward-chaining deduction
                           (A→B) ∧ (B→C) ⟹ (A→C)
                                │
                                ▼ compute_action_scores()
                           Desirability: Σ priority(g) × E[belieft(action→g)]
                                │
                                ▼ Tie-break with salience
                           Chosen action + confidence
                                │
                                ▼ apply_action()
                           New AgentState
                                │
                                ▼ feedback.py
                           Reinforcement belief injected back to NARS
```

---

## Project Structure

```
nars_decision_agent/
├── app/
│   ├── __init__.py
│   ├── main.py          ← entry point; dispatches to CLI or GUI
│   ├── config.py        ← typed SimulationConfig / NARSConfig dataclasses
│   └── settings.py      ← get_settings() helper (loads .env, cached)
│
├── domain/
│   ├── __init__.py
│   ├── state.py         ← AgentState, DeadlineLevel
│   ├── actions.py       ← ActionType, ActionEffect, apply_action()
│   └── goals.py         ← Goal, GoalSet
│
├── application/
│   ├── __init__.py
│   ├── agent.py         ← AgentLoop, StepResult, SCENARIOS
│   ├── perception.py    ← state_to_narsese(), compute_salience_weights()
│   ├── decision_engine.py ← DecisionEngine.decide()
│   └── feedback.py      ← send_feedback()
│
├── infrastructure/
│   ├── __init__.py
│   ├── nars/
│   │   ├── __init__.py
│   │   ├── nars_interface.py  ← TruthValue, PythonNARSEngine, NARSInterface
│   │   └── nars_rules.nal     ← world-knowledge rules in Narsese
│   ├── logging/
│   │   ├── __init__.py
│   │   └── logger.py    ← get_logger() → console + JSON Lines file
│   └── config_loader.py ← load_config() parses .env → SimulationConfig
│
├── interfaces/
│   ├── __init__.py
│   ├── cli/
│   │   ├── __init__.py
│   │   └── cli_runner.py      ← rich terminal UI
│   └── web/
│       ├── __init__.py
│       └── streamlit_app.py   ← real-time Streamlit dashboard
│
├── tests/
│   ├── __init__.py
│   ├── test_agent.py          ← AgentLoop integration tests
│   ├── test_environment.py    ← domain model unit tests
│   └── test_decision.py       ← NARS engine + decision tests
│
├── requirements.txt
├── README.md
└── .env
```

---

## Setup

### Prerequisites

- Python 3.10 or later
- pip

### Install

```bash
cd nars_decision_agent
pip install -r requirements.txt
```

### Configure

Edit **.env** (or set environment variables) to tune simulation parameters.
The defaults work out of the box — no changes required for a first run.

---

## Running the CLI

Run from inside the `nars_decision_agent/` directory:

```bash
# Default scenario — 20 steps
python app/main.py cli

# Exam-pressure scenario — 30 steps with verbose NARS traces
python app/main.py cli --scenario exam_pressure --steps 30 --verbose

# Exhausted agent — faster pace
python app/main.py cli --scenario exhausted --steps 25 --delay 0.2

# See all options
python app/main.py cli --help
```

### Available scenarios

| Name            | Energy | Stress | Hunger | Deadline |
|-----------------|--------|--------|--------|----------|
| `default`       | 70     | 30     | 40     | medium   |
| `exam_pressure` | 65     | 55     | 35     | high     |
| `exhausted`     | 20     | 70     | 50     | medium   |
| `starving`      | 60     | 40     | 85     | low      |
| `conflict`      | 25     | 60     | 78     | high     |

---

## Running the Streamlit GUI

```bash
# From nars_decision_agent/ directory
python app/main.py gui

# Or directly with Streamlit
streamlit run interfaces/web/streamlit_app.py
```

Then open **http://localhost:8501** in your browser.

### GUI Features

- **Sidebar**: select scenario, set max steps and step delay, Start / Stop / Reset
- **State panel**: live progress bars + delta metrics for energy, stress, hunger
- **Decision panel**: chosen action + confidence + bar chart of all action scores
- **History chart**: line chart of all three state variables over time
- **NARS traces**: expandable section showing the latest inference derivations
- **Log panel**: scrollable step-by-step simulation log

---

## Example Output

```
════════════════════════════════════════════════════════
  HUMAN DECISION SIMULATOR — NARS AGENT
════════════════════════════════════════════════════════
  Scenario   : exam_pressure
  Max steps  : 20
  Cycles/step: 20
  NARS mode  : Python engine (NARS fallback)
────────────────────────────────────────────────────────

╔══════════════════════════════════════════════╗
║         AGENT STATE — STEP    1              ║
╚══════════════════════════════════════════════╝
  Energy   [████████████████░░░░░░░░░░░░]  65.0
  Stress   [█████████████████░░░░░░░░░░░]  55.0
  Hunger   [████████████░░░░░░░░░░░░░░░░]  35.0
  Deadline HIGH

  Decision: STUDY  (confidence=0.847)

  Action desirability scores:
    study    [████████████████████]  0.8473
    rest     [██████████████░░░░░░]  0.6112
    eat      [████████░░░░░░░░░░░░]  0.4330
  Elapsed: 3.1 ms

...

════════════════════════════════════════════════════════
  Simulation complete  (20 steps)
  Action distribution:
    study    12 times
    rest      5 times
    eat       3 times
  Final state: energy=41.0  stress=62.0  hunger=45.0
════════════════════════════════════════════════════════
```

---

## Configuration

All parameters live in **`.env`**:

| Variable               | Default       | Description                              |
|------------------------|---------------|------------------------------------------|
| `SIM_MAX_STEPS`        | `50`          | Steps per simulation episode             |
| `SIM_STEP_DELAY_MS`    | `500`         | CLI pause between steps (ms)             |
| `LOG_DIR`              | `logs`        | Directory for JSON Lines log files       |
| `LOG_LEVEL`            | `INFO`        | Python log level                         |
| `INITIAL_ENERGY`       | `70.0`        | Starting energy                          |
| `INITIAL_STRESS`       | `30.0`        | Starting stress                          |
| `INITIAL_HUNGER`       | `40.0`        | Starting hunger                          |
| `INITIAL_DEADLINE`     | `medium`      | Starting deadline level                  |
| `NARS_USE_OPENNARS`    | `false`       | Launch OpenNARS JAR if available         |
| `NARS_JAR_PATH`        | `opennars.jar`| Path to OpenNARS JAR                     |
| `NARS_REASONING_CYCLES`| `20`          | Inference cycles per decision step       |
| `NARS_MEMORY_MB`       | `512`         | JVM heap for OpenNARS (MB)               |

---

## Using OpenNARS

To use the real OpenNARS engine instead of the Python fallback:

1. Download **OpenNARS-3.x.x.jar** from
   [github.com/opennars/opennars/releases](https://github.com/opennars/opennars/releases).
2. Place the JAR next to this README (or any path).
3. Ensure **Java 11+** is on your PATH.
4. In `.env` set:
   ```
   NARS_USE_OPENNARS=true
   NARS_JAR_PATH=/path/to/opennars.jar
   ```
5. Run as normal. The system automatically falls back to the Python engine if
   the JAR is unreachable.

---

## Running Tests

```bash
# From nars_decision_agent/ directory
pytest tests/ -v

# With coverage report
pytest tests/ -v --cov=. --cov-report=term-missing
```

### Test coverage highlights

| Test file              | What it covers |
|------------------------|----------------|
| `test_environment.py`  | Domain model (state, actions, goals, perception) |
| `test_decision.py`     | TruthValue arithmetic, BeliefBase, PythonNARSEngine, DecisionEngine |
| `test_agent.py`        | AgentLoop integration (setup, step, run, scenarios, callbacks) |

---

## License

**PROPRIETARY SOFTWARE** — © 2026 Fenil Patel. All rights reserved.

This software is **proprietary and confidential**. Unauthorized access, copying,
modification, or distribution is strictly prohibited without explicit written permission.

### Usage Rights

✅ **Permitted for:**
- Personal research and learning
- Non-commercial academic evaluation
- Internal evaluation (authorized parties only)

❌ **NOT Permitted without written consent:**
- Commercial use
- Modification or derivative works
- Distribution, reselling, or licensing
- Reverse engineering or decompilation
- Competing product creation

### Attribution Requirement

Any academic publication, presentation, or documentation referencing this project
**MUST include clear attribution**:

> "Human Decision Simulator — NARS Cognitive Agent © 2026 Fenil Patel"

**For licensing inquiries, permits, or commercial use**, contact:
📧 [fenilpatel5211@gmail.com](mailto:fenilpatel5211@gmail.com)

See [LICENSE](LICENSE) for complete legal terms.

---

## Contact

**Author:** Fenil Patel  
**Email:** [fenilpatel5211@gmail.com](mailto:fenilpatel5211@gmail.com)  
**Repository:** [github.com/FENILPATEL-05/human-decision-simulator](https://github.com/FENILPATEL-05/human-decision-simulator)  

---

**Last Updated:** April 23, 2026
