# Multi-Agent Campus Companion

A modular Python 3.10+ multi-agent web application built with **Streamlit**, **SQLite**, and the official **Google GenAI SDK (`google-genai`)**. It helps students prepare structured, source-grounded plans for hackathons, technical seminars, and engineering project demonstrations using an orchestrated **Planner -> Researcher -> Reviewer** pipeline.

---

## Key Features

- **Sequential Multi-Agent Orchestration (`orchestrator.py`)**: Coordinates `Planner -> Researcher -> Reviewer` over shared state, enforces a bounded execution cap (`MAX_STEPS = 6`, `MAX_REVISIONS = 2`), and records every handoff in `agent_messages`.
- **Planner Agent (`agents/planner.py`)**: Decomposes student event goals into structured **Research**, **Preparation**, and **Review** tasks saved to SQLite (`agent_tasks`), and synthesizes/revises combined action plans.
- **Researcher Agent (`agents/researcher.py`)**: Searches all Markdown guides in `knowledge_base/` (and optional user-supplied notes), synthesizes cited notes with `[Source: filename.md]`, and explicitly flags `MISSING_RESEARCH_INFO` without hallucinating when domain documentation is absent.
- **Reviewer Agent (`agents/reviewer.py`)**: Audits the combined plan against three strict criteria (goal/outcome coverage, concrete actionable tasks, and valid `[Source: ...]` references), returning `APPROVED` or `NEEDS_REVISION` with actionable fixes.
- **SQLite Persistence (`database.py`)**: Parameterized queries across four normalized tables (`projects`, `agent_tasks`, `agent_messages`, `project_results`).
- **Interactive 3-Tab Streamlit UI (`app.py`)**:
  1. **Create & Run Project** (with strict validation, live `st.status` progress, and 3 one-click test presets)
  2. **Agent Results & Orchestrator Trace** (tasks, cited research, reviewer feedback, final plan, and chronological message trace)
  3. **Database & Knowledge Base Viewer** (live table browser and local `.md` guide inspector)

---

## Project Structure

```text
.
├── .env                          # Local API key and model config (ignored by Git)
├── .gitignore                    # Excludes .env, venv/, __pycache__/, *.pyc, .DS_Store
├── requirements.txt              # Python dependencies
├── database.py                   # SQLite schema initialization and parameterized CRUD helpers
├── llm_client.py                 # Google GenAI SDK wrapper with .env loading & model fallback
├── orchestrator.py               # Sequential coordinator, revision loop, and MAX_STEPS guard
├── seed_data.py                  # Initializes DB and populates 3 realistic sample test cases
├── app.py                        # 3-tab Streamlit web application
├── agents/
│   ├── __init__.py
│   ├── planner.py                # PlannerAgent (task decomposition & plan synthesis/revision)
│   ├── researcher.py             # ResearcherAgent (local KB search & grounded citations)
│   └── reviewer.py               # ReviewerAgent (3-criteria evaluation & critique loop)
├── knowledge_base/
│   ├── hackathon_guide.md        # 24h/36h hackathon scoping, MVP, timeboxing & pitch guide
│   ├── technical_seminar_guide.md# Abstract, literature review, slides, IEEE/APA & Q&A guide
│   └── project_demo_guide.md     # Live engineering & IoT demo fallbacks, rubric & edge tests
├── README.md
└── PROJECT_REPORT.md
```

---

## Architecture Workflow

```text
User Input / Preset (app.py)
        │
        ▼
  Orchestrator (MAX_STEPS = 6, MAX_REVISIONS = 2)
        │
        ├──► Step 1: Planner Agent ──► writes Research/Preparation/Review tasks -> SQLite (agent_tasks)
        │
        ├──► Step 2: Researcher Agent ──► searches knowledge_base/*.md (+ optional user notes)
        │       ├── If NO topic match -> flags MISSING_RESEARCH_INFO -> stops cleanly
        │       └── If match found    -> synthesizes notes with [Source: filename.md]
        │
        ├──► Step 3: Planner Synthesis ──► merges tasks + cited notes into Combined Plan
        │
        └──► Step 4+: Reviewer Agent (3-criteria check)
                ├── APPROVED       ──► persists final plan -> SQLite (project_results) -> COMPLETED
                └── NEEDS_REVISION ──► loops back to Planner (up to MAX_REVISIONS=2 / MAX_STEPS=6)
```

---

## Setup Instructions

### 1. Configure `.env`
Create a `.env` file in the repository root (already ignored by `.gitignore`):

```env
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-4-neon
```

> `llm_client.py` reads `GEMINI_API_KEY` and `GEMINI_MODEL` via `python-dotenv` and automatically falls back across `gemini-3.8-flash`, `gemini-4-hydrogen`, `gemini-3.5-flash-lite`, `gemini-4-argon`, and `gemini-3.7-flash` if the primary model hits tier rate limits or timeouts.

### 2. Windows (PowerShell) Setup & Launch

Using direct `.\venv\Scripts\...` executable paths ensures Windows PowerShell execution policies never block commands:

```powershell
python -m venv venv
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\venv\Scripts\python.exe seed_data.py
.\venv\Scripts\streamlit.exe run app.py
```

### 3. Linux / macOS Setup & Launch

```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python seed_data.py
streamlit run app.py
```

Open `http://localhost:8501` in your browser.

---

## Verification & Test Cases

In Tab 1 (**Create & Run Project**), use the three one-click test preset buttons:

1. **Test Case 1 (Successful Run):** *Smart India Hackathon 2026* — matches `hackathon_guide.md`, clears review on Round 1, status `COMPLETED`.
2. **Test Case 2 (Missing Research Info):** *Post-Quantum Lattice Cryptography* — not present in `knowledge_base/`, flags `MISSING_RESEARCH_INFO` without fabricating citations.
3. **Test Case 3 (Reviewer Requests Improvement):** *Smart Grid IoT Monitoring* — triggers `force_initial_critique=True`, enters the Orchestrator's revision loop (`NEEDS_REVISION` -> refined plan -> `APPROVED`), status `COMPLETED`.

To reset the SQLite database back to the 3 pre-seeded baseline records:

```powershell
.\venv\Scripts\python.exe seed_data.py --reset
```
.\venv\Scripts\activate
.\venv\Scripts\streamlit.exe run app.py
ctrl + c