# Autonomous Job Application Agent with Human-in-the-Loop

[![tests](https://github.com/tarun-21203/Autonomous-Job-Application/actions/workflows/tests.yml/badge.svg)](https://github.com/tarun-21203/Autonomous-Job-Application/actions/workflows/tests.yml)

Find, score, and prepare applications from your own resume evidence.
You approve every step and submit yourself: nothing is sent on your behalf.

See [docs/DEMO.md](docs/DEMO.md) for a two-minute walkthrough.

## Introduction

The Autonomous Job Application Agent is an intelligent platform that helps job seekers discover and evaluate roles with human oversight. Built with **FastAPI** and lightweight agent modules, the system automates research, scoring, and evidence-based resume tailoring. It does **not** submit applications: execution handlers are dry-run stubs, and a human must confirm any submission made outside the app.

## Background

Job search is noisy and time-consuming. Applicants often face repetitive research, poor matching, and manual tailoring of documents. This project combines deterministic agents, evidence retrieval from the candidate's own resume, and transparent fit scoring to speed up discovery — while keeping a human in control of final actions.

## Key Features

### Core Application

- **Resume Upload & Parsing** – Accepts common resume formats and extracts achievements and skills for downstream scoring.
- **Job Research & Normalization** – `ResearchAgent` normalizes job postings from pluggable sources for consistent scoring.
- **Scoring Workflow** – `ScoringAgent` ranks and classifies jobs (e.g., `apply`, `review`, `skip`) with transparent rationale.
- **Resume Tailoring** – `WritingAgent` and `ResumeCoachAgent` surface existing resume evidence for matching skills and flag missing skills as gaps. They do not invent experience.
- **Human-in-the-Loop Orchestration** – `SupervisorAgent` enforces approval checkpoints before irreversible steps.
- **Safe Execution Queue** – Controlled execution modes (dry-run stubs) plus explicit confirmation prevent accidental submission.
- **Application Tracker** – Track every role from evaluated to offer, update statuses in the UI.
- **Tailored Downloads** – Download an evidence-based tailored resume and cover letter (DOCX or Markdown) per role. Missing skills are flagged as gaps, never claimed.
- **Salary Filter & Freshness** – Minimum-salary filtering, posted dates, and new-match alerts on repeat searches.
- **Interview Prep & Alerts** – Per-role interview prep download, follow-up reminders, tracker notes, and full data export (JSON).
- **Seniority & Work Authorization Checks** – Scoring flags senior/junior mismatch and sponsorship wording in postings.
- **Privacy Controls** – Local-only storage, delete-my-data in one click. See [PRIVACY.md](PRIVACY.md).
- **Persistence** – Default SQLite persistence for profiles, jobs, search runs and audit history.

### Ranking and Evidence

- **Keyword-Vector Ranking (FAISS)** – Per-profile FAISS indexes rank jobs by hashed keyword similarity. This is deterministic keyword matching, **not** embedding-based semantic search.
- **Evidence Retrieval** – Extracts resume lines that actually mention a required or preferred skill. Unrelated achievements are not presented as evidence.
- **Hybrid Ranking** – Combines keyword similarity with explicit fit scores so results stay explainable.

## Implementation

### 1. Evidence-based Retrieval (RAG)

- The `rag_service` identifies candidate resume lines that overlap required and preferred skills from the job posting. This yields concise evidence used by agents to craft targeted resume bullets and explanations.

### 2. Keyword-Vector Ranking (FAISS + Hashed Embedder)

- The project ships a `HashedEmbedder` and a `FaissVectorMemory` wrapper. Jobs are indexed per-profile and ranked by hashed keyword overlap, then blended with fit scores. Real embedding-based semantic search is future work, not a current feature.

### 3. Hybrid Recommendation & Scoring

- Recommendations combine keyword similarity with explicit fit scores derived from alias-aware skill matching, role signals, and normalised location matching.

## Getting Started

### Prerequisites

- **Python** 3.11+
- **pip** (or similar installer)
- **faiss-cpu** and **numpy** are currently required by `requirements.txt` for keyword-vector ranking

### Environment Setup

1. Create and activate a virtual environment:

```bash
python -m venv .venv
# Windows
.venv\Scripts\activate
# macOS / Linux
source .venv/bin/activate
```

2. Install dependencies:

```bash
pip install -r requirements.txt
# or install the package in editable mode
pip install -e .
```

3. (Optional) Create a `.env` file for configuration:

```env
SERPAPI_API_KEY=your_serpapi_key_here
DATABASE_PATH=data/agent.db
# Optional: override the default public job boards
# GREENHOUSE_BOARDS=stripe,airbnb
# LEVER_COMPANIES=pointclickcare,getmaple
# add any other provider keys or overrides
```

### Running the Application

One command with Docker:

```bash
docker compose up --build
```

Then open `http://127.0.0.1:8000/`. Try it with
[`examples/sample_resume.txt`](examples/sample_resume.txt).

Or start the FastAPI server directly (development):

```bash
uvicorn backend.app.main:app --reload --port 8000
```

Open the UI served from the backend at:

- `http://127.0.0.1:8000/`

Health endpoint:

- `GET /health`

API groups (prefixes):

- `/resumes` – resume upload and profile management
- `/jobs` – job ingestion and metadata
- `/searches` – saved searches and runs
- `/applications` – application records and transitions
- `/executions` – execution tasks and approvals
- `/feedback` – aggregated feedback summaries
- `/orchestrator` – orchestrator runs and audit history

## Technology Stack

### Backend

- **Python 3.11+** – language
- **FastAPI** – web framework
- **Uvicorn** – ASGI server
- **Pydantic** – data models
- **SQLite** (default) – simple persistence

### Ranking & Parsing

- **FAISS** – hashed keyword-vector index (`faiss-cpu`)
- **NumPy** – vector routines
- **pypdf** – PDF resume parsing

### Frontend

- **Static UI** – minimal static dashboard served from `backend/app/static`

## System Architecture

```
┌─────────────────┐    ┌────────────────────────┐    ┌─────────────────┐
│   Frontend      │    │      Backend/API       │    │   Persistence   │
│ (static UI)     │◄──►│  FastAPI + Agents      │◄──►│  SQLite + FAISS │
│ index.html      │    │  RAG / Vector Memory   │    │  (data/faiss/)  │
└─────────────────┘    └────────────────────────┘    └─────────────────┘
```

## Project Structure

```
Agentic AI/
├── backend/
│   ├── app/
│   │   ├── agents/          # Research, Scoring, Writing, Supervisor agents
│   │   ├── api/             # FastAPI routes
│   │   ├── services/        # RAG, vector memory, orchestration, parsing
│   │   ├── core/            # config and settings
│   │   └── static/          # lightweight frontend (index.html)
├── data/                   # FAISS indexes, sqlite DB (data/agent.db)
├── tests/                  # unit tests
├── requirements.txt
├── pyproject.toml
└── README.md
```

## Running Tests

```bash
python -m unittest discover -s tests
```

## Contributing

- File bugs or feature requests as issues.
- Send focused PRs with tests and clear descriptions.

## Notes & Roadmap

- Execution handlers are safe stubs — the app never submits an application.
- Job sources are mock data, RemoteOK, Greenhouse, Lever and Ashby public boards, and SerpApi Google Jobs when `SERPAPI_API_KEY` is set. There is no LinkedIn scraping. Saved-search salary minimum filters out postings known to pay below it; postings without salary data are kept with a warning.
- This is a local, single-user app. It has no authentication or multi-user isolation, so do not expose it to the internet as-is. Resume text is stored in local SQLite for scoring and is not returned by the profile API.
- Resume uploads are limited to 5 MB by default (`MAX_RESUME_UPLOAD_BYTES`).
- Future improvements: provider-backed embeddings, Postgres + pgvector, richer job-source integrations, and a polished review dashboard.

---

Agentic AI — help job seekers find better fits, faster, with clear human oversight.
