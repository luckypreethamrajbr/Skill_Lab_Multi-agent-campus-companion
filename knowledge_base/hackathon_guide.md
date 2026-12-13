# 24-Hour & 36-Hour Hackathon Preparation Guide

## 1. Problem Scoping & Track Selection
- **Anchor to a Specific Problem Statement**: Before writing any code, define a one-sentence problem statement: *Who* experiences the pain point, *what* measurable bottleneck exists, and *why* existing alternatives fail.
- **Scope for a Working Vertical Slice**: In a 24-hour or 36-hour hackathon (such as Smart India Hackathon or university innovation sprints), prioritize one end-to-end user journey rather than ten half-finished screens.
- **Define the "Judge's 3-Minute Wow"**: Identify the single live interaction (e.g., uploading an input, triggering an intelligent workflow, and displaying a verifiable output) that proves core feasibility.
- **Explicitly List Out-of-Scope Items**: Defer enterprise SSO, multi-tenant billing, complex RBAC, and heavy DevOps pipelines unless directly required by the rubric.

## 2. MVP Architecture & Tech Stack Discipline
- **Choose Boring, Reliable Tech**: Use frameworks your team can debug in under 5 minutes (e.g., Streamlit/React + FastAPI/Node + SQLite/Postgres).
- **Clear 3-Layer Separation**:
  1. **UI / Presentation Layer**: Lightweight dashboard or web form with preloaded demo presets.
  2. **Core Logic / AI Orchestration Layer**: Modular Python/JS services with clear input/output schemas and deterministic error handling.
  3. **Data & Persistence Layer**: Local SQLite database or JSON store pre-seeded with realistic sample data so demos never start empty.
- **API & Network Resilience**: Always wrap external API calls (LLM APIs, third-party endpoints) in try/except blocks with graceful fallback responses or cached outputs in case venue Wi-Fi drops during judging.

## 3. Timeboxing Schedule (24-Hour & 36-Hour Templates)
### 24-Hour Hackathon Schedule
- **Hours 0–2**: Problem validation, feature cutline (MoSCoW: Must-have vs Won't-have), wireframe, and Git repo/environment setup.
- **Hours 2–8**: Build backend core logic, database schema, and data seed scripts. Integrate primary API or ML pipeline.
- **Hours 8–14**: Build frontend UI, connect end-to-end flow, and verify real inputs work from start to finish.
- **Hours 14–18**: Feature freeze! Fix bugs, add demo preset buttons, error handling, and logging/trace visibility.
- **Hours 18–21**: Build pitch deck, capture backup demo video, and test offline/venue network resilience.
- **Hours 21–24**: Rehearse 3-minute pitch + 2-minute Q&A at least 3 times with timer; freeze main branch.

### 36-Hour Hackathon Extensions
- Add a **Midpoint Integration Check (Hour 16)** to merge feature branches early and run end-to-end smoke tests.
- Dedicate **Hours 24–28** to polish: UI responsiveness, edge-case validation, metrics dashboard, and scalability narrative.

## 4. Pitch Deck Structure (7 Essential Slides)
1. **Title & Hook**: Team name, project title, and a crisp one-line value proposition.
2. **Problem Statement**: Quantified campus/industry pain point backed by realistic numbers or workflows.
3. **Proposed Solution**: High-level solution overview showing how your MVP resolves the bottleneck.
4. **System Architecture**: Clean block diagram (User -> Frontend -> Orchestrator/Backend -> Database/AI Model).
5. **Live Demo / Key Features**: Walk through the working prototype live (never rely purely on static screenshots unless Wi-Fi fails).
6. **Impact, Feasibility & Differentiation**: Why this works in real campus/industry deployment, cost, and what makes it unique.
7. **Roadmap & Future Scope**: Realistic next steps beyond the hackathon (pilot deployment, security hardening, scale).

## 5. Demo Rehearsal & Judging Strategy
- **Use One-Click Demo Presets**: Judges hate watching presenters type long paragraphs under pressure. Add preset buttons that populate and execute showcase scenarios immediately.
- **Prepare a Backup Screen Recording**: Record a 90-second HD walkthrough of the working app 2 hours before judging starts.
- **Assign Clear Stage Roles**: One teammate drives the laptop/demo, one delivers the narrative, and one handles deep technical architecture questions.
- **Anticipate Common Judge Questions**: Latency/cost per request, data privacy, edge-case failure behavior, and why an existing generic tool does not already solve it.
