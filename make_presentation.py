"""
Generate the classroom presentation for Human-Like Decision-Making Simulator.

Run:
    python make_presentation.py

Output:
    NARS_Decision_Simulator_Presentation.pptx
"""

from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt
import copy

# ---------------------------------------------------------------------------
# Color palette
# ---------------------------------------------------------------------------
DARK_BG    = RGBColor(0x1A, 0x1A, 0x2E)   # deep navy
ACCENT     = RGBColor(0x16, 0x21, 0x3E)   # mid navy
HIGHLIGHT  = RGBColor(0x0F, 0x3A, 0x60)   # blue
GOLD       = RGBColor(0xFF, 0xC1, 0x07)   # amber/gold
WHITE      = RGBColor(0xFF, 0xFF, 0xFF)
LIGHT_GREY = RGBColor(0xCC, 0xCC, 0xCC)
GREEN      = RGBColor(0x28, 0xA7, 0x45)
ORANGE     = RGBColor(0xFD, 0x7E, 0x14)
RED        = RGBColor(0xDC, 0x35, 0x45)

SLIDE_W = Inches(13.33)
SLIDE_H = Inches(7.5)

prs = Presentation()
prs.slide_width  = SLIDE_W
prs.slide_height = SLIDE_H

BLANK = prs.slide_layouts[6]   # completely blank layout


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def bg(slide, color: RGBColor = DARK_BG):
    """Fill slide background with solid color."""
    fill = slide.background.fill
    fill.solid()
    fill.fore_color.rgb = color


def box(slide, l, t, w, h, fill_color=None, border_color=None):
    """Add a filled rectangle."""
    shape = slide.shapes.add_shape(
        1,  # MSO_SHAPE_TYPE.RECTANGLE
        Inches(l), Inches(t), Inches(w), Inches(h)
    )
    if fill_color:
        shape.fill.solid()
        shape.fill.fore_color.rgb = fill_color
    else:
        shape.fill.background()
    if border_color:
        shape.line.color.rgb = border_color
        shape.line.width = Pt(1)
    else:
        shape.line.fill.background()
    return shape


def txt(slide, text, l, t, w, h,
        size=24, bold=False, color=WHITE,
        align=PP_ALIGN.LEFT, italic=False, wrap=True):
    """Add a text box."""
    txb = slide.shapes.add_textbox(Inches(l), Inches(t), Inches(w), Inches(h))
    txb.word_wrap = wrap
    tf = txb.text_frame
    tf.word_wrap = wrap
    p = tf.paragraphs[0]
    p.alignment = align
    run = p.add_run()
    run.text = text
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    run.font.color.rgb = color
    return txb


def heading(slide, title, subtitle=None):
    """Standard slide header strip."""
    box(slide, 0, 0, 13.33, 1.1, fill_color=HIGHLIGHT)
    txt(slide, title, 0.3, 0.1, 12.5, 0.9,
        size=32, bold=True, color=WHITE, align=PP_ALIGN.LEFT)
    if subtitle:
        txt(slide, subtitle, 0.3, 0.85, 12.5, 0.35,
            size=14, color=GOLD, align=PP_ALIGN.LEFT)


def bullet_block(slide, items, l, t, w, h, size=20, gap=0.42, color=WHITE, icon="▸"):
    """Render a list of bullet points."""
    for i, item in enumerate(items):
        txt(slide, f"{icon}  {item}", l, t + i * gap, w, gap + 0.1,
            size=size, color=color)


def accent_bar(slide, l, t, h=0.05, color=GOLD):
    box(slide, l, t, 13.33 - l * 2, h, fill_color=color)


# ---------------------------------------------------------------------------
# Slide 1 — Title
# ---------------------------------------------------------------------------
s = prs.slides.add_slide(BLANK)
bg(s)

# Decorative top strip
box(s, 0, 0, 13.33, 0.3, fill_color=HIGHLIGHT)
box(s, 0, 0.3, 13.33, 0.05, fill_color=GOLD)

# Brain emoji / decorative block
box(s, 0.5, 1.2, 12.33, 4.0, fill_color=ACCENT)

txt(s, "🧠", 0.8, 1.0, 1.5, 1.0, size=54, align=PP_ALIGN.CENTER)

txt(s, "Human-Like Decision-Making Simulator",
    2.1, 1.3, 10.5, 1.2,
    size=38, bold=True, color=WHITE, align=PP_ALIGN.LEFT)

txt(s, "Using Non-Axiomatic Reasoning System (NARS)",
    2.1, 2.4, 10.5, 0.6,
    size=22, color=GOLD, align=PP_ALIGN.LEFT)

txt(s,
    "An AI agent that reasons like a human — balancing study, rest, and food\n"
    "under uncertainty, conflicting goals, and incomplete information.",
    2.1, 3.0, 10.5, 1.0,
    size=17, color=LIGHT_GREY, align=PP_ALIGN.LEFT)

box(s, 0, 7.0, 13.33, 0.5, fill_color=HIGHLIGHT)
txt(s, "B.Tech CS  •  Artificial Intelligence  •  April 2026",
    0, 7.05, 13.33, 0.4,
    size=14, color=LIGHT_GREY, align=PP_ALIGN.CENTER)

# ---------------------------------------------------------------------------
# Slide 2 — Agenda
# ---------------------------------------------------------------------------
s = prs.slides.add_slide(BLANK)
bg(s)
heading(s, "Agenda", "What we will cover today")
accent_bar(s, 0, 1.1)

items = [
    ("01", "Problem Statement      — Why does human-like AI decision making matter?"),
    ("02", "NARS Background        — What is Non-Axiomatic Reasoning?"),
    ("03", "Our Solution           — Architecture & cognitive cycle"),
    ("04", "Technology Stack       — Tools chosen and why"),
    ("05", "Live Demo              — CLI & Streamlit dashboard"),
    ("06", "Results & Key Insights — What the agent learned"),
    ("07", "Future Work            — Where we go from here"),
]

for i, (num, label) in enumerate(items):
    by = 1.3 + i * 0.77
    box(s, 0.4, by, 0.75, 0.55, fill_color=GOLD)
    txt(s, num, 0.4, by, 0.75, 0.55, size=17, bold=True,
        color=DARK_BG, align=PP_ALIGN.CENTER)
    txt(s, label, 1.3, by + 0.04, 11.5, 0.5, size=18, color=WHITE)

# ---------------------------------------------------------------------------
# Slide 3 — Problem Statement
# ---------------------------------------------------------------------------
s = prs.slides.add_slide(BLANK)
bg(s)
heading(s, "Problem Statement", "The challenge of human-like decision making")
accent_bar(s, 0, 1.1)

# Left column — the problem
box(s, 0.3, 1.25, 6.1, 5.9, fill_color=ACCENT)
txt(s, "The Real-World Challenge", 0.5, 1.3, 5.8, 0.5,
    size=18, bold=True, color=GOLD)

problems = [
    "Humans face CONFLICTING goals daily\n  (study vs. sleep vs. eat)",
    "Traditional AI uses rigid rule-based\n  logic — it breaks under uncertainty",
    "Real knowledge is INCOMPLETE:\n  we act without full information",
    "Goals have dynamic PRIORITIES:\n  hunger overrides study at some point",
    "Decisions must be made under\n  RESOURCE CONSTRAINTS (time, energy)",
]
for i, p in enumerate(problems):
    box(s, 0.45, 1.9 + i * 0.95, 5.7, 0.85, fill_color=HIGHLIGHT)
    txt(s, p, 0.55, 1.95 + i * 0.95, 5.5, 0.8, size=15, color=WHITE)

# Right column — consequence
box(s, 6.8, 1.25, 6.2, 5.9, fill_color=ACCENT)
txt(s, "Why Existing Approaches Fail", 7.0, 1.3, 5.8, 0.5,
    size=18, bold=True, color=GOLD)

approaches = [
    ("Decision Trees", "Cannot revise beliefs when\nnew evidence arrives"),
    ("Reinforcement Learning", "Needs millions of samples;\nnot interpretable"),
    ("Expert Systems", "Brittle — every rule\nmust be hand-coded"),
    ("Neural Networks", "Black-box — no\nexplainability"),
]
for i, (name, flaw) in enumerate(approaches):
    box(s, 6.95, 1.9 + i * 1.3, 5.8, 1.15, fill_color=HIGHLIGHT)
    txt(s, f"✗  {name}", 7.05, 1.95 + i * 1.3, 5.6, 0.4,
        size=16, bold=True, color=ORANGE)
    txt(s, flaw, 7.05, 2.3 + i * 1.3, 5.6, 0.7, size=14, color=LIGHT_GREY)

# ---------------------------------------------------------------------------
# Slide 4 — NARS Background
# ---------------------------------------------------------------------------
s = prs.slides.add_slide(BLANK)
bg(s)
heading(s, "What is NARS?", "Non-Axiomatic Reasoning System")
accent_bar(s, 0, 1.1)

txt(s,
    "NARS is an AI reasoning framework designed to work with INCOMPLETE knowledge "
    "and LIMITED resources — just like a human brain.",
    0.4, 1.2, 12.5, 0.7, size=18, color=GOLD)

props = [
    ("Truth Values",
     "Every belief has (frequency, confidence).\n"
     "f=1.0 c=0.9 = strong belief   f=0.5 c=0.1 = weak guess",
     GREEN),
    ("Belief Revision",
     "When new evidence arrives, old beliefs are UPDATED\n"
     "via the revision rule — no contradiction deadlock.",
     GOLD),
    ("Deductive Closure",
     "Forward chaining: A→B and B→C  ⟹  A→C\n"
     "Multi-hop chains discovered automatically.",
     RGBColor(0x17, 0xA2, 0xB8)),
    ("Expectation Score",
     "E = c × (f − 0.5) + 0.5   — combines frequency AND\n"
     "confidence into a single decision score.",
     ORANGE),
]

for i, (title, body, col) in enumerate(props):
    col_x = 0.3 + (i % 2) * 6.55
    row_y = 2.1 if i < 2 else 4.35
    box(s, col_x, row_y, 6.3, 1.95, fill_color=ACCENT)
    box(s, col_x, row_y, 0.12, 1.95, fill_color=col)
    txt(s, title, col_x + 0.25, row_y + 0.1, 5.9, 0.45,
        size=17, bold=True, color=col)
    txt(s, body, col_x + 0.25, row_y + 0.55, 5.9, 1.3,
        size=14, color=LIGHT_GREY)

# ---------------------------------------------------------------------------
# Slide 5 — Solution Overview
# ---------------------------------------------------------------------------
s = prs.slides.add_slide(BLANK)
bg(s)
heading(s, "Our Solution", "A NARS-powered cognitive agent in Python")
accent_bar(s, 0, 1.1)

txt(s,
    "We built a full production-quality system with Hexagonal (Ports & Adapters) "
    "architecture, dependency injection, and typed error handling.",
    0.4, 1.2, 12.5, 0.65, size=17, color=GOLD)

# Architecture layers
layers = [
    ("Domain Layer",        "AgentState, GoalSet, ActionType, Exceptions",   DARK_BG,   GOLD),
    ("Application Layer",   "DecisionEngine, FeedbackService, AgentLoop",     ACCENT,    WHITE),
    ("Infrastructure Layer","NARSInterface, ConfigLoader, Logger",            HIGHLIGHT, WHITE),
    ("Interface Layer",     "Streamlit GUI, CLI Runner",                      HIGHLIGHT, GOLD),
]

for i, (layer, desc, bg_c, fc) in enumerate(layers):
    y = 2.0 + i * 1.15
    box(s, 0.5, y, 12.33, 1.0, fill_color=bg_c, border_color=GOLD)
    txt(s, layer, 0.7, y + 0.05, 4.0, 0.5,
        size=18, bold=True, color=fc)
    txt(s, desc, 4.9, y + 0.1, 7.7, 0.8, size=15, color=LIGHT_GREY)
    # Arrow between layers
    if i < len(layers) - 1:
        txt(s, "↓", 6.4, y + 0.95, 0.5, 0.25, size=14, color=GOLD,
            align=PP_ALIGN.CENTER)

txt(s,
    "Strict inward dependency rule: outer layers depend on inner layers only.",
    0.5, 6.75, 12.33, 0.4, size=14, color=LIGHT_GREY, align=PP_ALIGN.CENTER)

# ---------------------------------------------------------------------------
# Slide 6 — The 8-Step Cognitive Cycle
# ---------------------------------------------------------------------------
s = prs.slides.add_slide(BLANK)
bg(s)
heading(s, "The 8-Step Cognitive Cycle", "How the agent thinks every single step")
accent_bar(s, 0, 1.1)

steps = [
    ("1", "PERCEIVE",  "Convert energy/stress/hunger/deadline → Narsese beliefs",  GREEN),
    ("2", "INJECT",    "Push perceptual beliefs into the NARS belief base",        GOLD),
    ("3", "REASON",    "Run N forward-chaining deduction cycles",                  RGBColor(0x17,0xA2,0xB8)),
    ("4", "EXTRACT",   "Retrieve action scores: study, rest, eat",                 ORANGE),
    ("5", "MAP",       "Blend NARS score with physiological salience weights",     GOLD),
    ("6", "EXECUTE",   "Apply chosen action — update energy/stress/hunger",        GREEN),
    ("7", "FEEDBACK",  "Inject reinforcement belief based on outcome quality",     ORANGE),
    ("8", "LOG",       "Record StepResult for GUI / CLI display",                  LIGHT_GREY),
]

for i, (num, name, desc, col) in enumerate(steps):
    col_x = 0.3 + (i % 4) * 3.3
    row_y = 1.25 if i < 4 else 3.95
    box(s, col_x, row_y, 3.0, 1.8, fill_color=ACCENT, border_color=col)
    txt(s, num, col_x + 0.1, row_y + 0.07, 0.5, 0.5,
        size=22, bold=True, color=col, align=PP_ALIGN.CENTER)
    txt(s, name, col_x + 0.6, row_y + 0.1, 2.3, 0.45,
        size=16, bold=True, color=col)
    txt(s, desc, col_x + 0.1, row_y + 0.65, 2.85, 1.0,
        size=13, color=LIGHT_GREY)

# ---------------------------------------------------------------------------
# Slide 7 — Technology Stack
# ---------------------------------------------------------------------------
s = prs.slides.add_slide(BLANK)
bg(s)
heading(s, "Technology Stack", "What we used and why we chose it")
accent_bar(s, 0, 1.1)

techs = [
    ("Python 3.10",
     "WHY: Dataclasses, Protocol typing, native\nasync — clean, expressive, industry standard.",
     GREEN, "🐍"),
    ("NARS (Custom Engine)",
     "WHY: Built a faithful Python NARS engine with\ntruth values, revision, and forward chaining.",
     GOLD, "🧠"),
    ("Streamlit 1.x",
     "WHY: Real-time reactive UI in pure Python.\nNo JavaScript — perfect for rapid prototyping.",
     RGBColor(0xFF, 0x4B, 0x4B), "📊"),
    ("pytest 9.x",
     "WHY: 71 automated tests covering unit,\nintegration, and edge cases — 100% pass rate.",
     RGBColor(0x17, 0xA2, 0xB8), "✅"),
    ("python-dotenv",
     "WHY: Twelve-factor app config — all\nparameters live in .env, never hardcoded.",
     ORANGE, "⚙️"),
    ("Hexagonal Architecture",
     "WHY: Ports & Adapters pattern keeps domain\npure; backends swappable without code change.",
     RGBColor(0x6F, 0x42, 0xC1), "🏛️"),
]

for i, (name, why, col, icon) in enumerate(techs):
    col_x = 0.3 + (i % 3) * 4.35
    row_y = 1.3 + (i // 3) * 2.8
    box(s, col_x, row_y, 4.1, 2.4, fill_color=ACCENT, border_color=col)
    txt(s, icon, col_x + 0.1, row_y + 0.1, 0.7, 0.6,
        size=26, align=PP_ALIGN.CENTER)
    txt(s, name, col_x + 0.8, row_y + 0.15, 3.1, 0.5,
        size=17, bold=True, color=col)
    txt(s, why, col_x + 0.15, row_y + 0.75, 3.8, 1.55,
        size=13, color=LIGHT_GREY)

# ---------------------------------------------------------------------------
# Slide 8 — Key Results
# ---------------------------------------------------------------------------
s = prs.slides.add_slide(BLANK)
bg(s)
heading(s, "Key Results", "What the agent actually does")
accent_bar(s, 0, 1.1)

txt(s,
    "The agent correctly prioritises SURVIVAL over STUDY when physiological needs are critical.",
    0.4, 1.2, 12.5, 0.55, size=18, color=GOLD)

metrics = [
    ("71 / 71", "Tests Passing",      "100% automated test coverage\nacross all layers", GREEN),
    ("3",       "Decision Actions",   "study  •  rest  •  eat\nbalanced by NARS inference", GOLD),
    ("5",       "Scenarios Built",    "default, exam_pressure,\nexhausted, starving, conflict", ORANGE),
    ("0.35",    "Salience Blend",     "Physiological urgency weight\nthat overrides goal-seeking", RGBColor(0x17,0xA2,0xB8)),
]

for i, (val, label, desc, col) in enumerate(metrics):
    x = 0.4 + i * 3.15
    box(s, x, 1.9, 2.9, 2.5, fill_color=ACCENT, border_color=col)
    txt(s, val, x + 0.1, 2.0, 2.7, 0.9,
        size=36, bold=True, color=col, align=PP_ALIGN.CENTER)
    txt(s, label, x + 0.1, 2.9, 2.7, 0.45,
        size=15, bold=True, color=WHITE, align=PP_ALIGN.CENTER)
    txt(s, desc, x + 0.1, 3.35, 2.7, 0.95,
        size=13, color=LIGHT_GREY, align=PP_ALIGN.CENTER)

# Interesting finding box
box(s, 0.4, 4.65, 12.5, 2.4, fill_color=HIGHLIGHT, border_color=GOLD)
txt(s, "💡  Interesting Finding", 0.7, 4.75, 5.0, 0.5,
    size=18, bold=True, color=GOLD)
findings = [
    "When energy = 10 (critical), REST is chosen even with high exam deadline → survival instinct wins",
    "NARS deduction chains: study→pass_exam→[goal] discovered automatically across 3 hops",
    "Belief revision: repeated REST feedback increases rest confidence without manual rule updates",
]
for i, f in enumerate(findings):
    txt(s, f"▸  {f}", 0.7, 5.3 + i * 0.55, 12.0, 0.5, size=14, color=WHITE)

# ---------------------------------------------------------------------------
# Slide 9 — Future Work
# ---------------------------------------------------------------------------
s = prs.slides.add_slide(BLANK)
bg(s)
heading(s, "Future Work", "Where we take this next")
accent_bar(s, 0, 1.1)

futures = [
    ("🔌  OpenNARS Integration",
     "Connect to the full OpenNARS 3.1 Java JAR for higher-order\n"
     "reasoning and working memory management.",
     "Short-term", GREEN),
    ("😊  Emotional State Modelling",
     "Add mood, motivation, and emotional fatigue dimensions.\n"
     "Emotions modulate goal priorities dynamically.",
     "Short-term", GOLD),
    ("🤝  Multi-Agent Simulation",
     "Multiple NARS agents with social interactions — cooperation,\n"
     "competition, and shared belief propagation.",
     "Medium-term", ORANGE),
    ("🧬  Adaptive Learning",
     "Reinforcement loop with episodic memory so the agent\n"
     "builds long-term habits from past experience.",
     "Medium-term", RGBColor(0x17,0xA2,0xB8)),
    ("🌐  Real-World Deployment",
     "Integrate with wearables / calendars to advise real users\n"
     "on scheduling based on current physiological state.",
     "Long-term", RGBColor(0x6F,0x42,0xC1)),
    ("📐  Formal Verification",
     "Prove safety properties of the decision policy using\n"
     "model checking — critical for healthcare applications.",
     "Long-term", RED),
]

for i, (title, body, horizon, col) in enumerate(futures):
    col_x = 0.3 + (i % 3) * 4.35
    row_y = 1.3 + (i // 3) * 2.7
    box(s, col_x, row_y, 4.1, 2.4, fill_color=ACCENT, border_color=col)
    txt(s, title, col_x + 0.15, row_y + 0.1, 3.9, 0.5,
        size=16, bold=True, color=col)
    txt(s, body, col_x + 0.15, row_y + 0.65, 3.8, 1.2,
        size=13, color=WHITE)
    box(s, col_x + 2.5, row_y + 1.95, 1.5, 0.35, fill_color=HIGHLIGHT)
    txt(s, horizon, col_x + 2.5, row_y + 1.96, 1.5, 0.35,
        size=11, color=GOLD, align=PP_ALIGN.CENTER)

# ---------------------------------------------------------------------------
# Slide 10 — Architecture Deep-Dive (bonus)
# ---------------------------------------------------------------------------
s = prs.slides.add_slide(BLANK)
bg(s)
heading(s, "Clean Architecture Highlights", "Dependency Injection & Error Handling")
accent_bar(s, 0, 1.1)

# DI column
box(s, 0.3, 1.25, 6.0, 5.9, fill_color=ACCENT)
txt(s, "Before Refactoring", 0.5, 1.3, 5.7, 0.45,
    size=17, bold=True, color=RED)
txt(s,
    "class DecisionEngine:\n"
    "  def __init__(self, nars):\n"
    "    # ❌ Hardcoded to concrete\n"
    "    #    NARSInterface class\n\n"
    "def send_feedback(nars, ...):\n"
    "    # ❌ Free function, not\n"
    "    #    injectable or testable\n\n"
    "raise RuntimeError(\"setup()...\")\n"
    "raise ValueError(\"Unknown...\")",
    0.45, 1.8, 5.7, 3.5, size=14, color=LIGHT_GREY)

# After column
box(s, 6.9, 1.25, 6.1, 5.9, fill_color=ACCENT)
txt(s, "After Refactoring", 7.1, 1.3, 5.8, 0.45,
    size=17, bold=True, color=GREEN)
txt(s,
    "class DecisionEngine:\n"
    "  def __init__(self,nars:ReasoningPort):\n"
    "    # ✅ Protocol — any object works\n\n"
    "class FeedbackService:\n"
    "  def __init__(self,port:FeedbackPort):\n"
    "    # ✅ Injected, fully testable\n\n"
    "raise AgentNotInitialisedError()\n"
    "raise InvalidScenarioError(name,...)\n"
    "raise NARSConnectionError(backend)",
    7.05, 1.8, 5.8, 3.5, size=14, color=LIGHT_GREY)

txt(s,
    "Result: Swap any backend (mock, OpenNARS, future LLM) without changing a single line of application code.",
    0.3, 6.75, 12.7, 0.4,
    size=14, color=GOLD, align=PP_ALIGN.CENTER)

# ---------------------------------------------------------------------------
# Slide 11 — Thank You / Q&A
# ---------------------------------------------------------------------------
s = prs.slides.add_slide(BLANK)
bg(s)

box(s, 0, 0, 13.33, 0.3, fill_color=HIGHLIGHT)
box(s, 0, 0.3, 13.33, 0.05, fill_color=GOLD)
box(s, 0, 7.2, 13.33, 0.3, fill_color=HIGHLIGHT)

txt(s, "🧠", 5.8, 1.2, 1.7, 1.5, size=72, align=PP_ALIGN.CENTER)

txt(s, "Thank You!", 0, 2.7, 13.33, 1.2,
    size=52, bold=True, color=WHITE, align=PP_ALIGN.CENTER)

txt(s, "Questions & Discussion", 0, 3.9, 13.33, 0.75,
    size=26, color=GOLD, align=PP_ALIGN.CENTER)

txt(s,
    "Human Decision Simulator  •  Built with Python + NARS  •  71/71 Tests Passing",
    0, 4.8, 13.33, 0.5,
    size=16, color=LIGHT_GREY, align=PP_ALIGN.CENTER)

box(s, 2.5, 5.5, 8.33, 1.2, fill_color=ACCENT, border_color=GOLD)
links = [
    "▸  Run GUI:  python app/main.py gui  →  http://localhost:8501",
    "▸  Run CLI:  python app/main.py cli --scenario exam_pressure --verbose",
    "▸  Tests:    PYTHONPATH=. pytest tests/ -v",
]
for i, link in enumerate(links):
    txt(s, link, 2.7, 5.6 + i * 0.35, 7.9, 0.35, size=13, color=WHITE)


# ---------------------------------------------------------------------------
# Save
# ---------------------------------------------------------------------------
out = "NARS_Decision_Simulator_Presentation.pptx"
prs.save(out)
print(f"✅  Saved: {out}")
print(f"    Slides: {len(prs.slides)}")
