"""Database initializer and seed script for the 3 core Campus Companion test cases."""

from __future__ import annotations

import argparse
from pathlib import Path

import database


def seed_sample_data(*, reset: bool = False, db_path: Path | str = database.DB_PATH) -> dict[str, int]:
    """
    Initialize campus_companion.db and populate realistic sample records for the 3 test cases:
      1. Successful Run (Smart India Hackathon 2026)
      2. Missing Research Info (Post-Quantum Lattice Cryptography)
      3. Reviewer Requests Improvement & Revision Loop (Smart Grid IoT Monitoring)
    """
    database.init_db(db_path)

    if reset:
        database.reset_database(db_path)
    elif database.get_all_projects(db_path):
        # Avoid duplicating seed projects if the database already contains data.
        return {
            "projects": len(database.get_all_projects(db_path)),
            "tasks": len(database.get_all_tasks(db_path)),
            "messages": len(database.get_all_messages(db_path)),
            "results": len(database.get_all_results(db_path)),
            "seeded_now": 0,
        }

    # ------------------------------------------------------------------
    # Test Case 1: Successful Run (Hackathon Prep -> COMPLETED)
    # ------------------------------------------------------------------
    p1 = database.create_project(
        student_name="Aarav Sharma",
        event_name="Smart India Hackathon 2026",
        topic="24-Hour Hackathon MVP Architecture, Timeboxing & Pitch Strategy",
        expected_outcome=(
            "A complete 24-hour execution timeline, 3-layer MVP architecture plan, "
            "7-slide pitch deck outline, and live demo rehearsal checklist."
        ),
        status="COMPLETED",
        db_path=db_path,
    )

    t1_research_notes = (
        "**Research Summary:** Grounded hackathon execution relies on vertical-slice scoping, "
        "a clean 3-layer architecture, strict 24-hour timeboxing, and resilient live demo prep.\n\n"
        "**Verified Sources:** `[Source: hackathon_guide.md]`\n\n"
        "**Key Grounded Findings:**\n"
        "- Prioritize one end-to-end working vertical slice and define the 'Judge's 3-Minute Wow' before coding [Source: hackathon_guide.md].\n"
        "- Separate UI, Core Logic/AI Orchestration, and local SQLite persistence with try/except fallbacks for venue Wi-Fi [Source: hackathon_guide.md].\n"
        "- Follow the 24-hour split: Hours 0-2 scoping, 2-8 backend/DB, 8-14 UI integration, 14-18 feature freeze & demo presets, 18-21 deck + video backup, 21-24 rehearsals [Source: hackathon_guide.md].\n"
        "- Structure the pitch into 7 slides (Title/Hook, Problem, Solution, Architecture, Live Demo, Impact/Feasibility, Roadmap) [Source: hackathon_guide.md]."
    )

    t1_plan = (
        "### Smart India Hackathon 2026 — 24-Hour Execution & Pitch Plan\n\n"
        "#### 1. Vertical-Slice Scope & Architecture\n"
        "- Anchor on a single measurable campus pain point and defer out-of-scope features like SSO or multi-tenant billing [Source: hackathon_guide.md].\n"
        "- Implement a 3-layer stack (Streamlit UI -> Modular Orchestrator -> Pre-seeded SQLite DB) with exception-safe API fallbacks [Source: hackathon_guide.md].\n\n"
        "#### 2. Timeboxed 24-Hour Schedule\n"
        "- **Hours 0–2:** Problem statement validation, MoSCoW cutline, repo setup.\n"
        "- **Hours 2–8:** SQLite schema, seed script, and core AI/API pipeline [Source: hackathon_guide.md].\n"
        "- **Hours 8–14:** Connect Streamlit UI end-to-end and test live inputs.\n"
        "- **Hours 14–18:** Feature freeze, add one-click demo preset buttons, error handling, and trace visibility [Source: hackathon_guide.md].\n"
        "- **Hours 18–21:** Assemble 7-slide pitch deck and capture a 90-second backup screen recording [Source: hackathon_guide.md].\n"
        "- **Hours 21–24:** Run three timed 3-minute pitch + 2-minute Q&A rehearsals.\n\n"
        "#### 3. 7-Slide Pitch Deck & Stage Roles\n"
        "1. Title & Hook -> 2. Problem Statement -> 3. Proposed Solution -> 4. System Architecture -> "
        "5. Live Demo -> 6. Impact & Feasibility -> 7. Roadmap [Source: hackathon_guide.md].\n"
        "- Assign one driver for live UI presets, one narrator, and one architecture Q&A lead [Source: hackathon_guide.md]."
    )

    t1_feedback = (
        "**Review Round 1 Verdict:** `APPROVED`\n\n"
        "**3-Criteria Audit Checklist:**\n"
        "- Goal & Expected Outcome Coverage: PASS\n"
        "- Concrete & Actionable Tasks: PASS\n"
        "- Valid `[Source: ...]` Citations: PASS\n\n"
        "**Summary:** The preparation plan cleanly covers the 24-hour timeline, 3-layer MVP architecture, "
        "7-slide deck, and rehearsal checklist with valid `[Source: hackathon_guide.md]` citations."
    )

    database.create_agent_task(
        p1, "Researcher",
        "[Research] Search knowledge_base/ for 24-hour hackathon scoping, architecture, and pitch deck practices. (Deliverable: Cited research brief)",
        "COMPLETED", t1_research_notes, db_path=db_path,
    )
    database.create_agent_task(
        p1, "Planner",
        "[Preparation] Build a 24-hour timeboxed schedule, 3-layer MVP plan, and 7-slide pitch outline. (Deliverable: Actionable hackathon preparation plan)",
        "COMPLETED", "Draft plan synthesized and verified against expected outcome.", db_path=db_path,
    )
    database.create_agent_task(
        p1, "Reviewer",
        "[Review] Audit combined plan for goal coverage, concrete milestones, and valid [Source: hackathon_guide.md] citations. (Deliverable: Final review verdict)",
        "COMPLETED", t1_feedback, db_path=db_path,
    )

    for frm, to, msg, ts in [
        ("Orchestrator", "Planner", "Break down Smart India Hackathon 2026 prep into Research, Preparation, and Review tasks.", "2026-12-13 10:00:01"),
        ("Planner", "Orchestrator", "Generated 3 structured tasks across Research, Preparation, and Review.", "2026-12-13 10:00:04"),
        ("Orchestrator", "Researcher", "Search knowledge_base/ for hackathon MVP architecture, timeboxing, and pitch structure.", "2026-12-13 10:00:05"),
        ("Researcher", "Orchestrator", "Found matching guide [Source: hackathon_guide.md] and synthesized 4 grounded findings.", "2026-12-13 10:00:09"),
        ("Orchestrator", "Planner", "Synthesize Combined Preparation Plan using [Source: hackathon_guide.md].", "2026-12-13 10:00:10"),
        ("Planner", "Orchestrator", "Initial Combined Preparation Plan ready for review.", "2026-12-13 10:00:14"),
        ("Orchestrator", "Reviewer", "Evaluate Combined Preparation Plan against goal, actionability, and [Source: ...] criteria.", "2026-12-13 10:00:15"),
        ("Reviewer", "Orchestrator", "APPROVED on Round 1. All 3 criteria passed.", "2026-12-13 10:00:18"),
        ("Orchestrator", "System", "Workflow completed cleanly in 4/6 steps (0 revision loops).", "2026-12-13 10:00:19"),
    ]:
        database.log_agent_message(p1, frm, to, msg, created_at=ts, db_path=db_path)

    database.save_project_result(p1, t1_plan, t1_feedback, created_at="2026-12-13 10:00:19", db_path=db_path)

    # ------------------------------------------------------------------
    # Test Case 2: Missing Research Info (Post-Quantum Lattice Cryptography)
    # ------------------------------------------------------------------
    p2 = database.create_project(
        student_name="Priya Nair",
        event_name="Department Technical Seminar 2026",
        topic="Post-Quantum Lattice Cryptography",
        expected_outcome=(
            "A 15-slide technical seminar deck, 200-word IEEE abstract, "
            "comparative paper matrix, and Q&A preparation notes."
        ),
        status="MISSING_RESEARCH_INFO",
        db_path=db_path,
    )

    t2_missing_msg = (
        "MISSING_RESEARCH_INFO: Local knowledge_base/ documents "
        "(hackathon_guide.md, project_demo_guide.md, technical_seminar_guide.md) "
        "do not contain domain documentation covering 'Post-Quantum Lattice Cryptography' "
        "(lattice hardness assumptions such as LWE/RLWE, Kyber/ML-KEM, Dilithium/ML-DSA, or cryptographic benchmarks). "
        "While technical_seminar_guide.md covers generic slide formatting, the Researcher refused to fabricate "
        "cryptographic claims or citations."
    )

    t2_halted_plan = (
        "## Preparation Halted: Missing Grounded Research Information\n\n"
        "**Status:** `MISSING_RESEARCH_INFO`\n\n"
        "**Requested Topic:** Post-Quantum Lattice Cryptography (Department Technical Seminar 2026)\n\n"
        f"**Diagnostic Details:** {t2_missing_msg}\n\n"
        "**Available Local Guides Checked:** hackathon_guide.md, project_demo_guide.md, technical_seminar_guide.md\n\n"
        "**How to Resolve:** Add a Markdown guide covering `Post-Quantum Lattice Cryptography` inside `knowledge_base/` "
        "or paste verified reference material in **Additional Approved Notes** and re-run."
    )

    t2_feedback = (
        "Review skipped (`MISSING_RESEARCH_INFO`): Orchestrator halted execution before plan synthesis "
        "to prevent unsupported or fabricated technical citations."
    )

    database.create_agent_task(
        p2, "Researcher",
        "[Research] Search knowledge_base/ for peer-reviewed background on Post-Quantum Lattice Cryptography. (Deliverable: Grounded research notes)",
        "MISSING_RESEARCH_INFO", t2_missing_msg, db_path=db_path,
    )
    database.create_agent_task(
        p2, "Planner",
        "[Preparation] Draft seminar abstract, 15-slide outline, and comparison matrix once domain research is available. (Deliverable: Seminar plan)",
        "COMPLETED", "Task breakdown created; halted prior to synthesis due to missing domain sources.", db_path=db_path,
    )
    database.create_agent_task(
        p2, "Reviewer",
        "[Review] Verify technical seminar plan covers outcome and valid citations. (Deliverable: Review verdict)",
        "SKIPPED", "Skipped because Researcher flagged MISSING_RESEARCH_INFO.", db_path=db_path,
    )

    for frm, to, msg, ts in [
        ("Orchestrator", "Planner", "Break down Department Technical Seminar 2026 on 'Post-Quantum Lattice Cryptography'.", "2026-12-13 10:05:01"),
        ("Planner", "Orchestrator", "Generated 3 tasks across Research, Preparation, and Review.", "2026-12-13 10:05:04"),
        ("Orchestrator", "Researcher", "Search knowledge_base/ for domain references on 'Post-Quantum Lattice Cryptography'.", "2026-12-13 10:05:05"),
        ("Researcher", "Orchestrator", "MISSING_RESEARCH_INFO flagged: Zero KB files cover Post-Quantum Lattice Cryptography.", "2026-12-13 10:05:08"),
        ("Orchestrator", "System", "Workflow stopped cleanly at Step 2/6 due to MISSING_RESEARCH_INFO. Refusing to hallucinate sources.", "2026-12-13 10:05:09"),
    ]:
        database.log_agent_message(p2, frm, to, msg, created_at=ts, db_path=db_path)

    database.save_project_result(p2, t2_halted_plan, t2_feedback, created_at="2026-12-13 10:05:09", db_path=db_path)

    # ------------------------------------------------------------------
    # Test Case 3: Reviewer Requests Improvement (Smart Grid IoT Monitoring)
    # ------------------------------------------------------------------
    p3 = database.create_project(
        student_name="Rohan Kulkarni",
        event_name="Final Year Engineering Project Demonstration",
        topic="Smart Grid IoT Monitoring",
        expected_outcome=(
            "A live project demonstration script with 3-tier hardware/software fallback plan, "
            "system architecture walkthrough, rubric alignment, and sensor edge-case tests."
        ),
        status="COMPLETED",
        db_path=db_path,
    )

    t3_research_notes = (
        "**Research Summary:** Live engineering IoT demonstrations require a deterministic 3-tier fallback "
        "matrix, explicit sensor/disconnect edge-case verification, architecture traceability, and rubric mapping.\n\n"
        "**Verified Sources:** `[Source: project_demo_guide.md]`\n\n"
        "**Key Grounded Findings:**\n"
        "- Enforce a 3-tier fallback matrix: Tier 1 live hardware sensors, Tier 2 local CSV/WebSocket telemetry replay, Tier 3 1080p MP4 backup video [Source: project_demo_guide.md].\n"
        "- Label microcontroller pinouts/COM ports, bring spare USB/power hardware, and validate < 60s startup readiness [Source: project_demo_guide.md].\n"
        "- Expose live ingestion -> analytics -> SQLite storage -> dashboard logs and test invalid inputs, sensor disconnects, and load/voltage spikes [Source: project_demo_guide.md].\n"
        "- Map checkpoints directly to rubric weights: Relevance (15-20%), Design (20-25%), Implementation (30-35%), Testing (15-20%), Docs (10-15%) [Source: project_demo_guide.md]."
    )

    t3_revised_plan = (
        "### Smart Grid IoT Monitoring — Revised Live Demonstration Plan\n\n"
        "#### 1. 3-Tier Hardware & Telemetry Fallback Matrix (with Recovery SLAs)\n"
        "- **Tier 1 (Live Mode):** ESP32/sensor nodes streaming voltage/current over local MQTT/serial; verify `< 60s` cold-boot readiness and carry pre-flashed backup MCU + labeled COM/pinout sheet [Source: project_demo_guide.md].\n"
        "- **Tier 2 (Local Replay Mode):** One-click UI toggle replays recorded smart-grid CSV load/voltage bursts over local SQLite/WebSocket if Wi-Fi or sensor link drops (`< 5s` failover detection) [Source: project_demo_guide.md].\n"
        "- **Tier 3 (Offline Media Fallback):** Local 1080p MP4 screen capture and architecture/telemetry snapshots ready on disk [Source: project_demo_guide.md].\n\n"
        "#### 2. Edge-Case & Fault-Injection Verification Protocol\n"
        "- **Invalid/Empty Payload Test:** Reject missing/NaN sensor packets with visible validation errors without crashing [Source: project_demo_guide.md].\n"
        "- **Sensor Disconnect Simulation:** Unplug node during run, verify fault log entry + operator alert triggers within `5s` [Source: project_demo_guide.md].\n"
        "- **Over-Voltage / Load Spike Injection:** Trigger threshold alert (> 250V / > 15A) and verify real-time dashboard alert + SQLite persistence [Source: project_demo_guide.md].\n\n"
        "#### 3. 5-Minute Demo Script & Rubric Mapping\n"
        "- **0:00–0:45 (Relevance 15-20%):** Smart-grid outage & load monitoring goal [Source: project_demo_guide.md].\n"
        "- **0:45–1:45 (Design 20-25%):** Modular ingestion -> analytics -> SQLite -> dashboard diagram [Source: project_demo_guide.md].\n"
        "- **1:45–3:45 (Implementation 30-35%):** Live telemetry run + fault spike injection + DB trace inspection [Source: project_demo_guide.md].\n"
        "- **3:45–4:30 (Testing 15-20%):** Edge-case test results and Tier 2 failover verification [Source: project_demo_guide.md].\n"
        "- **4:30–5:00 (Docs & Q&A 10-15%):** Limitations, deployment roadmap, and README walkthrough [Source: project_demo_guide.md]."
    )

    t3_final_feedback = (
        "**Review Round 2 Verdict:** `APPROVED`\n\n"
        "**3-Criteria Audit Checklist:**\n"
        "- Goal & Expected Outcome Coverage: PASS\n"
        "- Concrete & Actionable Tasks: PASS\n"
        "- Valid `[Source: ...]` Citations: PASS\n\n"
        "**Summary:** Revision addressed all Round 1 audit fixes—adding `< 5s` disconnect failover SLAs, "
        "concrete voltage/current spike thresholds, explicit rubric percentage mappings, and inline "
        "`[Source: project_demo_guide.md]` citations."
    )

    database.create_agent_task(
        p3, "Researcher",
        "[Research] Search knowledge_base/ for IoT/hardware project demo fallbacks, edge-case testing, and rubric alignment. (Deliverable: Cited demo brief)",
        "COMPLETED", t3_research_notes, db_path=db_path,
    )
    database.create_agent_task(
        p3, "Planner",
        "[Preparation] Build Smart Grid IoT Monitoring 5-minute demo script, 3-tier fallback plan, and edge-case checklist. (Deliverable: Revised demo plan)",
        "COMPLETED", "Revised plan (Round 1): Added <5s disconnect SLA, spike thresholds, and rubric timings.", db_path=db_path,
    )
    database.create_agent_task(
        p3, "Reviewer",
        "[Review] Audit demonstration plan against outcome, actionable checks, and [Source: project_demo_guide.md] citations. (Deliverable: Final approval)",
        "COMPLETED", t3_final_feedback, db_path=db_path,
    )

    for frm, to, msg, ts in [
        ("Orchestrator", "Planner", "Break down Final Year Engineering Project Demonstration on 'Smart Grid IoT Monitoring'.", "2026-12-13 10:10:01"),
        ("Planner", "Orchestrator", "Generated 3 structured tasks across Research, Preparation, and Review.", "2026-12-13 10:10:04"),
        ("Orchestrator", "Researcher", "Search knowledge_base/ for project demonstration fallbacks, architecture, and edge-case testing.", "2026-12-13 10:10:05"),
        ("Researcher", "Orchestrator", "Found matching guide [Source: project_demo_guide.md] and synthesized 4 grounded findings.", "2026-12-13 10:10:09"),
        ("Orchestrator", "Planner", "Synthesize initial Combined Preparation Plan with [Source: project_demo_guide.md].", "2026-12-13 10:10:10"),
        ("Planner", "Orchestrator", "Initial Combined Preparation Plan ready for strict audit.", "2026-12-13 10:10:14"),
        ("Orchestrator", "Reviewer", "Evaluate Combined Preparation Plan (Round 1, force_initial_critique=True).", "2026-12-13 10:10:15"),
        ("Reviewer", "Orchestrator", "NEEDS_REVISION on Round 1. Fixes: Add quantitative fault-injection thresholds, <5s failover SLA, and rubric weight mapping.", "2026-12-13 10:10:18"),
        ("Orchestrator", "Planner", "Revision Loop 1/2: Incorporate all Reviewer fixes into the Smart Grid IoT Monitoring plan.", "2026-12-13 10:10:19"),
        ("Planner", "Orchestrator", "Submitted revised plan addressing SLA thresholds, spike tests, and rubric mapping.", "2026-12-13 10:10:23"),
        ("Orchestrator", "Reviewer", "Re-evaluate revised Combined Preparation Plan (Round 2).", "2026-12-13 10:10:24"),
        ("Reviewer", "Orchestrator", "APPROVED on Round 2. All 3 criteria passed.", "2026-12-13 10:10:27"),
        ("Orchestrator", "System", "Workflow completed cleanly in 6/6 steps (1 revision loop).", "2026-12-13 10:10:28"),
    ]:
        database.log_agent_message(p3, frm, to, msg, created_at=ts, db_path=db_path)

    database.save_project_result(p3, t3_revised_plan, t3_final_feedback, created_at="2026-12-13 10:10:28", db_path=db_path)

    return {
        "projects": len(database.get_all_projects(db_path)),
        "tasks": len(database.get_all_tasks(db_path)),
        "messages": len(database.get_all_messages(db_path)),
        "results": len(database.get_all_results(db_path)),
        "seeded_now": 3,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="Initialize and seed Campus Companion SQLite database.")
    parser.add_argument("--reset", action="store_true", help="Clear existing data before seeding.")
    args = parser.parse_args()
    summary = seed_sample_data(reset=args.reset)
    print(f"Database ready at {database.DB_PATH}: {summary}")


if __name__ == "__main__":
    main()
