# Project Assessment Report: Multi-Agent Campus Companion

## 1. Problem Statement

University students routinely prepare for high-stakes academic and technical milestones—such as 24-hour/36-hour hackathons (e.g., Smart India Hackathon), technical literature seminars, and final-year engineering project demonstrations—under tight deadlines. Using a single monolithic LLM prompt for this preparation suffers from three major reliability problems:

1. **Lack of Structured Execution**: A single prompt often mixes brainstorming, missing prerequisites, and final formatting together without decomposing work into verifiable Research, Preparation, and Quality-Review phases.
2. **Unverified Hallucinations**: When a student asks about specialized topics outside local approved course/event guides (such as Post-Quantum Lattice Cryptography), generic single-shot assistants invent plausible-sounding references or unsupported advice instead of flagging missing documentation.
3. **No Self-Correction or Traceability**: Single-turn responses provide no audit trail of how tasks were assigned, which sources were consulted, or whether an independent reviewer checked the output against the student's actual goal and rubric.

**Solution:** Build the **Multi-Agent Campus Companion**, a stateful Streamlit + SQLite + Google Gemini application coordinating specialized **Planner**, **Researcher**, and **Reviewer** agents under a bounded **Orchestrator** with local knowledge-base grounding, strict citation rules, automated revision loops, and full persistence.

---

## 2. Features Implemented

1. **Sequential Multi-Agent Pipeline (`orchestrator.py`)**:
   - Coordinates `Planner -> Researcher -> Planner Synthesis -> Reviewer` over shared execution state.
   - Enforces safety caps (`MAX_STEPS = 6`, `MAX_REVISIONS = 2`) to prevent infinite loops.
   - Logs every instruction and handoff with timestamps into `agent_messages`.
2. **Goal Decomposition & Plan Synthesis (`agents/planner.py`)**:
   - Breaks `(student_name, event_name, topic, expected_outcome)` into structured **Research**, **Preparation**, and **Review** tasks saved to `agent_tasks`.
   - Synthesizes combined Markdown preparation plans and iteratively refines them whenever Reviewer feedback requests improvements.
3. **Grounded Local Knowledge Retrieval (`agents/researcher.py`)**:
   - Scans all `.md` files in `knowledge_base/` plus optional user-supplied **Additional Approved Notes**.
   - Distinguishes core topic domain keywords from generic event terms so absent topics cleanly trigger `MISSING_RESEARCH_INFO` without hallucinating sources.
   - Outputs concise, cited notes tagged with `[Source: filename.md]`.
4. **3-Criteria Quality Reviewer (`agents/reviewer.py`)**:
   - Evaluates plans against: (1) Goal & Expected Outcome Coverage, (2) Concrete Actionable Tasks, and (3) Valid `[Source: ...]` References.
   - Supports `force_initial_critique: bool = False` to demonstrate automated critique-and-revision workflows (`NEEDS_REVISION` -> refinement -> `APPROVED`).
5. **SQLite Persistence & Seed Data (`database.py`, `seed_data.py`)**:
   - Parameterized SQL CRUD helpers across `projects`, `agent_tasks`, `agent_messages`, and `project_results`.
   - Pre-populates 3 complete baseline runs on initial launch via `seed_data.py`.
6. **3-Tab Streamlit Web Interface (`app.py`)**:
   - **Create & Run Project**: Strict blank/whitespace validation, 3 one-click preset buttons, live `st.status` progress indicator, and Markdown export.
   - **Agent Results & Orchestrator Trace**: Project selector, status badges, task table, cited research notes, reviewer feedback, final plan, and chronological inter-agent message log.
   - **Database & Knowledge Base Viewer**: Live DataFrames for all 4 SQLite tables plus Markdown preview of `knowledge_base/` guides.
7. **Resilient Gemini API Client (`llm_client.py`)**:
   - Uses official `google-genai` SDK (`client.interactions.create`) with Pydantic structured JSON outputs (`response_format`), loading `GEMINI_API_KEY` and `GEMINI_MODEL` from `.env` via `python-dotenv` with automatic fallback (`gemini-4-neon` -> `gemini-3.8-flash` -> `gemini-4-hydrogen` -> `gemini-3.5-flash-lite` -> `gemini-4-argon` -> `gemini-3.7-flash`).

---

## 3. Application Architecture & Workflow

```text
+-------------------------------------------------------------------------+
|                        Streamlit UI (app.py)                            |
|  [Tab 1: Create & Run]  [Tab 2: Results & Trace]  [Tab 3: DB & KB View] |
+------------------------------------+------------------------------------+
                                     |
                                     v
+-------------------------------------------------------------------------+
|               CampusOrchestrator (orchestrator.py)                      |
|   Shared State  |  MAX_STEPS = 6  |  MAX_REVISIONS = 2  |  SQLite Logs  |
+----+-------------------------------+-------------------------------+----+
     |                               |                               |
     v Step 1 & 3 (+ Revisions)      v Step 2                        v Step 4+
+----+-------------+       +---------+----------+         +----------+---------+
| PlannerAgent     |       | ResearcherAgent    |         | ReviewerAgent      |
| (planner.py)     |       | (researcher.py)    |         | (reviewer.py)      |
| - Task breakdown |       | - Search *.md KB   |         | - Check outcome    |
| - Plan synthesis |       | - [Source: ...]    |         | - Check tasks      |
| - Revision edits |       | - MISSING_RESEARCH |         | - Check citations  |
+----+-------------+       +---------+----------+         +----------+---------+
     |                               |                               |
     +-------------------------------+-------------------------------+
                                     |
                                     v
+-------------------------------------------------------------------------+
|               Google GenAI Interactions API (llm_client.py)             |
|        & SQLite Persistence Layer (database.py -> campus_companion.db)  |
+-------------------------------------------------------------------------+
```

### Step-by-Step Execution Flow
1. **Validation & Project Initialization**: UI validates non-empty fields; `Orchestrator` creates a `projects` row (`IN_PROGRESS`).
2. **Step 1 — Planner**: Generates 4–6 structured tasks covering `Research`, `Preparation`, and `Review` and stores them in `agent_tasks`.
3. **Step 2 — Researcher**: Searches `knowledge_base/*.md` and optional user notes.
   - If zero matching topic coverage exists (and no additional notes are provided), flags `MISSING_RESEARCH_INFO`, marks Review `SKIPPED`, writes a clear diagnostic explanation to `project_results`, and halts cleanly.
   - Otherwise synthesizes grounded research notes with `[Source: ...]` tags.
4. **Step 3 — Planner Synthesis**: Combines tasks and cited findings into an actionable Markdown plan.
5. **Step 4+ — Reviewer & Bounded Revision Loop**:
   - Audits the plan across all 3 criteria.
   - If `APPROVED`, marks `projects.status = "COMPLETED"` and saves the final plan and review to `project_results`.
   - If `NEEDS_REVISION` and `revision_count < MAX_REVISIONS` and `step_count < MAX_STEPS`, sends actionable fixes back to `Planner` for refinement and re-evaluates.

---

## 4. Database & Knowledge-Base Design

### SQLite Schema (`campus_companion.db`)

| Table | Columns | Purpose |
|---|---|---|
| `projects` | `project_id` (PK), `student_name`, `event_name`, `topic`, `expected_outcome`, `status` | Stores each student submission and overall workflow status (`COMPLETED`, `MISSING_RESEARCH_INFO`, `MAX_STEPS_EXCEEDED`, `FAILED`). |
| `agent_tasks` | `task_id` (PK), `project_id` (FK), `agent_name`, `task_description`, `task_status`, `output` | Tracks Research, Preparation, and Review subtasks assigned by Planner and updated by owning agents. |
| `agent_messages` | `message_id` (PK), `project_id` (FK), `from_agent`, `to_agent`, `message_content`, `created_at` | Chronological audit log of every Orchestrator instruction and agent response. |
| `project_results` | `result_id` (PK), `project_id` (FK), `final_plan`, `reviewer_feedback`, `created_at` | Stores the final combined Markdown plan and Reviewer audit verdict. |

### Local Knowledge Base (`knowledge_base/`)

- `hackathon_guide.md`: 24-hour & 36-hour hackathon scoping, vertical-slice MVP architecture, timeboxing templates, 7-slide pitch deck structure, and stage rehearsal tips.
- `technical_seminar_guide.md`: 4-part abstract formula, 3-pass literature review methodology, 12–15 slide narrative structure, IEEE/APA citation rules, and 4-step live Q&A framework.
- `project_demo_guide.md`: 3-tier hardware/software/IoT fallback matrix, architecture & traceability design, academic rubric weights, edge-case & fault-injection testing, and 5-minute demo script.
- **Intentional Omissions**: Specialized domain topics such as *Post-Quantum Lattice Cryptography*, *Quantum Cryptography*, and *Astrophysics* are deliberately omitted to verify non-hallucination (`MISSING_RESEARCH_INFO`) behavior.

---

## 5. Screenshots

> Capture and insert the 5 screenshots below after opening `http://localhost:8501` in a browser:

1. **Screenshot 1 — Tab 1: Create & Run Project (Form, Input Validation & 3 One-Click Preset Buttons)**
   - *[Placeholder: Insert screenshot of Tab 1 showing the 3 preset buttons, input fields, and validation error alert when submitting blank fields]*
2. **Screenshot 2 — Tab 1: Live Multi-Agent Execution Progress (`st.status`)**
   - *[Placeholder: Insert screenshot of the expanded `st.status` widget updating step-by-step during Planner -> Researcher -> Reviewer execution]*
3. **Screenshot 3 — Tab 2: Successful Run Trace (`Smart India Hackathon 2026` — `COMPLETED`)**
   - *[Placeholder: Insert screenshot of Tab 2 displaying Planner Task Breakdown, Researcher `[Source: hackathon_guide.md]` citations, Reviewer `APPROVED` checklist, Final Combined Plan, and `agent_messages` timeline]*
4. **Screenshot 4 — Tab 2: Missing Research (`MISSING_RESEARCH_INFO`) & Reviewer Revision Loop (`Smart Grid IoT Monitoring`)**
   - *[Placeholder: Insert screenshot(s) showing Test Case 2 halted cleanly with `MISSING_RESEARCH_INFO` and Test Case 3 showing Round 1 `NEEDS_REVISION` -> Revision Loop -> Round 2 `APPROVED`]*
5. **Screenshot 5 — Tab 3: Database & Knowledge Base Viewer**
   - *[Placeholder: Insert screenshot of Tab 3 showing live DataFrames for `projects`, `agent_tasks`, `agent_messages`, `project_results` and rendered `knowledge_base/` Markdown preview]*

---

## 6. Prompts Used

Each agent invokes `llm_client.generate_structured(...)` via the Interactions API with Pydantic JSON schema enforcement:

1. **Planner — Task Breakdown (`agents/planner.py`)**:
   - *System Instruction*: *"You are the Planner Agent in the Multi-Agent Campus Companion system. Break the student's academic or campus event goal into concrete, actionable tasks covering all three mandatory phases: Research, Preparation, and Review. Assign Research tasks to 'Researcher', Preparation tasks to 'Planner', and Review tasks to 'Reviewer'. Return 4 to 6 crisp, practical tasks."*
2. **Planner — Combined Plan Synthesis & Revision (`agents/planner.py`)**:
   - *System Instruction*: *"You are the Planner Agent synthesizing a final actionable campus preparation plan. You MUST incorporate concrete milestones covering the student's expected outcome, preserve exact `[Source: filename]` citations from the Researcher's notes (do NOT invent new sources), use clean standard Markdown headings, bullet lists, and newlines (NEVER output HTML `<br>` tags), and if reviewer feedback is provided, directly address every requested fix."*
3. **Researcher — Grounded Synthesis & Missing Info Detection (`agents/researcher.py`)**:
   - *System Instruction (Matches Found)*: *"Synthesize concise, high-signal research notes STRICTLY from the provided source documents below. Only cite sources from the provided list using exact tags like `[Source: filename.md]`. If the provided documents do NOT genuinely contain substantive material for the student's specialized topic, set `status='MISSING_RESEARCH_INFO'` and explain what is missing."*
   - *System Instruction (No Topic Matches)*: *"Local search found NO documents in `knowledge_base/` covering the student's requested domain topic. You MUST set status to `'MISSING_RESEARCH_INFO'`, leave `sources_cited` empty `[]`, NEVER invent or cite non-existent sources, and clearly explain what topic documentation is missing."*
4. **Reviewer — 3-Criteria Plan Audit (`agents/reviewer.py`)**:
   - *System Instruction*: *"Evaluate the combined preparation plan strictly against these 3 criteria: 1. Covers the student's stated goal and expected outcome. 2. Contains concrete, actionable tasks with clear execution details. 3. Includes valid `[Source: ...]` references matching the Researcher's verified sources. If any criterion is weak or missing, return `status='NEEDS_REVISION'` with specific `actionable_fixes`."* (Appends strict first-pass audit directive when `force_initial_critique=True` and `revision_round == 0`.)

---

## 7. Testing Performed

All checks were executed inside the Windows Python 3.13 virtual environment (`.\venv\Scripts\python.exe`):

| Test Case / Check | Scenario | Observed Result |
|---|---|---|
| **Syntax & Import Compilation** | `py_compile` across all 9 Python modules | Passed cleanly (exit code 0). |
| **Database Initialization & Seeding** | `.\venv\Scripts\python.exe seed_data.py --reset` | Created `campus_companion.db` with 4 tables populated (`projects`: 3, `agent_tasks`: 9, `agent_messages`: 27, `project_results`: 3). |
| **Strict Input Validation** | `_validate_inputs("   ", "", "Topic", "  ")` | Returned 3 distinct field validation error messages blocking blank/whitespace submission. |
| **Model Fallback Verification** | Primary `gemini-4-neon` from `.env` on Free Tier | `gemini-4-neon` returned HTTP 429 (`limit: 0` on Free Tier); `gemini-3.8-flash` timed out after 10s; client automatically fell back to `gemini-4-hydrogen` cleanly. |
| **Live Test Case 1 (Successful Run)** | *Smart India Hackathon 2026* (`24-Hour Hackathon MVP Architecture, Timeboxing & Pitch Strategy`) | `COMPLETED` in `4/6` steps (`0` revisions, `50.14s`), cited `[Source: hackathon_guide.md]`, Reviewer `APPROVED` Round 1. |
| **Live Test Case 2 (Missing Research Info)** | *Department Technical Seminar 2026* (`Post-Quantum Lattice Cryptography`) | Halted cleanly at `2/6` steps (`13.95s`) with status `MISSING_RESEARCH_INFO`, `sources=[]`, zero fabricated citations. |
| **Live Test Case 3 (Reviewer Revision Loop)** | *Final Year Engineering Project Demonstration* (`Smart Grid IoT Monitoring`, `force_initial_critique=True`) | Round 1 Reviewer returned `NEEDS_REVISION`; Orchestrator ran Revision Loop 1; Round 2 Reviewer returned `APPROVED`; finished `COMPLETED` in `6/6` steps (`1` revision loop). |
| **Git Hygiene & Server Launch** | `git status` + `streamlit run app.py --server.headless true` | Confirmed `.env` and `venv/` are ignored by `.gitignore`; verified Streamlit responds on `http://localhost:8501`. |

---

## 8. Limitations & Improvements

### Current Limitations
- **Lexical Keyword Matching**: The local `knowledge_base/` search uses tokenized keyword matching rather than semantic vector embeddings, so synonyms or paraphrased domain topics without exact token overlap may miss relevant passages.
- **Static Local Corpus**: `knowledge_base/` contains three static Markdown guides unless supplemented via the UI's *Additional Approved Notes* field or new `.md` files on disk.
- **Sequential Synchronous Execution**: Each agent step runs synchronously inside Streamlit's request lifecycle, resulting in ~15–60 seconds wait time depending on revision loops and model latency.

### Future Improvements
- Add hybrid vector/BM25 retrieval (`gemini-embedding-001` / `gemini-embedding-2`) over uploaded PDFs and slides.
- Support asynchronous execution or streaming step deltas (`stream=True`) in the Streamlit UI for token-by-token live output.
- Allow uploading `.md` / `.pdf` guides directly in Tab 3 to expand `knowledge_base/` dynamically from the browser.

---

## 9. Learning Outcomes

- **Stateful Multi-Agent Orchestration**: Designed clean separation of concerns between `Planner`, `Researcher`, `Reviewer`, and a deterministic `Orchestrator` enforcing `MAX_STEPS` and `MAX_REVISIONS` safety caps.
- **Grounded RAG Discipline & Safe Failure**: Implemented explicit `MISSING_RESEARCH_INFO` halting logic and source whitelisting so agents never fabricate citations when domain evidence is missing.
- **Structured LLM Outputs with Google GenAI**: Used `google-genai` Interactions API (`client.interactions.create`) paired with Pydantic schemas (`model_json_schema()` + `model_validate_json()`) and resilient model failover.
- **Full-Stack Persistence & Auditability**: Persisted tasks, inter-agent messages, and final artifacts in SQLite using parameterized SQL and exposed transparent execution traces in Streamlit.
