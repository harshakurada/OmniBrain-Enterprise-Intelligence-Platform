# OmniBrain — Project Report

**Agentic Multi-Modal RAG Orchestrator**
Repository: https://github.com/harshakurada/OmniBrain-Enterprise-Intelligence-Platform

---

## 1. Executive Summary

OmniBrain is a production-oriented, multi-agent Retrieval-Augmented Generation (RAG) platform. A LangGraph-orchestrated Supervisor routes natural-language questions to specialized **Retrieval**, **Vision**, and **SQL** agents, synthesizes a single citation-grounded answer, and validates it through a guardrails / evaluation / observability layer. The system is served by a **FastAPI** backend and a **Streamlit** UI, is fully containerized with Docker, and is deployed live on Render.

The project was built in seven incremental modules, each adding a self-contained capability on top of the last — from basic scaffolding through multi-modal document intelligence to production hardening — and is backed by an offline-runnable pytest suite of 170+ tests.

---

## 2. Objectives

- Answer natural-language questions grounded in the user's own uploaded documents, with citations, rather than relying on an LLM's unverified output.
- Go beyond plain text: understand images, charts, and tables embedded in PDFs, not just prose.
- Allow questions that mix document knowledge with structured data (e.g. "how many documents did I upload this week?") by giving the system safe, read-only access to its own metadata.
- Make every answer auditable: guardrail checks, an automatic per-run evaluation report, and full execution traces.
- Ship something that actually runs — Dockerized, health-checked, and deployed, not just a local prototype.

---

## 3. System Architecture

### 3.1 High-level layout

```
Streamlit UI (8501)  <--HTTP/JSON-->  FastAPI Backend (8000)
                                            |
                        +-------------------+-------------------+
                        |                   |                   |
                 Ingestion Pipeline   LangGraph Orchestrator   Guardrails /
                 (parse/chunk/embed)  (Supervisor + agents)    Evaluation /
                        |                   |                   Observability
                        v                   v
             SQLite (docs/chunks/assets)   Qdrant vector index
                        |                   (fallback: local FAISS)
                        +---------> OpenAI API (chat / embeddings / vision)
```

### 3.2 Document ingestion (`POST /api/v1/documents/upload`)

Each uploaded PDF is validated, stored, parsed (text, tables, images), chunked, and — for any images/tables found — sent to the Vision Agent for description/structuring. Text and visual chunks are combined, embedded via OpenAI embeddings, and upserted into the vector index. One file failing does not abort the rest of a batch; failures are recorded per-document with an error message rather than crashing the request.

### 3.3 Multi-agent orchestration (`POST /api/v1/orchestrate`)

This is the core LangGraph state machine:

1. **Input guardrail** — screens for prompt injection / jailbreak attempts before any agent runs.
2. **Supervisor** — classifies intent using an LLM (`ChatOpenAI.with_structured_output`), with a deterministic keyword-based fallback if the LLM call fails or is unavailable. Decides which of `retrieval`, `vision`, `sql` to invoke.
3. **Fan-out** — the selected agents run in parallel:
   - **Retrieval Agent** — semantic search across text, image-caption, and table chunks.
   - **Vision Agent** — multi-modal search restricted to image/table chunks.
   - **SQL Agent** — Text-to-SQL over OmniBrain's own metadata tables, executed through a read-only-enforced path.
4. **Synthesizer** — merges and deduplicates results from every branch that ran, and produces one grounded answer with citations.
5. **Output guardrail** — scores the response for grounding/confidence before it's returned.

A node throwing an exception never aborts the whole run — it's captured into `errors`/`execution_trace`, and the graph still reaches a (possibly degraded) final answer. Conversation state persists per `thread_id` via LangGraph's `MemorySaver` checkpointer.

### 3.4 Backend layering

```
backend/app/
├── api/            FastAPI routers + dependency injection (deps.py)
├── agents/         LangGraph nodes, graph assembly, orchestrator entry point
├── guardrails/      Input/output safety checks
├── evaluation/      Automatic per-run evaluation reports
├── observability/   Request-id context, in-process metrics store
├── services/        Parsing, chunking, embeddings, vector store, vision, Text-to-SQL, SQL execution
├── schemas/         Pydantic request/response DTOs
├── database/        SQLAlchemy engine/session, ORM models
├── config/          Centralized Pydantic Settings (env-driven)
└── core/            Exception handlers, logging, startup validation
```

Every service is constructed through `backend/app/api/deps.py`, so an implementation (e.g. the vector store backend) can be swapped without touching any caller.

---

## 4. Feature Breakdown by Module

| # | Module | What it delivers |
|---|--------|-------------------|
| 1 | Foundation | FastAPI/Streamlit scaffold, SQLite persistence, centralized config, structured logging, health check |
| 2 | Document Intelligence | PDF ingestion: parsing, recursive chunking, OpenAI embeddings, vector indexing (Qdrant with automatic local-FAISS fallback) |
| 3 | Orchestration | LangGraph multi-agent graph: Supervisor, Retrieval Agent, Response Synthesizer |
| 4 | Vision Intelligence | Image/table extraction from PDFs, GPT-4o Vision Agent, multi-modal retrieval and citations |
| 5 | SQL Intelligence | Text-to-SQL Agent with read-only-enforced schema discovery and execution |
| 6 | Trust Layer | Guardrails (prompt-injection/jailbreak detection, response grounding), automatic evaluation, request-level observability |
| 7 | Production Hardening | Fail-fast startup validation, Docker (multi-stage, non-root, health-checked), connection reuse, deployment docs, live Render deployment |

---

## 5. Technology Stack

| Layer | Technology |
|---|---|
| Backend framework | FastAPI, Uvicorn |
| Frontend | Streamlit |
| Agent orchestration | LangGraph, LangChain |
| LLM / embeddings / vision | OpenAI (GPT-4o, embeddings API) |
| Vector search | Qdrant (primary), FAISS (automatic local fallback) |
| Relational storage | SQLite via SQLAlchemy |
| PDF parsing | PyMuPDF |
| Validation / config | Pydantic, Pydantic Settings |
| Testing | Pytest, pytest-asyncio, deterministic fakes for all external calls |
| Containerization | Docker, Docker Compose (multi-stage, non-root images with `HEALTHCHECK`) |
| Deployment | Render (Blueprint-based, two Docker web services) |

---

## 6. API Surface

All endpoints are prefixed with `/api/v1`; full interactive docs are served at `/docs` (Swagger) and `/redoc`.

| Method | Path | Purpose |
|---|---|---|
| GET | `/health` | Liveness + DB check |
| POST | `/documents/upload` | Ingest one or more PDFs |
| GET | `/documents`, `/documents/{id}` | List / inspect ingested documents |
| GET | `/documents/{id}/assets`, `/documents/{id}/assets/{asset_id}/file` | Extracted images/tables + file download |
| POST | `/search` | Semantic search (multi-modal, filterable by `chunk_types`) |
| POST | `/orchestrate` | Full multi-agent pipeline |
| POST | `/vision/analyze` | Standalone image analysis |
| POST | `/vision/documents/{id}/process` | (Re)run visual asset processing |
| GET | `/sql/tables`, `/sql/schema` | Structured-data schema discovery |
| POST | `/sql/execute` | Execute raw, validated read-only SQL |
| POST | `/sql/query` | Natural-language question → SQL → results |
| POST | `/guardrails/validate` | Standalone input safety check |
| POST | `/evaluation/evaluate`, GET `/evaluation/reports[/{thread_id}]` | Ad-hoc / historical evaluation reports |
| GET | `/observability/*` | Deep health, metrics, agent performance, retrieval stats, execution history |

---

## 7. Trust, Safety & Observability

- **Guardrails** run on every `/orchestrate` request: input is screened for prompt injection/jailbreak/unsafe content before any agent executes, and the final answer is scored for grounding/confidence before being returned.
- **Evaluation**: every orchestrator run automatically produces an `EvaluationReport` (retrieval quality, citation coverage, grounding, confidence), retrievable by `thread_id`.
- **Observability**: every API request gets a correlation id (`X-Request-ID`), propagated through logs; per-agent timing is recorded into an in-process metrics store. All of this is visible live on the Streamlit **Observability** page or via `/observability/*` and `/evaluation/*`.
- **SQL safety**: only single, read-only `SELECT`/`WITH` statements are permitted. Destructive keywords and multi-statement input are rejected at the validation layer, and `PRAGMA query_only` enforces the same restriction at the SQLite connection level as a second, independent safeguard.
- **Graceful degradation**: every LLM-backed call (Supervisor routing, synthesis, vision, SQL generation) is wrapped so that an API failure or missing key produces a safe fallback (deterministic keyword routing, an "ungrounded" notice, etc.) instead of a crash.

---

## 8. Testing

- 170+ pytest tests, one file per module/feature area (chunking, document upload, embeddings, evaluation, guardrails, health, observability, orchestration, PDF parsing, production config, search, SQL, vector store, vision).
- The entire suite runs **offline**, against deterministic fakes for OpenAI chat/embedding/vision calls and SQL generation — no API key or running Qdrant instance required to validate correctness.
- `pyproject.toml` also configures `ruff` linting (line length 88, first-party import ordering for `backend`/`frontend`).

---

## 9. Deployment

- **Docker**: two independent images — `Dockerfile` (backend; full LangChain/LangGraph/FAISS/PyMuPDF dependency set) and `Dockerfile.frontend` (frontend; lightweight streamlit/httpx/dotenv set) — both multi-stage and non-root, each with a container-level `HEALTHCHECK`.
- **Docker Compose**: orchestrates both services with named volumes (`omnibrain_storage`, `omnibrain_logs`) for persistence across restarts, `restart: unless-stopped`, and per-service memory/CPU limits. The frontend waits on the backend's `service_healthy` condition before starting.
- **Render**: a `render.yaml` Blueprint provisions `omnibrain-backend` and `omnibrain-frontend` as two Docker web services on Render's free plan, each with its own health-check path, deploying the project live without a local machine running.
- Verified: both images build and start successfully, report `healthy`, and data (a real SQLite write) survives a full `docker compose down && docker compose up` cycle.

---

## 10. Known Limitations

- **Single-process state**: the LangGraph `MemorySaver` checkpointer, metrics store, and evaluation-report store are in-process singletons — running multiple Uvicorn workers or replicas gives each process independent state. Scaling out safely would require externalizing this state (e.g. to Redis).
- **SQL Agent scope**: answers questions about OmniBrain's own ingestion metadata (documents/chunks/assets), not arbitrary external databases.
- **Output guardrail grounding check** is a citation-presence/relevance heuristic, not a full NLI/entailment model.

---

## 11. Possible Future Work

- Externalize orchestrator/metrics/evaluation state to a shared store (e.g. Redis) to support horizontal scaling.
- Replace the heuristic grounding check with a proper entailment model for stronger guarantees.
- Extend the SQL Agent to safely query user-provided external databases under the same read-only guarantees.
- Add authentication/authorization and per-user document isolation for multi-tenant use.

---

## 12. Conclusion

OmniBrain demonstrates an end-to-end, production-minded agentic RAG system: multi-modal document understanding, LLM-based routing with a safe deterministic fallback, structured-data access with hard read-only guarantees, and a full trust layer (guardrails, evaluation, observability) — all wrapped in a tested, containerized, and actually-deployed application rather than a notebook prototype.
