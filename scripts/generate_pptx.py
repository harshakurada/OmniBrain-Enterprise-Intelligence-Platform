"""One-off script: generates OmniBrain_Presentation.pptx in the project root.
Not part of the app -- run manually with: python scripts/generate_pptx.py
"""
from pptx import Presentation
from pptx.util import Inches, Pt, Emu
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE, MSO_CONNECTOR
from pptx.oxml.ns import qn
import copy

# ---------- palette ----------
NAVY       = RGBColor(0x0B, 0x12, 0x20)
NAVY_2     = RGBColor(0x11, 0x1B, 0x2E)
PANEL      = RGBColor(0xF8, 0xFA, 0xFC)
WHITE      = RGBColor(0xFF, 0xFF, 0xFF)
TEXT_DARK  = RGBColor(0x0F, 0x17, 0x2A)
TEXT_MUTED = RGBColor(0x47, 0x55, 0x6B)
ACCENT     = RGBColor(0x2F, 0x6F, 0xED)   # blue
ACCENT_2   = RGBColor(0x16, 0xB8, 0xC6)   # teal/cyan
ACCENT_3   = RGBColor(0xF5, 0x9E, 0x0B)   # amber (sparingly)
LINE_SOFT  = RGBColor(0xD8, 0xDE, 0xE8)

FONT = "Segoe UI"
FONT_SEMI = "Segoe UI Semibold"

SLIDE_W = Inches(13.333)
SLIDE_H = Inches(7.5)

prs = Presentation()
prs.slide_width = SLIDE_W
prs.slide_height = SLIDE_H
BLANK = prs.slide_layouts[6]


def add_slide():
    return prs.slides.add_slide(BLANK)


def fill_bg(slide, color):
    r = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, SLIDE_W, SLIDE_H)
    r.fill.solid()
    r.fill.fore_color.rgb = color
    r.line.fill.background()
    r.shadow.inherit = False
    r._element.addprevious(r._element)  # no-op keep order
    return r


def send_to_back(shape):
    sp = shape._element
    sp.getparent().insert(2, sp)  # after backgrounds already added; best-effort


def textbox(slide, x, y, w, h, text, size=18, color=TEXT_DARK, bold=False,
            font=FONT, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, line_spacing=1.0,
            italic=False):
    tb = slide.shapes.add_textbox(x, y, w, h)
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    lines = text.split("\n")
    for i, line in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.text = line
        p.alignment = align
        p.line_spacing = line_spacing
        for run in p.runs:
            run.font.size = Pt(size)
            run.font.color.rgb = color
            run.font.bold = bold
            run.font.italic = italic
            run.font.name = font
    return tb


def bullets(slide, x, y, w, h, items, size=14, color=TEXT_DARK, font=FONT,
            space_after=8, bullet_color=ACCENT, bold_lead=None):
    tb = slide.shapes.add_textbox(x, y, w, h)
    tf = tb.text_frame
    tf.word_wrap = True
    for i, item in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(space_after)
        p.line_spacing = 1.12
        run = p.add_run()
        run.text = f"•  {item}"
        run.font.size = Pt(size)
        run.font.color.rgb = color
        run.font.name = font
    return tb


def rounded_box(slide, x, y, w, h, fill=WHITE, line_color=LINE_SOFT, line_w=1.0, radius=0.08):
    box = slide.shapes.add_shape(MSO_SHAPE.ROUNDED_RECTANGLE, x, y, w, h)
    try:
        box.adjustments[0] = radius
    except Exception:
        pass
    box.fill.solid()
    box.fill.fore_color.rgb = fill
    box.line.color.rgb = line_color
    box.line.width = Pt(line_w)
    box.shadow.inherit = False
    return box


def kicker_and_title(slide, kicker, title, dark_bg=False):
    tcol = ACCENT_2 if dark_bg else ACCENT
    titlecol = WHITE if dark_bg else TEXT_DARK
    textbox(slide, Inches(0.7), Inches(0.42), Inches(10), Inches(0.4), kicker.upper(),
            size=13, color=tcol, bold=True, font=FONT_SEMI)
    textbox(slide, Inches(0.7), Inches(0.75), Inches(11.8), Inches(0.7), title,
            size=30, color=titlecol, bold=True, font=FONT_SEMI)
    line = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.7), Inches(1.42), Inches(0.9), Pt(3))
    line.fill.solid(); line.fill.fore_color.rgb = tcol; line.line.fill.background()
    line.shadow.inherit = False


def footer(slide, page_no, dark_bg=False):
    col = RGBColor(0x9C, 0xA9, 0xC0) if dark_bg else TEXT_MUTED
    textbox(slide, Inches(0.7), Inches(7.08), Inches(6), Inches(0.3),
            "OmniBrain — Agentic Multi-Modal RAG Orchestrator", size=9, color=col, font=FONT)
    textbox(slide, Inches(12.2), Inches(7.08), Inches(0.5), Inches(0.3),
            str(page_no), size=9, color=col, font=FONT, align=PP_ALIGN.RIGHT)


def connect(slide, shape_a, shape_b, color=ACCENT, width=1.75, connector_type=MSO_CONNECTOR.ELBOW):
    conn = slide.shapes.add_connector(connector_type,
                                       shape_a.left + shape_a.width // 2, shape_a.top + shape_a.height,
                                       shape_b.left + shape_b.width // 2, shape_b.top)
    conn.begin_connect(shape_a, 3)
    conn.end_connect(shape_b, 0)
    conn.line.color.rgb = color
    conn.line.width = Pt(width)
    return conn


# =========================================================
# SLIDE 1 -- Title
# =========================================================
s = add_slide()
fill_bg(s, NAVY)
accent_bar = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, Inches(0), Inches(0.18), SLIDE_H)
accent_bar.fill.solid(); accent_bar.fill.fore_color.rgb = ACCENT_2
accent_bar.line.fill.background(); accent_bar.shadow.inherit = False

textbox(s, Inches(0.9), Inches(2.55), Inches(11), Inches(0.5), "AGENTIC MULTI-MODAL RAG PLATFORM",
        size=15, color=ACCENT_2, bold=True, font=FONT_SEMI)
textbox(s, Inches(0.85), Inches(3.0), Inches(11.5), Inches(1.3), "OmniBrain",
        size=54, color=WHITE, bold=True, font=FONT_SEMI)
textbox(s, Inches(0.9), Inches(4.05), Inches(10.5), Inches(0.9),
        "A LangGraph-orchestrated multi-agent system that retrieves, reasons, and answers\n"
        "with grounded citations across documents, images, tables, and structured data.",
        size=16, color=RGBColor(0xC9, 0xD3, 0xE6), font=FONT)

textbox(s, Inches(0.9), Inches(6.55), Inches(6), Inches(0.4), "Harsha Kurada", size=14,
        color=WHITE, bold=True, font=FONT_SEMI)
textbox(s, Inches(0.9), Inches(6.9), Inches(8), Inches(0.35),
        "github.com/harshakurada/OmniBrain-Enterprise-Intelligence-Platform",
        size=11, color=RGBColor(0x9C, 0xA9, 0xC0), font=FONT)


# =========================================================
# SLIDE 2 -- Executive Summary
# =========================================================
s = add_slide()
fill_bg(s, PANEL)
kicker_and_title(s, "Overview", "What OmniBrain Does")
textbox(s, Inches(0.7), Inches(1.7), Inches(6.6), Inches(2.2),
        "OmniBrain is a production-ready Retrieval-Augmented Generation (RAG) "
        "platform where a Supervisor agent classifies each question and routes it to "
        "specialized Retrieval, Vision, and SQL agents. Their outputs are merged by a "
        "Response Synthesizer into one citation-grounded answer, validated end-to-end "
        "by a guardrails and evaluation layer.",
        size=14.5, color=TEXT_DARK, line_spacing=1.25)

stat_data = [("7", "Build Modules"), ("170", "Passing Tests"), ("3", "Specialist Agents"), ("2", "Deploy Modes")]
sx = Inches(0.7); sy = Inches(4.2); sw = Inches(2.75); sh = Inches(1.55); gap = Inches(0.2)
for i, (num, label) in enumerate(stat_data):
    x = sx + i * (sw + gap)
    card = rounded_box(s, x, sy, sw, sh, fill=NAVY, line_color=NAVY)
    textbox(s, x, sy + Inches(0.18), sw, Inches(0.75), num, size=34, color=ACCENT_2,
            bold=True, font=FONT_SEMI, align=PP_ALIGN.CENTER)
    textbox(s, x, sy + Inches(1.0), sw, Inches(0.4), label, size=12, color=WHITE,
            align=PP_ALIGN.CENTER, font=FONT)

right_box = rounded_box(s, Inches(7.65), Inches(1.7), Inches(4.95), Inches(2.2), fill=WHITE)
textbox(s, Inches(7.9), Inches(1.85), Inches(4.5), Inches(0.4), "SERVED BY", size=11,
        color=ACCENT, bold=True, font=FONT_SEMI)
bullets(s, Inches(7.9), Inches(2.2), Inches(4.5), Inches(1.6),
        ["FastAPI backend (async, typed, dependency-injected)",
         "Streamlit UI (8 pages, live agent trace)",
         "SQLite persistence + Qdrant/FAISS vector search"],
        size=13, color=TEXT_DARK)
footer(s, 2)


# =========================================================
# SLIDE 3 -- Architecture Diagram
# =========================================================
s = add_slide()
fill_bg(s, PANEL)
kicker_and_title(s, "Architecture", "Request Flow — POST /api/v1/orchestrate")

def flow_box(x, y, w, h, label, sub=None, fill=NAVY, textcol=WHITE):
    b = rounded_box(s, x, y, w, h, fill=fill, line_color=fill, radius=0.18)
    if sub:
        textbox(s, x, y + Inches(0.06), w, Inches(0.34), label, size=13, color=textcol,
                bold=True, align=PP_ALIGN.CENTER, font=FONT_SEMI, anchor=MSO_ANCHOR.MIDDLE)
        textbox(s, x, y + Inches(0.36), w, Inches(0.3), sub, size=9.5,
                color=RGBColor(0xC9, 0xD3, 0xE6), align=PP_ALIGN.CENTER, font=FONT)
    else:
        textbox(s, x, y, w, h, label, size=13, color=textcol, bold=True,
                align=PP_ALIGN.CENTER, anchor=MSO_ANCHOR.MIDDLE, font=FONT_SEMI)
    return b

gi = flow_box(Inches(4.9), Inches(1.75), Inches(3.5), Inches(0.55), "Guardrails — Input", fill=ACCENT_3, textcol=NAVY)
sup = flow_box(Inches(4.9), Inches(2.55), Inches(3.5), Inches(0.6), "Supervisor", "classifies intent, routes agents")
ra = flow_box(Inches(1.0), Inches(3.5), Inches(3.1), Inches(0.6), "Retrieval Agent", "semantic search: text")
va = flow_box(Inches(5.11), Inches(3.5), Inches(3.1), Inches(0.6), "Vision Agent", "image + table chunks")
sa = flow_box(Inches(9.23), Inches(3.5), Inches(3.1), Inches(0.6), "SQL Agent", "text-to-SQL, read-only")
syn = flow_box(Inches(4.9), Inches(4.45), Inches(3.5), Inches(0.6), "Response Synthesizer", "merge + dedupe + cite")
go = flow_box(Inches(4.9), Inches(5.25), Inches(3.5), Inches(0.55), "Guardrails — Output", fill=ACCENT_3, textcol=NAVY)

for a, b in [(gi, sup)]:
    connect(s, a, b, connector_type=MSO_CONNECTOR.STRAIGHT)
connect(s, sup, ra, color=ACCENT)
connect(s, sup, va, color=ACCENT)
connect(s, sup, sa, color=ACCENT)
connect(s, ra, syn, color=ACCENT_2)
connect(s, va, syn, color=ACCENT_2)
connect(s, sa, syn, color=ACCENT_2)
connect(s, syn, go, connector_type=MSO_CONNECTOR.STRAIGHT)

textbox(s, Inches(9.9), Inches(1.7), Inches(2.9), Inches(3.6),
        "Agents fan out in\nparallel from the\nSupervisor and fan\nback in at the\nSynthesizer.\n\n"
        "Conversation state\npersists per\nthread_id via\nLangGraph's\nMemorySaver.",
        size=11.5, color=TEXT_MUTED, italic=True, line_spacing=1.2)
footer(s, 3)


# =========================================================
# SLIDE 4 -- Module Map (table)
# =========================================================
s = add_slide()
fill_bg(s, PANEL)
kicker_and_title(s, "Build Roadmap", "Seven Modules, One Platform")

rows_data = [
    ("1", "Foundation", "FastAPI/Streamlit scaffold, SQLite persistence, config, logging, health checks"),
    ("2", "Ingestion", "PDF parsing, chunking, OpenAI embeddings, Qdrant vector indexing (FAISS fallback)"),
    ("3", "Orchestration", "LangGraph multi-agent graph: Supervisor, Retrieval Agent, Response Synthesizer"),
    ("4", "Vision Intelligence", "Image/table extraction, GPT-4o Vision Agent, multi-modal retrieval"),
    ("5", "SQL Intelligence", "Text-to-SQL Agent with read-only-enforced schema discovery & execution"),
    ("6", "Trust Layer", "Guardrails (prompt-injection/jailbreak detection), evaluation, observability"),
    ("7", "Production", "Startup validation, Docker, connection reuse, structured logging"),
]
tbl_left, tbl_top = Inches(0.7), Inches(1.75)
tbl_w, tbl_h = Inches(11.9), Inches(5.0)
gtable = s.shapes.add_table(len(rows_data) + 1, 3, tbl_left, tbl_top, tbl_w, tbl_h).table
gtable.columns[0].width = Inches(0.9)
gtable.columns[1].width = Inches(3.0)
gtable.columns[2].width = Inches(8.0)

hdr = ["#", "Module", "Capability"]
for c, htext in enumerate(hdr):
    cell = gtable.cell(0, c)
    cell.text = htext
    cell.fill.solid(); cell.fill.fore_color.rgb = NAVY
    p = cell.text_frame.paragraphs[0]
    p.runs[0].font.size = Pt(13); p.runs[0].font.bold = True
    p.runs[0].font.color.rgb = WHITE; p.runs[0].font.name = FONT_SEMI

for r, (num, name, cap) in enumerate(rows_data, start=1):
    vals = [num, name, cap]
    for c, val in enumerate(vals):
        cell = gtable.cell(r, c)
        cell.text = val
        cell.fill.solid()
        cell.fill.fore_color.rgb = WHITE if r % 2 else RGBColor(0xEE, 0xF2, 0xF9)
        p = cell.text_frame.paragraphs[0]
        p.runs[0].font.size = Pt(12)
        p.runs[0].font.color.rgb = TEXT_DARK
        p.runs[0].font.bold = (c == 1)
        p.runs[0].font.name = FONT
        cell.margin_top = Pt(4); cell.margin_bottom = Pt(4)
footer(s, 4)


# =========================================================
# SLIDE 5 -- Key Features (cards)
# =========================================================
s = add_slide()
fill_bg(s, PANEL)
kicker_and_title(s, "Capabilities", "Key Features")

features = [
    ("Multi-Agent Orchestration", "A Supervisor classifies intent and routes to Retrieval, Vision, and SQL agents running in parallel."),
    ("Multi-Modal Retrieval", "Semantic search spans text, extracted images, and tables from ingested PDFs in one index."),
    ("Text-to-SQL Intelligence", "Natural-language questions become validated, read-only SQL against the app's own metadata."),
    ("Guardrails & Grounding", "Every request is screened for prompt injection; every answer is scored for citation grounding."),
    ("Full Observability", "Per-agent timing, retrieval stats, and automatic evaluation reports for every run."),
    ("Production-Hardened", "Multi-stage Docker images, health checks, fail-fast startup validation, 170 offline tests."),
]
cols, col_gap, row_gap = 3, Inches(0.25), Inches(0.25)
card_w = (Inches(11.9) - col_gap * (cols - 1)) / cols
card_h = Inches(2.15)
start_x, start_y = Inches(0.7), Inches(1.75)
for i, (title, desc) in enumerate(features):
    r, c = divmod(i, cols)
    x = start_x + c * (card_w + col_gap)
    y = start_y + r * (card_h + row_gap)
    rounded_box(s, x, y, card_w, card_h, fill=WHITE)
    dot = s.shapes.add_shape(MSO_SHAPE.OVAL, x + Inches(0.22), y + Inches(0.22), Inches(0.3), Inches(0.3))
    dot.fill.solid(); dot.fill.fore_color.rgb = [ACCENT, ACCENT_2, ACCENT_3][i % 3]
    dot.line.fill.background(); dot.shadow.inherit = False
    textbox(s, x + Inches(0.22), y + Inches(0.62), card_w - Inches(0.44), Inches(0.5), title,
            size=14.5, color=TEXT_DARK, bold=True, font=FONT_SEMI)
    textbox(s, x + Inches(0.22), y + Inches(1.08), card_w - Inches(0.44), Inches(1.0), desc,
            size=11.5, color=TEXT_MUTED, line_spacing=1.15)
footer(s, 5)


# =========================================================
# SLIDE 6 -- Tech Stack
# =========================================================
s = add_slide()
fill_bg(s, NAVY)
kicker_and_title(s, "Under the Hood", "Technology Stack", dark_bg=True)

stack_cols = [
    ("Backend & API", ["FastAPI (async, typed)", "Pydantic Settings", "SQLAlchemy + SQLite"]),
    ("AI / Orchestration", ["LangGraph multi-agent graph", "OpenAI GPT-4o + Vision", "text-embedding-3-small"]),
    ("Data & Retrieval", ["Qdrant vector database", "Local FAISS (auto-fallback)", "PyMuPDF PDF parsing"]),
    ("Frontend & Ops", ["Streamlit UI (8 pages)", "Docker + Docker Compose", "Pytest (170 tests, offline)"]),
]
cx, cy = Inches(0.7), Inches(1.85)
cw = Inches(2.85); gap = Inches(0.22)
for i, (heading, items) in enumerate(stack_cols):
    x = cx + i * (cw + gap)
    card = rounded_box(s, x, cy, cw, Inches(4.7), fill=NAVY_2, line_color=NAVY_2)
    bar = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, x, cy, cw, Pt(4))
    bar.fill.solid(); bar.fill.fore_color.rgb = [ACCENT, ACCENT_2, ACCENT_3, ACCENT][i]
    bar.line.fill.background(); bar.shadow.inherit = False
    textbox(s, x + Inches(0.2), cy + Inches(0.22), cw - Inches(0.4), Inches(0.6), heading,
            size=14, color=WHITE, bold=True, font=FONT_SEMI)
    bullets(s, x + Inches(0.2), cy + Inches(0.85), cw - Inches(0.35), Inches(3.6), items,
            size=11.5, color=RGBColor(0xC9, 0xD3, 0xE6), space_after=10)
footer(s, 6, dark_bg=True)


# =========================================================
# SLIDES 7-9 -- Screenshot placeholders
# =========================================================
placeholder_slides = [
    ("Product Walkthrough", "Orchestrator Chat", "Live multi-agent trace with grounded, cited answers"),
    ("Product Walkthrough", "Upload & Ingestion", "PDF parsing, chunking, and extracted visual asset preview"),
    ("Product Walkthrough", "Observability Dashboard", "Agent performance, guardrail results, evaluation reports"),
]
for ph_i, (kicker, title, caption) in enumerate(placeholder_slides):
    s = add_slide()
    fill_bg(s, PANEL)
    kicker_and_title(s, kicker, title)
    ph = rounded_box(s, Inches(1.9), Inches(1.85), Inches(9.5), Inches(4.55),
                      fill=RGBColor(0xEE, 0xF2, 0xF9), line_color=ACCENT, radius=0.04)
    ph.line.width = Pt(1.75)
    dash_elm = ph.line._get_or_add_ln()
    prstDash = dash_elm.makeelement(qn('a:prstDash'), {})
    prstDash.set('val', 'dash')
    dash_elm.append(prstDash)

    textbox(s, Inches(1.9), Inches(3.55), Inches(9.5), Inches(0.5), "\U0001F4F7", size=36,
            color=ACCENT, align=PP_ALIGN.CENTER)
    textbox(s, Inches(1.9), Inches(4.15), Inches(9.5), Inches(0.5), "Insert your screenshot here",
            size=16, color=ACCENT, bold=True, align=PP_ALIGN.CENTER, font=FONT_SEMI)
    textbox(s, Inches(1.9), Inches(6.55), Inches(9.5), Inches(0.4), caption,
            size=12.5, color=TEXT_MUTED, align=PP_ALIGN.CENTER, italic=True)
    footer(s, 7 + ph_i)


# =========================================================
# SLIDE 10 -- Observability & Evaluation
# =========================================================
s = add_slide()
fill_bg(s, PANEL)
kicker_and_title(s, "Trust Layer", "Observability & Evaluation")
bullets(s, Inches(0.7), Inches(1.9), Inches(6.3), Inches(4.5), [
    "Every API request gets a correlation id (X-Request-ID), propagated into every log line.",
    "Every /orchestrate run records per-agent timing and produces an automatic EvaluationReport (retrieval quality, citation coverage, grounding, confidence).",
    "Guardrails run on every request: input is screened for prompt injection/jailbreak before any agent executes; the final answer is scored for grounding afterward.",
    "All of it is visible live on the Streamlit Observability page or via the /observability/* and /evaluation/* endpoints.",
], size=14, color=TEXT_DARK, space_after=14)

right = rounded_box(s, Inches(7.4), Inches(1.9), Inches(5.2), Inches(4.5), fill=NAVY)
textbox(s, Inches(7.7), Inches(2.15), Inches(4.6), Inches(0.4), "TESTED END-TO-END", size=11,
        color=ACCENT_2, bold=True, font=FONT_SEMI)
metrics = [("170", "tests pass fully offline"), ("2", "guardrail passes / request"), ("100%", "runs produce an eval report")]
my = Inches(2.65)
for num, label in metrics:
    textbox(s, Inches(7.7), my, Inches(1.6), Inches(0.7), num, size=30, color=WHITE, bold=True, font=FONT_SEMI)
    textbox(s, Inches(9.2), my + Inches(0.12), Inches(3.0), Inches(0.6), label, size=12,
            color=RGBColor(0xC9, 0xD3, 0xE6), anchor=MSO_ANCHOR.MIDDLE)
    my += Inches(1.15)
footer(s, 10)


# =========================================================
# SLIDE 11 -- Deployment
# =========================================================
s = add_slide()
fill_bg(s, PANEL)
kicker_and_title(s, "Shipping It", "Docker Deployment & Production Readiness")
bullets(s, Inches(0.7), Inches(1.9), Inches(11.5), Inches(4.4), [
    "Two multi-stage, non-root Docker images: backend (full LangChain/LangGraph/FAISS stack) and a lightweight frontend image.",
    "docker compose up -d --build brings up the full stack with named volumes so uploads, the FAISS index, SQLite DB, and logs survive restarts.",
    "Both services define container-level HEALTHCHECKs; the frontend waits on the backend's healthy state before starting.",
    "Runs Qdrant-free by default via automatic FAISS fallback -- verified: both images build, report healthy, and data survives a full down/up cycle.",
    "Fail-fast startup validation catches misconfiguration (missing directories, empty DATABASE_URL, unsafe production settings) before serving traffic.",
    "Deployed live on Render as two Docker web services (backend + frontend), provisioned from a render.yaml Blueprint.",
], size=14.5, color=TEXT_DARK, space_after=16)

demo_box = rounded_box(s, Inches(0.7), Inches(6.15), Inches(11.5), Inches(0.62), fill=NAVY, line_color=NAVY)
textbox(s, Inches(0.95), Inches(6.15), Inches(2.0), Inches(0.62), "LIVE DEMO", size=12,
        color=ACCENT_2, bold=True, font=FONT_SEMI, anchor=MSO_ANCHOR.MIDDLE)
textbox(s, Inches(2.6), Inches(6.15), Inches(9.3), Inches(0.62),
        "https://omnibrain-frontend.onrender.com", size=13.5, color=WHITE,
        font=FONT, anchor=MSO_ANCHOR.MIDDLE)
footer(s, 11)


# =========================================================
# SLIDE 12 -- Thank You
# =========================================================
s = add_slide()
fill_bg(s, NAVY)
accent_bar = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, Inches(0.18), SLIDE_H)
accent_bar.fill.solid(); accent_bar.fill.fore_color.rgb = ACCENT_2
accent_bar.line.fill.background(); accent_bar.shadow.inherit = False

textbox(s, Inches(0.9), Inches(2.9), Inches(10), Inches(1.0), "Thank You", size=48,
        color=WHITE, bold=True, font=FONT_SEMI)
textbox(s, Inches(0.95), Inches(3.85), Inches(10.5), Inches(0.6),
        "OmniBrain — Agentic Multi-Modal RAG Orchestrator", size=16, color=ACCENT_2, font=FONT)
textbox(s, Inches(0.95), Inches(4.5), Inches(10.5), Inches(0.5),
        "github.com/harshakurada/OmniBrain-Enterprise-Intelligence-Platform",
        size=13, color=RGBColor(0xC9, 0xD3, 0xE6), font=FONT)
textbox(s, Inches(0.95), Inches(6.55), Inches(6), Inches(0.4), "Harsha Kurada", size=14,
        color=WHITE, bold=True, font=FONT_SEMI)


out_path = r"C:\Users\91800\OmniBrain\OmniBrain_Presentation.pptx"
prs.save(out_path)
print("saved:", out_path)
