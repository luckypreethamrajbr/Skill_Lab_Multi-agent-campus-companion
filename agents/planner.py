"""Planner Agent: decomposes student event goals into Research, Preparation, and Review tasks."""

from __future__ import annotations

import re
from typing import Any, Literal

from pydantic import BaseModel, Field

import database
import llm_client


class PlannedTaskItem(BaseModel):
    category: Literal["Research", "Preparation", "Review"] = Field(
        description="Task lifecycle phase: Research, Preparation, or Review."
    )
    agent_name: Literal["Researcher", "Planner", "Reviewer"] = Field(
        description="Owning agent: Researcher for Research, Planner for Preparation, Reviewer for Review."
    )
    task_description: str = Field(
        description="Concrete, actionable task tailored to the student's event, topic, and expected outcome."
    )
    deliverable: str = Field(
        description="Tangible artifact or milestone produced when this task finishes."
    )


class PlannerOutput(BaseModel):
    goal_summary: str = Field(
        description="Concise summary of the student's objective and success criteria."
    )
    tasks: list[PlannedTaskItem] = Field(
        description="Ordered list of 4 to 6 structured tasks spanning Research, Preparation, and Review."
    )


class CombinedPlanOutput(BaseModel):
    executive_summary: str = Field(
        description="Brief overview linking the student's goal, event context, and cited findings."
    )
    action_plan_markdown: str = Field(
        description=(
            "Detailed, well-structured Markdown preparation plan with concrete timeboxed steps, "
            "deliverables, fallback/risk mitigations, and explicit [Source: filename.md] citations."
        )
    )
    revision_notes: str = Field(
        description="Summary of adjustments made (or initial synthesis rationale)."
    )


class PlannerAgent:
    """Breaks down event goals into structured tasks and synthesizes/refines action plans."""

    name = "Planner"

    def create_task_breakdown(
        self,
        *,
        project_id: int,
        student_name: str,
        event_name: str,
        topic: str,
        expected_outcome: str,
        additional_notes: str = "",
    ) -> dict[str, Any]:
        """Generate structured Research, Preparation, and Review tasks and store them in SQLite."""
        system_instruction = (
            "You are the Planner Agent in the Multi-Agent Campus Companion system. "
            "Break the student's academic or campus event goal into concrete, actionable tasks "
            "covering all three mandatory phases: Research, Preparation, and Review. "
            "Assign Research tasks to 'Researcher', Preparation tasks to 'Planner', and Review tasks to 'Reviewer'. "
            "Return 4 to 6 crisp, practical tasks."
        )

        notes_block = (
            f"\nAdditional Approved Notes Provided:\n{additional_notes.strip()}"
            if additional_notes.strip()
            else "\nAdditional Approved Notes Provided: None"
        )

        prompt = (
            f"Student Name: {student_name}\n"
            f"Event Name: {event_name}\n"
            f"Topic: {topic}\n"
            f"Expected Outcome: {expected_outcome}"
            f"{notes_block}\n\n"
            "Generate a structured task breakdown covering Research, Preparation, and Review."
        )

        plan_output, model_used, model_notes = llm_client.generate_structured(
            system_instruction=system_instruction,
            prompt=prompt,
            schema_model=PlannerOutput,
        )

        tasks_list = list(plan_output.tasks)
        present_categories = {t.category for t in tasks_list}

        # Guarantee all three phases exist even if a response skips one.
        if "Research" not in present_categories:
            tasks_list.insert(
                0,
                PlannedTaskItem(
                    category="Research",
                    agent_name="Researcher",
                    task_description=f"Search local knowledge base for grounded references on '{topic}' and '{event_name}'.",
                    deliverable="Cited research brief with [Source: ...] references.",
                ),
            )
        if "Preparation" not in present_categories:
            tasks_list.append(
                PlannedTaskItem(
                    category="Preparation",
                    agent_name="Planner",
                    task_description=f"Build concrete milestone execution plan to achieve: {expected_outcome}",
                    deliverable="Timeboxed preparation roadmap and deliverables checklist.",
                ),
            )
        if "Review" not in present_categories:
            tasks_list.append(
                PlannedTaskItem(
                    category="Review",
                    agent_name="Reviewer",
                    task_description="Audit combined preparation plan for goal coverage, actionable tasks, and valid [Source: ...] citations.",
                    deliverable="Structured approval status or actionable revision feedback.",
                ),
            )

        stored_tasks: list[dict[str, Any]] = []
        for task in tasks_list:
            # Normalize agent ownership by category for consistent trace clarity.
            owner = (
                "Researcher"
                if task.category == "Research"
                else ("Reviewer" if task.category == "Review" else "Planner")
            )
            full_desc = f"[{task.category}] {task.task_description} (Deliverable: {task.deliverable})"
            initial_status = "COMPLETED" if owner == "Planner" else "PENDING"
            initial_output = (
                f"Scoped under goal: {plan_output.goal_summary}"
                if owner == "Planner"
                else ""
            )
            task_id = database.create_agent_task(
                project_id=project_id,
                agent_name=owner,
                task_description=full_desc,
                task_status=initial_status,
                output=initial_output,
            )
            stored_tasks.append(
                {
                    "task_id": task_id,
                    "category": task.category,
                    "agent_name": owner,
                    "task_description": task.task_description,
                    "deliverable": task.deliverable,
                    "full_description": full_desc,
                    "task_status": initial_status,
                    "output": initial_output,
                }
            )

        return {
            "goal_summary": plan_output.goal_summary,
            "tasks": stored_tasks,
            "model_used": model_used,
            "model_notes": model_notes,
        }

    def synthesize_plan(
        self,
        *,
        student_name: str,
        event_name: str,
        topic: str,
        expected_outcome: str,
        tasks: list[dict[str, Any]],
        research_notes: str,
        sources_cited: list[str],
        reviewer_feedback: str = "",
        previous_plan: str = "",
        revision_round: int = 0,
    ) -> dict[str, Any]:
        """Combine Planner tasks and cited Researcher notes into an actionable final plan."""
        system_instruction = (
            "You are the Planner Agent synthesizing a final actionable campus preparation plan. "
            "You MUST incorporate concrete milestones covering the student's expected outcome, "
            "preserve exact [Source: filename] citations from the Researcher's notes (do NOT invent new sources), "
            "use clean standard Markdown headings, bullet lists, and newlines (NEVER output HTML <br> tags), "
            "and if reviewer feedback is provided, directly address every requested fix."
        )

        task_lines = "\n".join(
            f"- [{t['category']}] ({t['agent_name']}): {t['task_description']} | Deliverable: {t['deliverable']}"
            for t in tasks
        )
        valid_sources_str = ", ".join(f"[Source: {s}]" for s in sources_cited) or "None"

        if revision_round > 0 and reviewer_feedback:
            revision_section = (
                f"\n### Revision Round {revision_round}\n"
                f"Reviewer Feedback to Address Completely:\n{reviewer_feedback}\n\n"
                f"Previous Draft Plan:\n{previous_plan}\n"
            )
        else:
            revision_section = ""

        prompt = (
            f"Student: {student_name}\n"
            f"Event: {event_name}\n"
            f"Topic: {topic}\n"
            f"Expected Outcome: {expected_outcome}\n\n"
            f"### Planned Tasks\n{task_lines}\n\n"
            f"### Valid Citations Available (ONLY cite these exact tags)\n{valid_sources_str}\n\n"
            f"### Grounded Research Notes\n{research_notes}\n"
            f"{revision_section}\n"
            "Write a crisp, high-impact Markdown preparation plan (aim for 300-450 words) that explicitly embeds the "
            "[Source: ...] citations inline where each guide insight is applied."
        )

        output, model_used, model_notes = llm_client.generate_structured(
            system_instruction=system_instruction,
            prompt=prompt,
            schema_model=CombinedPlanOutput,
        )

        final_markdown = re.sub(
            r"<br\s*/?>", "\n", output.action_plan_markdown.strip(), flags=re.IGNORECASE
        )
        # Ensure valid source tags are present if LLM omitted the bracket format.
        for src in sources_cited:
            tag = f"[Source: {src}]"
            if tag not in final_markdown:
                final_markdown += f"\n\n- Grounded reference applied: {tag}"

        return {
            "executive_summary": output.executive_summary,
            "final_plan": final_markdown,
            "revision_notes": output.revision_notes,
            "model_used": model_used,
            "model_notes": model_notes,
        }
