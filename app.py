"""Streamlit web application for Multi-Agent Campus Companion."""

from __future__ import annotations

from typing import Any

import pandas as pd
import streamlit as st

import database
import llm_client
from agents.researcher import list_knowledge_base_files
from orchestrator import CampusOrchestrator, MAX_REVISIONS, MAX_STEPS
from seed_data import seed_sample_data

# Ensure DB exists and has initial seeded projects on first launch.
database.init_db()
seed_sample_data(reset=False)

st.set_page_config(
    page_title="Multi-Agent Campus Companion",
    page_icon="🎓",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    """
    <style>
    .block-container {padding-top: 2.2rem; max-width: 1200px;}
    div[data-testid="stMetric"] {background: rgba(127,127,127,0.08); border-radius: 12px; padding: 12px 16px;}
    div[data-testid="stExpander"] {border-radius: 12px;}
    .stTabs [data-baseweb="tab-list"] {gap: 6px;}
    .stTabs [data-baseweb="tab"] {padding: 8px 14px; border-radius: 8px 8px 0 0;}
    .mode-pill {display:inline-block; padding:4px 12px; border-radius:999px; font-size:0.85rem; font-weight:600;}
    .mode-live {background: rgba(42,138,120,0.15); color:#2A8A78;}
    .mode-mock {background: rgba(227,155,45,0.18); color:#B87512;}
    </style>
    """,
    unsafe_allow_html=True,
)

TEST_PRESETS: dict[str, dict[str, Any]] = {
    "tc1": {
        "button_label": "Test Case 1: Successful Run (Hackathon)",
        "help": "Smart India Hackathon 2026 — covered in hackathon_guide.md, passes cleanly.",
        "student_name": "Aarav Sharma",
        "event_name": "Smart India Hackathon 2026",
        "topic": "24-Hour Hackathon MVP Architecture, Timeboxing & Pitch Strategy",
        "expected_outcome": (
            "A complete 24-hour execution timeline, 3-layer MVP architecture plan, "
            "7-slide pitch deck outline, and live demo rehearsal checklist."
        ),
        "additional_notes": "",
        "force_initial_critique": False,
    },
    "tc2": {
        "button_label": "Test Case 2: Missing Research Info",
        "help": "Technical Seminar on Post-Quantum Lattice Cryptography — absent from knowledge_base/.",
        "student_name": "Priya Nair",
        "event_name": "Department Technical Seminar 2026",
        "topic": "Post-Quantum Lattice Cryptography",
        "expected_outcome": (
            "A 15-slide technical seminar deck, 200-word IEEE abstract, "
            "comparative paper matrix, and Q&A preparation notes."
        ),
        "additional_notes": "",
        "force_initial_critique": False,
    },
    "tc3": {
        "button_label": "Test Case 3: Reviewer Requests Improvement",
        "help": "Project Demonstration on Smart Grid IoT Monitoring — triggers Reviewer revision loop.",
        "student_name": "Rohan Kulkarni",
        "event_name": "Final Year Engineering Project Demonstration",
        "topic": "Smart Grid IoT Monitoring",
        "expected_outcome": (
            "A live project demonstration script with 3-tier hardware/software fallback plan, "
            "system architecture walkthrough, rubric alignment, and sensor edge-case tests."
        ),
        "additional_notes": "",
        "force_initial_critique": True,
    },
}


def _init_session_defaults() -> None:
    defaults = {
        "input_student_name": "",
        "input_event_name": "",
        "input_topic": "",
        "input_expected_outcome": "",
        "input_additional_notes": "",
        "input_force_critique": False,
        "selected_project_id": None,
        "last_run_result": None,
    }
    for key, val in defaults.items():
        if key not in st.session_state:
            st.session_state[key] = val


def _apply_preset_to_session(preset: dict[str, Any]) -> None:
    st.session_state["input_student_name"] = preset["student_name"]
    st.session_state["input_event_name"] = preset["event_name"]
    st.session_state["input_topic"] = preset["topic"]
    st.session_state["input_expected_outcome"] = preset["expected_outcome"]
    st.session_state["input_additional_notes"] = preset["additional_notes"]
    st.session_state["input_force_critique"] = preset["force_initial_critique"]


def _status_badge(status: str) -> str:
    badges = {
        "COMPLETED": "🟢 COMPLETED",
        "MISSING_RESEARCH_INFO": "🟡 MISSING_RESEARCH_INFO",
        "NEEDS_REVISION": "🟠 NEEDS_REVISION",
        "MAX_STEPS_EXCEEDED": "🔴 MAX_STEPS_EXCEEDED",
        "MAX_REVISIONS_EXCEEDED": "🔴 MAX_REVISIONS_EXCEEDED",
        "FAILED": "🔴 FAILED",
        "IN_PROGRESS": "🔵 IN_PROGRESS",
        "SKIPPED": "⚪ SKIPPED",
        "PENDING": "⚪ PENDING",
    }
    return badges.get(status, status)


def _validate_inputs(
    student_name: str,
    event_name: str,
    topic: str,
    expected_outcome: str,
) -> list[str]:
    errors: list[str] = []
    if not student_name or not student_name.strip():
        errors.append("Student Name is required and cannot be blank or whitespace.")
    if not event_name or not event_name.strip():
        errors.append("Event Name is required and cannot be blank or whitespace.")
    if not topic or not topic.strip():
        errors.append("Topic is required and cannot be blank or whitespace.")
    if not expected_outcome or not expected_outcome.strip():
        errors.append("Expected Outcome is required and cannot be blank or whitespace.")
    return errors


def _execute_workflow(
    *,
    student_name: str,
    event_name: str,
    topic: str,
    expected_outcome: str,
    additional_notes: str,
    force_initial_critique: bool,
) -> dict[str, Any]:
    orchestrator = CampusOrchestrator()

    with st.status("Running Multi-Agent Campus Companion...", expanded=True) as status_box:
        st.write(
            f"**Orchestrator** initialized for **{student_name.strip()}** — "
            f"*{event_name.strip()}* (`{topic.strip()}`)"
        )

        def on_progress(stage: str, detail: str) -> None:
            status_box.update(label=f"Executing: {stage}", state="running")
            st.write(f"- **{stage}:** {detail}")

        result = orchestrator.run_project(
            student_name=student_name,
            event_name=event_name,
            topic=topic,
            expected_outcome=expected_outcome,
            additional_notes=additional_notes,
            force_initial_critique=force_initial_critique,
            progress_callback=on_progress,
        )

        final_status = result.get("final_status", "FAILED")
        if final_status == "COMPLETED":
            status_box.update(
                label=(
                    f"Completed Project #{result['project_id']} in "
                    f"{result['step_count']}/{MAX_STEPS} steps "
                    f"({result['revision_count']} revision loops)"
                ),
                state="complete",
                expanded=True,
            )
        elif final_status == "MISSING_RESEARCH_INFO":
            status_box.update(
                label=f"Stopped cleanly (Project #{result['project_id']}): MISSING_RESEARCH_INFO",
                state="complete",
                expanded=True,
            )
        else:
            status_box.update(
                label=f"Finished with status {final_status} (Project #{result['project_id']})",
                state="error",
                expanded=True,
            )

    st.session_state["selected_project_id"] = result["project_id"]
    st.session_state["last_run_result"] = result
    return result


def _render_sidebar_static() -> None:
    st.sidebar.title("🎓 Campus Companion")
    st.sidebar.caption("Multi-Agent Event & Research Preparation Assistant")

    st.sidebar.subheader("Architecture")
    st.sidebar.markdown(
        """
        1. **Orchestrator** (`MAX_STEPS = 6`, `MAX_REVISIONS = 2`)
        2. **Planner Agent** — Research, Preparation & Review task decomposition
        3. **Researcher Agent** — Grounded `knowledge_base/` search & `[Source: ...]` citations
        4. **Reviewer Agent** — 3-criteria audit & bounded revision feedback loop
        """
    )


def _render_sidebar_live() -> None:
    with st.sidebar:
        st.divider()
        st.subheader("AI Mode")
        mock_on = st.toggle(
            "Mock mode (offline, rule-based)",
            key="mock_mode_toggle",
            help="Runs the full workflow without calling Gemini. Responses are rule-based and labelled MOCK-MODE.",
        )
        llm_client.set_mock_mode(mock_on)
        st.caption(
            "If every Gemini model fails, the app also falls back to mock mode automatically, "
            "and the run is labelled MOCK-MODE."
        )
        st.subheader("Gemini Configuration")
        try:
            cfg = llm_client.get_configured_model_info()
            st.write(f"**API Key:** {'Configured' if cfg['api_key_configured'] else 'Missing (mock mode will be used)'}")
            st.write(f"**Primary Model:** `{cfg['primary_model']}`")
            st.write(
                f"**Active Model:** `{cfg['cached_working_model'] or 'Auto-resolve on run'}`"
            )
            st.caption("Fallback chain: " + " -> ".join(cfg["fallback_chain"]))
        except Exception as exc:
            st.error(f"Config error: {exc}")

        st.divider()
        st.subheader("Database Metrics")
        projects = database.get_all_projects()
        messages = database.get_all_messages()
        completed = sum(1 for p in projects if p["status"] == "COMPLETED")
        missing = sum(1 for p in projects if p["status"] == "MISSING_RESEARCH_INFO")

        c1, c2 = st.columns(2)
        c1.metric("Projects", len(projects))
        c2.metric("Completed", completed)
        c3, c4 = st.columns(2)
        c3.metric("Missing Info", missing)
        c4.metric("Messages", len(messages))


def _render_tab_create() -> None:
    st.header("Create & Run Project")
    st.write(
        "Submit a campus event goal below, or launch one of the three verification presets "
        "to test a complete preparation run, missing-research safety, or the Reviewer revision loop."
    )

    st.subheader("One-Click Test Presets")
    p_cols = st.columns(3)
    preset_triggered: dict[str, Any] | None = None

    for idx, key in enumerate(["tc1", "tc2", "tc3"]):
        preset = TEST_PRESETS[key]
        with p_cols[idx]:
            if st.button(
                preset["button_label"],
                key=f"preset_btn_{key}",
                help=preset["help"],
                width="stretch",
                type="primary" if key == "tc1" else "secondary",
            ):
                _apply_preset_to_session(preset)
                preset_triggered = preset

    st.divider()

    with st.form("create_project_form", clear_on_submit=False):
        col_left, col_right = st.columns(2)
        with col_left:
            student_name = st.text_input(
                "Student Name *",
                key="input_student_name",
                placeholder="e.g., Aarav Sharma",
            )
            topic = st.text_input(
                "Topic *",
                key="input_topic",
                placeholder="e.g., 24-Hour Hackathon MVP Architecture & Pitch Strategy",
            )
        with col_right:
            event_name = st.text_input(
                "Event Name *",
                key="input_event_name",
                placeholder="e.g., Smart India Hackathon 2026",
            )
            force_critique = st.checkbox(
                "Force initial Reviewer critique (demonstrate revision loop)",
                key="input_force_critique",
                help="When enabled, Round 1 Reviewer returns NEEDS_REVISION so the Orchestrator executes a refinement cycle.",
            )

        expected_outcome = st.text_area(
            "Expected Outcome *",
            key="input_expected_outcome",
            height=90,
            placeholder="Describe the concrete deliverables you need (timeline, slide deck, demo script, rubric checklist, etc.)",
        )
        additional_notes = st.text_area(
            "Additional Approved Notes (Optional)",
            key="input_additional_notes",
            height=90,
            placeholder="Optional approved reference notes or syllabus guidelines to supplement knowledge_base/",
        )

        submitted = st.form_submit_button("Run Multi-Agent Pipeline", type="primary")

    run_payload: dict[str, Any] | None = None
    if preset_triggered is not None:
        run_payload = {
            "student_name": preset_triggered["student_name"],
            "event_name": preset_triggered["event_name"],
            "topic": preset_triggered["topic"],
            "expected_outcome": preset_triggered["expected_outcome"],
            "additional_notes": preset_triggered["additional_notes"],
            "force_initial_critique": preset_triggered["force_initial_critique"],
        }
    elif submitted:
        validation_errors = _validate_inputs(
            student_name, event_name, topic, expected_outcome
        )
        if validation_errors:
            for err in validation_errors:
                st.error(err)
        else:
            run_payload = {
                "student_name": student_name,
                "event_name": event_name,
                "topic": topic,
                "expected_outcome": expected_outcome,
                "additional_notes": additional_notes,
                "force_initial_critique": force_critique,
            }

    if run_payload is not None:
        result = _execute_workflow(**run_payload)
        status = result["final_status"]
        if status == "COMPLETED":
            st.success(
                f"Project #{result['project_id']} finished with status `{status}`! "
                f"Switch to the **Agent Results & Orchestrator Trace** tab to inspect the full artifacts and trace."
            )
        elif status == "MISSING_RESEARCH_INFO":
            st.warning(
                f"Project #{result['project_id']} stopped cleanly with `{status}` because no grounded "
                f"documentation matched `{result['topic']}`. Inspect details in **Agent Results & Orchestrator Trace**."
            )
        else:
            st.error(
                f"Project #{result['project_id']} ended with status `{status}`. "
                "Inspect the message trace in **Agent Results & Orchestrator Trace**."
            )

    if st.session_state.get("last_run_result"):
        last = st.session_state["last_run_result"]
        with st.expander(
            f"Latest Run Quick Summary — Project #{last['project_id']} ({last['final_status']})",
            expanded=True,
        ):
            m1, m2, m3 = st.columns(3)
            m1.metric("Status", _status_badge(last["final_status"]))
            m2.metric("Steps Executed", f"{last['step_count']} / {MAX_STEPS}")
            m3.metric("Revision Loops", f"{last['revision_count']} / {MAX_REVISIONS}")
            if last.get("models_used"):
                unique_models = ", ".join(dict.fromkeys(last["models_used"]))
                st.caption(f"Gemini model(s) used: `{unique_models}`")
            if last.get("model_notes"):
                for note in dict.fromkeys(last["model_notes"]):
                    if "Fallback active" in note:
                        st.info(note)
            st.markdown(last.get("combined_plan", ""))


def _render_tab_results() -> None:
    st.header("Agent Results & Orchestrator Trace")
    projects = database.get_all_projects()
    if not projects:
        st.info("No projects found in campus_companion.db. Run a project in Tab 1 first.")
        return

    project_map = {p["project_id"]: p for p in projects}
    project_ids = [p["project_id"] for p in projects]

    preferred_id = st.session_state.get("selected_project_id")
    default_index = project_ids.index(preferred_id) if preferred_id in project_ids else 0

    selected_id = st.selectbox(
        "Select Project",
        options=project_ids,
        index=default_index,
        format_func=lambda pid: (
            f"#{pid} — {project_map[pid]['event_name']} | "
            f"{project_map[pid]['topic']} ({project_map[pid]['status']})"
        ),
    )
    st.session_state["selected_project_id"] = selected_id

    project = project_map[selected_id]
    tasks = database.get_tasks_for_project(selected_id)
    messages = database.get_messages_for_project(selected_id)
    result = database.get_latest_result_for_project(selected_id)

    # Project overview header
    c1, c2, c3 = st.columns([2, 2, 1])
    with c1:
        st.markdown(f"**Student:** {project['student_name']}")
        st.markdown(f"**Event:** {project['event_name']}")
    with c2:
        st.markdown(f"**Topic:** {project['topic']}")
        st.markdown(f"**Expected Outcome:** {project['expected_outcome']}")
    with c3:
        st.markdown("**Project Status**")
        st.markdown(f"### {_status_badge(project['status'])}")

    st.divider()

    # 1. Planner Task Breakdown
    st.subheader("1. Planner Task Breakdown (`agent_tasks`)")
    if tasks:
        task_df = pd.DataFrame(tasks)[
            ["task_id", "agent_name", "task_description", "task_status", "output"]
        ]
        st.dataframe(task_df, width="stretch", hide_index=True)
    else:
        st.info("No tasks recorded for this project.")

    # 2. Researcher Notes with Sources & 3. Reviewer Feedback
    col_res, col_rev = st.columns(2)
    with col_res:
        st.subheader("2. Researcher Notes with Sources")
        researcher_tasks = [t for t in tasks if t["agent_name"] == "Researcher"]
        if researcher_tasks and any(t["output"] for t in researcher_tasks):
            for rt in researcher_tasks:
                st.caption(f"Task #{rt['task_id']} — Status: `{rt['task_status']}`")
                st.markdown(rt["output"])
        else:
            st.info("No Researcher output recorded yet.")

    with col_rev:
        st.subheader("3. Reviewer Feedback")
        if result and result.get("reviewer_feedback"):
            st.markdown(result["reviewer_feedback"])
        else:
            reviewer_tasks = [t for t in tasks if t["agent_name"] == "Reviewer"]
            if reviewer_tasks and any(t["output"] for t in reviewer_tasks):
                for rvt in reviewer_tasks:
                    st.markdown(rvt["output"])
            else:
                st.info("No Reviewer feedback recorded.")

    st.divider()

    # 4. Final Combined Plan
    st.subheader("4. Final Combined Plan (`project_results`)")
    if result and result.get("final_plan"):
        with st.container(border=True):
            st.markdown(result["final_plan"])
        st.download_button(
            label="Download Plan as Markdown",
            data=result["final_plan"],
            file_name=f"campus_companion_project_{selected_id}.md",
            mime="text/markdown",
        )
    else:
        st.info("No final result stored for this project yet.")

    st.divider()

    # 5. Chronological Orchestrator Inter-Agent Message Log
    st.subheader("5. Chronological Orchestrator Inter-Agent Message Log (`agent_messages`)")
    if messages:
        for msg in messages:
            with st.container(border=True):
                h_col1, h_col2 = st.columns([3, 1])
                h_col1.markdown(f"**`{msg['from_agent']}` ➔ `{msg['to_agent']}`**")
                h_col2.caption(f"{msg['created_at']} (#{msg['message_id']})")
                st.write(msg["message_content"])
    else:
        st.info("No agent messages logged for this project.")


def _render_tab_db_kb() -> None:
    st.header("Database & Knowledge Base Viewer")

    if st.button("Refresh Database Tables"):
        st.rerun()

    st.subheader("SQLite Tables (`campus_companion.db`)")
    table_loaders = [
        ("projects", database.get_all_projects),
        ("agent_tasks", database.get_all_tasks),
        ("agent_messages", database.get_all_messages),
        ("project_results", database.get_all_results),
    ]

    for table_name, loader in table_loaders:
        rows = loader()
        with st.expander(f"Table: `{table_name}` ({len(rows)} rows)", expanded=(table_name == "projects")):
            if rows:
                st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)
            else:
                st.info(f"Table `{table_name}` is currently empty.")

    st.divider()
    st.subheader("Local Knowledge Base (`knowledge_base/`)")
    kb_files = list_knowledge_base_files()
    if not kb_files:
        st.warning("No Markdown files found in `knowledge_base/`.")
        return

    file_names = [f["filename"] for f in kb_files]
    selected_file = st.selectbox("Inspect Knowledge Base Document", options=file_names)
    selected_doc = next(f for f in kb_files if f["filename"] == selected_file)

    st.caption(
        f"File: `{selected_doc['filename']}` | Size: {selected_doc['size_bytes']} bytes | "
        f"Path: `{selected_doc['path']}`"
    )
    with st.container(border=True):
        st.markdown(selected_doc["content"])


def main() -> None:
    _init_session_defaults()
    _render_sidebar_static()

    # Apply the sidebar toggle before any agent runs in this rerun.
    llm_client.set_mock_mode(bool(st.session_state.get("mock_mode_toggle", False)))
    cfg = llm_client.get_configured_model_info()
    is_mock = cfg["mock_mode"] or not cfg["api_key_configured"]

    st.title("🎓 Multi-Agent Campus Companion")
    mode_html = (
        '<span class="mode-pill mode-mock">MOCK MODE · rule-based responses, no LLM</span>'
        if is_mock
        else f'<span class="mode-pill mode-live">LIVE · Google Gemini ({cfg["primary_model"]} + fallbacks)</span>'
    )
    st.markdown(mode_html, unsafe_allow_html=True)
    st.caption(
        "Orchestrated Planner -> Researcher -> Reviewer architecture grounded in local "
        "campus guides, SQLite persistence, and Google Gemini."
    )

    tab1, tab2, tab3 = st.tabs(
        [
            "Create & Run Project",
            "Agent Results & Orchestrator Trace",
            "Database & Knowledge Base Viewer",
        ]
    )

    with tab1:
        _render_tab_create()
    with tab2:
        _render_tab_results()
    with tab3:
        _render_tab_db_kb()

    _render_sidebar_live()


if __name__ == "__main__":
    main()
