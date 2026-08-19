"""Generate OmniBrain_Project_Report.docx — a formal project report.

Usage:
    python scripts/generate_report.py
"""

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.enum.table import WD_ALIGN_VERTICAL
from docx.shared import Pt, Inches, RGBColor
from docx.oxml.ns import qn
from docx.oxml import OxmlElement

OUTPUT_PATH = "OmniBrain_Project_Report.docx"

NAVY = RGBColor(0x0F, 0x2A, 0x4A)
ACCENT = RGBColor(0x2E, 0x6B, 0xE0)
TEXT = RGBColor(0x22, 0x22, 0x22)
MUTED = RGBColor(0x5A, 0x5A, 0x5A)

REPO_URL = "https://github.com/harshakurada/OmniBrain-Enterprise-Intelligence-Platform"


def set_cell_background(cell, hex_color):
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), hex_color)
    cell._tc.get_or_add_tcPr().append(shd)


def add_title_page(doc):
    for _ in range(4):
        doc.add_paragraph()
    title = doc.add_paragraph()
    title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = title.add_run("OmniBrain")
    run.font.size = Pt(40)
    run.font.bold = True
    run.font.color.rgb = NAVY

    subtitle = doc.add_paragraph()
    subtitle.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = subtitle.add_run("Agentic Multi-Modal RAG Orchestrator")
    run.font.size = Pt(18)
    run.font.color.rgb = ACCENT

    doc.add_paragraph()
    proj = doc.add_paragraph()
    proj.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = proj.add_run("Project Report")
    run.font.size = Pt(16)
    run.font.color.rgb = TEXT
    run.font.bold = True

    for _ in range(6):
        doc.add_paragraph()

    repo = doc.add_paragraph()
    repo.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = repo.add_run(REPO_URL)
    run.font.size = Pt(11)
    run.font.color.rgb = MUTED

    doc.add_page_break()


def add_heading(doc, text, level=1):
    h = doc.add_heading(level=level)
    run = h.add_run(text)
    run.font.color.rgb = NAVY
    if level == 1:
        run.font.size = Pt(20)
    elif level == 2:
        run.font.size = Pt(15)
    else:
        run.font.size = Pt(12.5)
    return h


def add_body(doc, text, bold=False):
    p = doc.add_paragraph()
    run = p.add_run(text)
    run.font.size = Pt(11)
    run.font.color.rgb = TEXT
    run.font.bold = bold
    p.paragraph_format.space_after = Pt(8)
    return p


def add_bullets(doc, items):
    for item in items:
        p = doc.add_paragraph(style="List Bullet")
        run = p.add_run(item)
        run.font.size = Pt(11)
        run.font.color.rgb = TEXT
        p.paragraph_format.space_after = Pt(4)


def add_numbered(doc, items):
    for item in items:
        p = doc.add_paragraph(style="List Number")
        run = p.add_run(item)
        run.font.size = Pt(11)
        run.font.color.rgb = TEXT
        p.paragraph_format.space_after = Pt(4)


def add_code_block(doc, text):
    p = doc.add_paragraph()
    p.paragraph_format.space_after = Pt(10)
    run = p.add_run(text)
    run.font.name = "Consolas"
    run.font.size = Pt(9.5)
    run.font.color.rgb = RGBColor(0x1A, 0x1A, 0x1A)
    pPr = p._p.get_or_add_pPr()
    shd = OxmlElement("w:shd")
    shd.set(qn("w:fill"), "F2F2F2")
    pPr.append(shd)


def add_table(doc, headers, rows, col_widths=None):
    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    hdr_cells = table.rows[0].cells
    for i, htext in enumerate(headers):
        hdr_cells[i].text = ""
        p = hdr_cells[i].paragraphs[0]
        run = p.add_run(htext)
        run.font.bold = True
        run.font.size = Pt(10)
        run.font.color.rgb = RGBColor(0xFF, 0xFF, 0xFF)
        set_cell_background(hdr_cells[i], "0F2A4A")
        hdr_cells[i].vertical_alignment = WD_ALIGN_VERTICAL.CENTER

    for row in rows:
        cells = table.add_row().cells
        for i, val in enumerate(row):
            cells[i].text = ""
            p = cells[i].paragraphs[0]
            run = p.add_run(val)
            run.font.size = Pt(9.5)
            run.font.color.rgb = TEXT

    if col_widths:
        for row in table.rows:
            for i, w in enumerate(col_widths):
                row.cells[i].width = Inches(w)

    doc.add_paragraph().paragraph_format.space_after = Pt(6)
    return table


def build():
    doc = Document()

    section = doc.sections[0]
    section.left_margin = Inches(1)
    section.right_margin = Inches(1)

    style = doc.styles["Normal"]
    style.font.name = "Calibri"
    style.font.size = Pt(11)

    add_title_page(doc)

    # 1. Executive Summary
    add_heading(doc, "1. Executive Summary", level=1)
    add_body(
        doc,
        "OmniBrain is a production-oriented, multi-agent Retrieval-Augmented "
        "Generation (RAG) platform. A LangGraph-orchestrated Supervisor routes "
        "natural-language questions to specialized Retrieval, Vision, and SQL "
        "agents, synthesizes a single citation-grounded answer, and validates "
        "it through a guardrails / evaluation / observability layer. The "
        "system is served by a FastAPI backend and a Streamlit UI, is fully "
        "containerized with Docker, and is deployed live on Render.",
    )
    add_body(
        doc,
        "The project was built across seven incremental modules, each adding "
        "a self-contained capability on top of the last -- from basic "
        "scaffolding through multi-modal document intelligence to production "
        "hardening -- and is backed by an offline-runnable pytest suite of "
        "170+ tests.",
    )

    # 2. Objectives
    add_heading(doc, "2. Objectives", level=1)
    add_bullets(doc, [
        "Answer natural-language questions grounded in the user's own uploaded documents, with citations, rather than relying on an LLM's unverified output.",
        "Go beyond plain text: understand images, charts, and tables embedded in PDFs, not just prose.",
        "Allow questions that mix document knowledge with structured data by giving the system safe, read-only access to its own metadata.",
        "Make every answer auditable: guardrail checks, an automatic per-run evaluation report, and full execution traces.",
        "Ship something that actually runs -- Dockerized, health-checked, and deployed, not just a local prototype.",
    ])

    # 3. System Architecture
    add_heading(doc, "3. System Architecture", level=1)

    add_heading(doc, "3.1 High-Level Layout", level=2)
    add_code_block(
        doc,
        "Streamlit UI (8501)  <--HTTP/JSON-->  FastAPI Backend (8000)\n"
        "                                            |\n"
        "                        +-------------------+-------------------+\n"
        "                        |                   |                   |\n"
        "                 Ingestion Pipeline   LangGraph Orchestrator   Guardrails /\n"
        "                 (parse/chunk/embed)  (Supervisor + agents)    Evaluation /\n"
        "                        |                   |                   Observability\n"
        "                        v                   v\n"
        "             SQLite (docs/chunks/assets)   Qdrant vector index\n"
        "                        |                   (fallback: local FAISS)\n"
        "                        +---------> OpenAI API (chat / embeddings / vision)",
    )

    add_heading(doc, "3.2 Document Ingestion Pipeline", level=2)
    add_body(
        doc,
        "Endpoint: POST /api/v1/documents/upload. Each uploaded PDF is "
        "validated, stored, parsed (text, tables, images), chunked, and -- "
        "for any images/tables found -- sent to the Vision Agent for "
        "description or structuring. Text and visual chunks are combined, "
        "embedded via OpenAI embeddings, and upserted into the vector index. "
        "One file failing does not abort the rest of a batch; failures are "
        "recorded per-document with an error message rather than crashing "
        "the request.",
    )

    add_heading(doc, "3.3 Multi-Agent Orchestration", level=2)
    add_body(doc, "Endpoint: POST /api/v1/orchestrate. Pipeline stages:")
    add_numbered(doc, [
        "Input guardrail -- screens for prompt injection / jailbreak attempts before any agent runs.",
        "Supervisor -- classifies intent using an LLM (structured output), with a deterministic keyword-based fallback if the LLM call fails or is unavailable.",
        "Fan-out -- Retrieval Agent (semantic search over text/image/table chunks), Vision Agent (multi-modal search restricted to image/table chunks), and SQL Agent (Text-to-SQL over OmniBrain's own metadata, read-only enforced) run in parallel as selected.",
        "Synthesizer -- merges and deduplicates results from every branch that ran, producing one grounded answer with citations.",
        "Output guardrail -- scores the response for grounding/confidence before it is returned.",
    ])
    add_body(
        doc,
        "A node throwing an exception never aborts the whole run -- it is "
        "captured into an errors/execution_trace record, and the graph still "
        "reaches a (possibly degraded) final answer. Conversation state "
        "persists per thread_id via LangGraph's MemorySaver checkpointer.",
    )

    add_heading(doc, "3.4 Backend Layering", level=2)
    add_code_block(
        doc,
        "backend/app/\n"
        "|-- api/            FastAPI routers + dependency injection (deps.py)\n"
        "|-- agents/         LangGraph nodes, graph assembly, orchestrator entry point\n"
        "|-- guardrails/     Input/output safety checks\n"
        "|-- evaluation/     Automatic per-run evaluation reports\n"
        "|-- observability/  Request-id context, in-process metrics store\n"
        "|-- services/       Parsing, chunking, embeddings, vector store,\n"
        "|                   vision, Text-to-SQL, SQL execution\n"
        "|-- schemas/        Pydantic request/response DTOs\n"
        "|-- database/       SQLAlchemy engine/session, ORM models\n"
        "|-- config/         Centralized Pydantic Settings (env-driven)\n"
        "`-- core/           Exception handlers, logging, startup validation",
    )
    add_body(
        doc,
        "Every service is constructed through backend/app/api/deps.py, so an "
        "implementation (e.g. the vector store backend) can be swapped "
        "without touching any caller.",
    )

    # 4. Feature Breakdown
    add_heading(doc, "4. Feature Breakdown by Module", level=1)
    add_table(
        doc,
        ["#", "Module", "What It Delivers"],
        [
            ["1", "Foundation", "FastAPI/Streamlit scaffold, SQLite persistence, centralized config, structured logging, health check"],
            ["2", "Document Intelligence", "PDF ingestion: parsing, recursive chunking, OpenAI embeddings, vector indexing (Qdrant with automatic local-FAISS fallback)"],
            ["3", "Orchestration", "LangGraph multi-agent graph: Supervisor, Retrieval Agent, Response Synthesizer"],
            ["4", "Vision Intelligence", "Image/table extraction from PDFs, GPT-4o Vision Agent, multi-modal retrieval and citations"],
            ["5", "SQL Intelligence", "Text-to-SQL Agent with read-only-enforced schema discovery and execution"],
            ["6", "Trust Layer", "Guardrails (prompt-injection/jailbreak detection, response grounding), automatic evaluation, request-level observability"],
            ["7", "Production Hardening", "Fail-fast startup validation, Docker (multi-stage, non-root, health-checked), connection reuse, deployment docs, live Render deployment"],
        ],
        col_widths=[0.4, 1.7, 4.4],
    )

    # 5. Technology Stack
    add_heading(doc, "5. Technology Stack", level=1)
    add_table(
        doc,
        ["Layer", "Technology"],
        [
            ["Backend framework", "FastAPI, Uvicorn"],
            ["Frontend", "Streamlit"],
            ["Agent orchestration", "LangGraph, LangChain"],
            ["LLM / embeddings / vision", "OpenAI (GPT-4o, embeddings API)"],
            ["Vector search", "Qdrant (primary), FAISS (automatic local fallback)"],
            ["Relational storage", "SQLite via SQLAlchemy"],
            ["PDF parsing", "PyMuPDF"],
            ["Validation / config", "Pydantic, Pydantic Settings"],
            ["Testing", "Pytest, pytest-asyncio, deterministic fakes for all external calls"],
            ["Containerization", "Docker, Docker Compose (multi-stage, non-root, health-checked)"],
            ["Deployment", "Render (Blueprint-based, two Docker web services)"],
        ],
        col_widths=[2.0, 4.5],
    )

    # 6. API Surface
    add_heading(doc, "6. API Surface", level=1)
    add_body(
        doc,
        "All endpoints are prefixed with /api/v1; full interactive docs are "
        "served at /docs (Swagger) and /redoc.",
    )
    add_table(
        doc,
        ["Method", "Path", "Purpose"],
        [
            ["GET", "/health", "Liveness + DB check"],
            ["POST", "/documents/upload", "Ingest one or more PDFs"],
            ["GET", "/documents, /documents/{id}", "List / inspect ingested documents"],
            ["GET", "/documents/{id}/assets(...)", "Extracted images/tables + file download"],
            ["POST", "/search", "Semantic search (multi-modal, filterable)"],
            ["POST", "/orchestrate", "Full multi-agent pipeline"],
            ["POST", "/vision/analyze", "Standalone image analysis"],
            ["POST", "/vision/documents/{id}/process", "(Re)run visual asset processing"],
            ["GET", "/sql/tables, /sql/schema", "Structured-data schema discovery"],
            ["POST", "/sql/execute", "Execute raw, validated read-only SQL"],
            ["POST", "/sql/query", "Natural-language question -> SQL -> results"],
            ["POST", "/guardrails/validate", "Standalone input safety check"],
            ["GET/POST", "/evaluation/*", "Ad-hoc / historical evaluation reports"],
            ["GET", "/observability/*", "Deep health, metrics, agent performance, retrieval stats, execution history"],
        ],
        col_widths=[0.8, 2.6, 3.1],
    )

    # 7. Trust, Safety & Observability
    add_heading(doc, "7. Trust, Safety & Observability", level=1)
    add_bullets(doc, [
        "Guardrails run on every /orchestrate request: input is screened for prompt injection/jailbreak/unsafe content before any agent executes, and the final answer is scored for grounding/confidence before being returned.",
        "Evaluation: every orchestrator run automatically produces an EvaluationReport (retrieval quality, citation coverage, grounding, confidence), retrievable by thread_id.",
        "Observability: every API request gets a correlation id (X-Request-ID), propagated through logs; per-agent timing is recorded into an in-process metrics store, visible live on the Streamlit Observability page.",
        "SQL safety: only single, read-only SELECT/WITH statements are permitted. Destructive keywords and multi-statement input are rejected at the validation layer, and PRAGMA query_only enforces the same restriction at the SQLite connection level as an independent second safeguard.",
        "Graceful degradation: every LLM-backed call is wrapped so an API failure or missing key produces a safe fallback instead of a crash.",
    ])

    # 8. Testing
    add_heading(doc, "8. Testing", level=1)
    add_bullets(doc, [
        "170+ pytest tests, one file per module/feature area (chunking, document upload, embeddings, evaluation, guardrails, health, observability, orchestration, PDF parsing, production config, search, SQL, vector store, vision).",
        "The entire suite runs offline against deterministic fakes for OpenAI chat/embedding/vision calls and SQL generation -- no API key or running Qdrant instance required to validate correctness.",
        "pyproject.toml also configures ruff linting (line length 88, first-party import ordering for backend/frontend).",
    ])

    # 9. Deployment
    add_heading(doc, "9. Deployment", level=1)
    add_bullets(doc, [
        "Docker: two independent images -- Dockerfile (backend; full LangChain/LangGraph/FAISS/PyMuPDF set) and Dockerfile.frontend (frontend; lightweight streamlit/httpx/dotenv set) -- both multi-stage and non-root, each with a container-level HEALTHCHECK.",
        "Docker Compose: orchestrates both services with named volumes for persistence across restarts, restart: unless-stopped, and per-service memory/CPU limits. The frontend waits on the backend's service_healthy condition before starting.",
        "Render: a render.yaml Blueprint provisions omnibrain-backend and omnibrain-frontend as two Docker web services on Render's free plan, each with its own health-check path, deploying the project live.",
        "Verified: both images build and start successfully, report healthy, and data (a real SQLite write) survives a full docker compose down && docker compose up cycle.",
    ])

    # 10. Known Limitations
    add_heading(doc, "10. Known Limitations", level=1)
    add_bullets(doc, [
        "Single-process state: the LangGraph MemorySaver checkpointer, metrics store, and evaluation-report store are in-process singletons -- running multiple Uvicorn workers or replicas gives each process independent state.",
        "SQL Agent scope: answers questions about OmniBrain's own ingestion metadata (documents/chunks/assets), not arbitrary external databases.",
        "Output guardrail grounding check is a citation-presence/relevance heuristic, not a full NLI/entailment model.",
    ])

    # 11. Future Work
    add_heading(doc, "11. Possible Future Work", level=1)
    add_bullets(doc, [
        "Externalize orchestrator/metrics/evaluation state to a shared store (e.g. Redis) to support horizontal scaling.",
        "Replace the heuristic grounding check with a proper entailment model for stronger guarantees.",
        "Extend the SQL Agent to safely query user-provided external databases under the same read-only guarantees.",
        "Add authentication/authorization and per-user document isolation for multi-tenant use.",
    ])

    # 12. Conclusion
    add_heading(doc, "12. Conclusion", level=1)
    add_body(
        doc,
        "OmniBrain demonstrates an end-to-end, production-minded agentic RAG "
        "system: multi-modal document understanding, LLM-based routing with "
        "a safe deterministic fallback, structured-data access with hard "
        "read-only guarantees, and a full trust layer (guardrails, "
        "evaluation, observability) -- all wrapped in a tested, "
        "containerized, and actually-deployed application rather than a "
        "notebook prototype.",
    )

    doc.save(OUTPUT_PATH)
    print(f"Saved {OUTPUT_PATH}")


if __name__ == "__main__":
    build()
