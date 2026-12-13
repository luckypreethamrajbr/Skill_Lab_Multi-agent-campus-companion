"""Orchestrator & shared state manager coordinating Planner -> Researcher -> Reviewer."""

from __future__ import annotations

from typing import Any, Callable

import database
from agents.planner import PlannerAgent
from agents.researcher import ResearcherAgent
from agents.reviewer import ReviewerAgent

MAX_STEPS = 6
MAX_REVISIONS = 2

ProgressCallback = Callable[[str, str], None]


class CampusOrchestrator:
    """Sequentially orchestrates Planner, Researcher, and Reviewer with shared state and step guards."""

    name = "Orchestrator"

    def __init__(self) -> None:
        self.planner = PlannerAgent()
        self.researcher = ResearcherAgent()
        self.reviewer = ReviewerAgent()

    def run_project(
        self,
        *,
        student_name: str,
        event_name: str,
        topic: str,
        expected_outcome: str,
        additional_notes: str = "",
        force_initial_critique: bool = False,
        progress_callback: ProgressCallback | None = None,
    ) -> dict[str, Any]:
        """Execute the full multi-agent workflow and persist all traces to SQLite."""
        database.init_db()

        project_id = database.create_project(
            student_name=student_name.strip(),
            event_name=event_name.strip(),
            topic=topic.strip(),
            expected_outcome=expected_outcome.strip(),
            status="IN_PROGRESS",
        )

        state: dict[str, Any] = {
            "project_id": project_id,
            "student_name": student_name.strip(),
            "event_name": event_name.strip(),
            "topic": topic.strip(),
            "expected_outcome": expected_outcome.strip(),
            "additional_notes": additional_notes.strip(),
            "force_initial_critique": force_initial_critique,
            "step_count": 0,
            "revision_count": 0,
            "tasks": [],
            "research_result": {},
            "combined_plan": "",
            "review_history": [],
            "final_status": "IN_PROGRESS",
            "models_used": [],
            "model_notes": [],
        }

        def notify(stage: str, message: str) -> None:
            if progress_callback:
                progress_callback(stage, message)

        def record_message(from_agent: str, to_agent: str, content: str) -> None:
            database.log_agent_message(
                project_id=project_id,
                from_agent=from_agent,
                to_agent=to_agent,
                message_content=content,
            )

        def next_step(step_label: str) -> bool:
            if state["step_count"] >= MAX_STEPS:
                record_message(
                    "Orchestrator",
                    "System",
                    f"Halting before '{step_label}': MAX_STEPS ({MAX_STEPS}) reached.",
                )
                return False
            state["step_count"] += 1
            return True

        try:
            # ------------------------------------------------------------------
            # STEP 1: Planner breaks down student goal into structured tasks
            # ------------------------------------------------------------------
            if not next_step("Planner Task Breakdown"):
                return self._finalize_max_steps(state, record_message)

            notify("Step 1 — Planner Agent", "Breaking event goal into Research, Preparation, and Review tasks...")
            record_message(
                "Orchestrator",
                "Planner",
                (
                    f"Analyze student '{state['student_name']}' goal for '{state['event_name']}' "
                    f"(Topic: '{state['topic']}'). Break down into Research, Preparation, and Review tasks "
                    f"targeting outcome: '{state['expected_outcome']}'."
                ),
            )

            plan_res = self.planner.create_task_breakdown(
                project_id=project_id,
                student_name=state["student_name"],
                event_name=state["event_name"],
                topic=state["topic"],
                expected_outcome=state["expected_outcome"],
                additional_notes=state["additional_notes"],
            )
            state["tasks"] = plan_res["tasks"]
            state["models_used"].append(plan_res["model_used"])
            state["model_notes"].extend(plan_res.get("model_notes", []))

            task_summary = "; ".join(f"[{t['category']}] {t['task_description']}" for t in state["tasks"])
            record_message(
                "Planner",
                "Orchestrator",
                (
                    f"Generated {len(state['tasks'])} tasks (model: {plan_res['model_used']}). "
                    f"Goal summary: {plan_res['goal_summary']} | Tasks: {task_summary}"
                ),
            )

            # ------------------------------------------------------------------
            # STEP 2: Researcher searches knowledge_base/ & optional notes
            # ------------------------------------------------------------------
            if not next_step("Researcher Evidence Retrieval"):
                return self._finalize_max_steps(state, record_message)

            notify("Step 2 — Researcher Agent", "Searching local knowledge_base/ and verifying source coverage...")
            for t in state["tasks"]:
                if t["agent_name"] == "Researcher":
                    database.update_agent_task(t["task_id"], "IN_PROGRESS")

            record_message(
                "Orchestrator",
                "Researcher",
                (
                    f"Search all .md files in knowledge_base/ (plus additional approved notes if supplied) "
                    f"for '{state['topic']}' in '{state['event_name']}'. Cite [Source: filename] or flag MISSING_RESEARCH_INFO."
                ),
            )

            research_res = self.researcher.research(
                event_name=state["event_name"],
                topic=state["topic"],
                expected_outcome=state["expected_outcome"],
                additional_notes=state["additional_notes"],
            )
            state["research_result"] = research_res
            state["models_used"].append(research_res["model_used"])
            state["model_notes"].extend(research_res.get("model_notes", []))

            if research_res["status"] == "MISSING_RESEARCH_INFO":
                missing_msg = research_res["missing_topics_explanation"]
                for t in state["tasks"]:
                    if t["agent_name"] == "Researcher":
                        database.update_agent_task(
                            t["task_id"],
                            "MISSING_RESEARCH_INFO",
                            output=research_res["formatted_notes"],
                        )
                    elif t["agent_name"] == "Reviewer":
                        database.update_agent_task(
                            t["task_id"],
                            "SKIPPED",
                            output="Skipped because Researcher flagged MISSING_RESEARCH_INFO.",
                        )

                record_message(
                    "Researcher",
                    "Orchestrator",
                    f"MISSING_RESEARCH_INFO flagged. Reason: {missing_msg}",
                )
                record_message(
                    "Orchestrator",
                    "System",
                    (
                        f"Workflow stopped cleanly at Step {state['step_count']}/{MAX_STEPS}: "
                        "Knowledge base lacks coverage for this topic. Refusing to hallucinate ungrounded plans."
                    ),
                )

                halted_plan = (
                    f"## Preparation Halted: Missing Grounded Research Information\n\n"
                    f"**Status:** `MISSING_RESEARCH_INFO`\n\n"
                    f"**Requested Topic:** {state['topic']} ({state['event_name']})\n\n"
                    f"**Diagnostic Details:** {missing_msg}\n\n"
                    f"**Available Local Guides Checked:** "
                    f"{', '.join(research_res['search_diagnostics'].get('available_files', []))}\n\n"
                    f"**How to Resolve:** Add a Markdown guide covering `{state['topic']}` inside `knowledge_base/` "
                    f"or paste verified reference material in **Additional Approved Notes** and re-run."
                )
                halted_feedback = (
                    "Review skipped (`MISSING_RESEARCH_INFO`): Orchestrator halted execution before plan synthesis "
                    "to prevent unsupported or fabricated technical citations."
                )

                database.update_project_status(project_id, "MISSING_RESEARCH_INFO")
                database.save_project_result(
                    project_id=project_id,
                    final_plan=halted_plan,
                    reviewer_feedback=halted_feedback,
                )
                state["combined_plan"] = halted_plan
                state["final_status"] = "MISSING_RESEARCH_INFO"
                notify("Halted cleanly (Missing Research Info)", missing_msg)
                return state

            # Research succeeded!
            for t in state["tasks"]:
                if t["agent_name"] == "Researcher":
                    database.update_agent_task(
                        t["task_id"],
                        "COMPLETED",
                        output=research_res["formatted_notes"],
                    )

            record_message(
                "Researcher",
                "Orchestrator",
                (
                    f"Research complete (model: {research_res['model_used']}). "
                    f"Verified sources: {research_res['sources_cited']}. "
                    f"Summary: {research_res['summary']}"
                ),
            )

            # ------------------------------------------------------------------
            # STEP 3: Planner synthesizes Combined Preparation Plan
            # ------------------------------------------------------------------
            if not next_step("Planner Combined Plan Synthesis"):
                return self._finalize_max_steps(state, record_message)

            notify("Step 3 — Plan Synthesis", "Combining task breakdown with cited research findings...")
            record_message(
                "Orchestrator",
                "Planner",
                (
                    f"Synthesize initial Combined Preparation Plan integrating all tasks with "
                    f"Researcher's verified sources {research_res['sources_cited']}."
                ),
            )

            synth_res = self.planner.synthesize_plan(
                student_name=state["student_name"],
                event_name=state["event_name"],
                topic=state["topic"],
                expected_outcome=state["expected_outcome"],
                tasks=state["tasks"],
                research_notes=research_res["formatted_notes"],
                sources_cited=research_res["sources_cited"],
                revision_round=0,
            )
            state["combined_plan"] = synth_res["final_plan"]
            state["models_used"].append(synth_res["model_used"])
            state["model_notes"].extend(synth_res.get("model_notes", []))

            for t in state["tasks"]:
                if t["agent_name"] == "Planner":
                    database.update_agent_task(
                        t["task_id"],
                        "COMPLETED",
                        output=f"Draft plan synthesized: {synth_res['executive_summary']}",
                    )

            record_message(
                "Planner",
                "Orchestrator",
                f"Initial Combined Preparation Plan ready (model: {synth_res['model_used']}). Summary: {synth_res['executive_summary']}",
            )

            # ------------------------------------------------------------------
            # STEP 4+: Reviewer Evaluation + Bounded Revision Loop
            # ------------------------------------------------------------------
            while True:
                if not next_step(f"Reviewer Audit (Round {state['revision_count'] + 1})"):
                    return self._finalize_max_steps(state, record_message)

                round_num = state["revision_count"] + 1
                notify(
                    f"Step {state['step_count']} — Reviewer Agent (Round {round_num})",
                    "Auditing goal coverage, concrete tasks, and valid [Source: ...] citations...",
                )

                for t in state["tasks"]:
                    if t["agent_name"] == "Reviewer":
                        database.update_agent_task(t["task_id"], "IN_PROGRESS")

                record_message(
                    "Orchestrator",
                    "Reviewer",
                    (
                        f"Evaluate Combined Preparation Plan (Round {round_num}, "
                        f"force_initial_critique={state['force_initial_critique'] and state['revision_count'] == 0}). "
                        f"Verify goal coverage, concrete tasks, and [Source: ...] citations from {research_res['sources_cited']}."
                    ),
                )

                review_res = self.reviewer.review(
                    student_name=state["student_name"],
                    event_name=state["event_name"],
                    topic=state["topic"],
                    expected_outcome=state["expected_outcome"],
                    combined_plan=state["combined_plan"],
                    expected_sources=research_res["sources_cited"],
                    force_initial_critique=state["force_initial_critique"],
                    revision_round=state["revision_count"],
                )
                state["review_history"].append(review_res)
                state["models_used"].append(review_res["model_used"])
                state["model_notes"].extend(review_res.get("model_notes", []))

                if review_res["status"] == "APPROVED":
                    for t in state["tasks"]:
                        if t["agent_name"] == "Reviewer":
                            database.update_agent_task(
                                t["task_id"],
                                "COMPLETED",
                                output=review_res["formatted_feedback"],
                            )

                    record_message(
                        "Reviewer",
                        "Orchestrator",
                        f"APPROVED on Round {round_num} (model: {review_res['model_used']}). {review_res['feedback_summary']}",
                    )
                    record_message(
                        "Orchestrator",
                        "System",
                        f"Workflow completed cleanly in {state['step_count']}/{MAX_STEPS} steps ({state['revision_count']} revision loops).",
                    )

                    database.update_project_status(project_id, "COMPLETED")
                    database.save_project_result(
                        project_id=project_id,
                        final_plan=state["combined_plan"],
                        reviewer_feedback=review_res["formatted_feedback"],
                    )
                    state["final_status"] = "COMPLETED"
                    notify("Completed", "Reviewer approved the final preparation plan.")
                    return state

                # Reviewer returned NEEDS_REVISION
                for t in state["tasks"]:
                    if t["agent_name"] == "Reviewer":
                        database.update_agent_task(
                            t["task_id"],
                            "NEEDS_REVISION",
                            output=review_res["formatted_feedback"],
                        )

                record_message(
                    "Reviewer",
                    "Orchestrator",
                    (
                        f"NEEDS_REVISION on Round {round_num} (model: {review_res['model_used']}). "
                        f"Actionable fixes: {review_res['actionable_fixes']}"
                    ),
                )

                if state["revision_count"] >= MAX_REVISIONS:
                    record_message(
                        "Orchestrator",
                        "System",
                        f"Stopping cleanly: MAX_REVISIONS ({MAX_REVISIONS}) reached without approval.",
                    )
                    return self._finalize_limit_reached(
                        state,
                        status_label="MAX_REVISIONS_EXCEEDED",
                        reason=f"Maximum revision limit ({MAX_REVISIONS}) exceeded.",
                    )

                # Execute revision step
                if not next_step(f"Planner Revision {state['revision_count'] + 1}"):
                    return self._finalize_max_steps(state, record_message)

                state["revision_count"] += 1
                notify(
                    f"Step {state['step_count']} — Revision Loop {state['revision_count']}",
                    "Refining preparation plan based on Reviewer's actionable fixes...",
                )

                record_message(
                    "Orchestrator",
                    "Planner",
                    (
                        f"Revision Loop {state['revision_count']}/{MAX_REVISIONS}: "
                        f"Address all Reviewer fixes: {review_res['actionable_fixes']}"
                    ),
                )

                revised_res = self.planner.synthesize_plan(
                    student_name=state["student_name"],
                    event_name=state["event_name"],
                    topic=state["topic"],
                    expected_outcome=state["expected_outcome"],
                    tasks=state["tasks"],
                    research_notes=research_res["formatted_notes"],
                    sources_cited=research_res["sources_cited"],
                    reviewer_feedback=review_res["formatted_feedback"],
                    previous_plan=state["combined_plan"],
                    revision_round=state["revision_count"],
                )
                state["combined_plan"] = revised_res["final_plan"]
                state["models_used"].append(revised_res["model_used"])
                state["model_notes"].extend(revised_res.get("model_notes", []))

                for t in state["tasks"]:
                    if t["agent_name"] == "Planner":
                        database.update_agent_task(
                            t["task_id"],
                            "COMPLETED",
                            output=f"Revised plan (Round {state['revision_count']}): {revised_res['revision_notes']}",
                        )

                record_message(
                    "Planner",
                    "Orchestrator",
                    (
                        f"Submitted revised plan for Round {state['revision_count'] + 1} review "
                        f"(model: {revised_res['model_used']}). Changes: {revised_res['revision_notes']}"
                    ),
                )

        except Exception as exc:
            error_msg = f"{type(exc).__name__}: {exc}"
            record_message("Orchestrator", "System", f"Execution failed cleanly with error: {error_msg}")
            database.update_project_status(project_id, "FAILED")
            database.save_project_result(
                project_id=project_id,
                final_plan=state.get("combined_plan") or f"Execution failed before completion: {error_msg}",
                reviewer_feedback=f"Error encountered during orchestration: {error_msg}",
            )
            state["final_status"] = "FAILED"
            state["error"] = error_msg
            notify("Failed", error_msg)
            return state

    def _finalize_max_steps(
        self,
        state: dict[str, Any],
        record_message: Callable[[str, str, str], None],
    ) -> dict[str, Any]:
        return self._finalize_limit_reached(
            state,
            status_label="MAX_STEPS_EXCEEDED",
            reason=f"Execution stopped cleanly after reaching MAX_STEPS ({MAX_STEPS}).",
        )

    def _finalize_limit_reached(
        self,
        state: dict[str, Any],
        *,
        status_label: str,
        reason: str,
    ) -> dict[str, Any]:
        project_id = state["project_id"]
        last_feedback = (
            state["review_history"][-1]["formatted_feedback"]
            if state["review_history"]
            else "No review completed before step cap."
        )
        database.update_project_status(project_id, status_label)
        database.save_project_result(
            project_id=project_id,
            final_plan=state.get("combined_plan") or f"Stopped early: {reason}",
            reviewer_feedback=f"{reason}\n\n{last_feedback}",
        )
        state["final_status"] = status_label
        return state
