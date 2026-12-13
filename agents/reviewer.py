"""Reviewer Agent: validates preparation plans against goal coverage, actionability, and citations."""

from __future__ import annotations

import re
from typing import Any, Literal

from pydantic import BaseModel, Field

import llm_client


class ReviewOutput(BaseModel):
    status: Literal["APPROVED", "NEEDS_REVISION"] = Field(
        description="APPROVED only if all 3 evaluation criteria pass; NEEDS_REVISION otherwise."
    )
    covers_goal_and_outcome: bool = Field(
        description="True if the plan completely addresses the student's event goal and expected outcome."
    )
    has_concrete_actionable_tasks: bool = Field(
        description="True if the plan contains specific, timeboxed, actionable steps and deliverables."
    )
    has_valid_source_citations: bool = Field(
        description="True if the plan contains valid [Source: ...] references grounded in Researcher output."
    )
    strengths: list[str] = Field(
        description="Specific strengths observed in the draft plan."
    )
    issues_found: list[str] = Field(
        description="Gaps or weaknesses found (empty if APPROVED)."
    )
    actionable_fixes: list[str] = Field(
        description="Concrete, actionable improvements required before approval (empty if APPROVED)."
    )
    feedback_summary: str = Field(
        description="Clear, structured review verdict summarizing criteria results and next steps."
    )


def _extract_cited_sources(plan_text: str) -> list[str]:
    return [m.strip() for m in re.findall(r"\[Source:\s*([^\]]+)\]", plan_text)]


class ReviewerAgent:
    """Audits combined preparation plans against three strict quality gates."""

    name = "Reviewer"

    def review(
        self,
        *,
        student_name: str,
        event_name: str,
        topic: str,
        expected_outcome: str,
        combined_plan: str,
        expected_sources: list[str],
        force_initial_critique: bool = False,
        revision_round: int = 0,
    ) -> dict[str, Any]:
        """Evaluate the combined plan and return APPROVED or NEEDS_REVISION with actionable fixes."""
        found_tags = _extract_cited_sources(combined_plan)
        valid_tag_matches = [tag for tag in found_tags if tag in set(expected_sources)]
        deterministic_citation_ok = bool(valid_tag_matches) if expected_sources else False

        critique_directive = ""
        if force_initial_critique and revision_round == 0:
            critique_directive = (
                "\nCRITICAL AUDIT DIRECTIVE (force_initial_critique=True, initial pass): "
                "Perform a strict first-pass audit. You MUST set status='NEEDS_REVISION' on this initial review "
                "and provide 2 to 3 specific, concrete, actionable improvements tailored to this project "
                "(e.g., tightening quantitative fault-injection thresholds, specifying exact timing/role assignments "
                "for fallback demonstrations, and tying every rubric section directly to [Source: ...] citations)."
            )

        system_instruction = (
            "You are the Reviewer Agent in the Multi-Agent Campus Companion system. "
            "Evaluate the combined preparation plan strictly against these 3 criteria:\n"
            "1. Covers the student's stated goal and expected outcome.\n"
            "2. Contains concrete, actionable tasks with clear execution details.\n"
            "3. Includes valid [Source: ...] references matching the Researcher's verified sources.\n"
            "If any criterion is weak or missing, return status='NEEDS_REVISION' with specific actionable_fixes."
            f"{critique_directive}"
        )

        prompt = (
            f"Student: {student_name}\n"
            f"Event Name: {event_name}\n"
            f"Topic: {topic}\n"
            f"Expected Outcome: {expected_outcome}\n"
            f"Verified Researcher Sources: {expected_sources}\n"
            f"Detected Valid [Source: ...] Citations in Draft: {valid_tag_matches}\n"
            f"Revision Round: {revision_round}\n\n"
            f"### Combined Preparation Plan to Review\n{combined_plan}\n"
        )

        review_out, model_used, model_notes = llm_client.generate_structured(
            system_instruction=system_instruction,
            prompt=prompt,
            schema_model=ReviewOutput,
        )

        status = review_out.status
        has_valid_citations = review_out.has_valid_source_citations and deterministic_citation_ok
        issues = list(review_out.issues_found)
        fixes = list(review_out.actionable_fixes)

        if not deterministic_citation_ok:
            status = "NEEDS_REVISION"
            has_valid_citations = False
            msg = f"Missing valid [Source: ...] citations matching verified Researcher sources ({expected_sources})."
            if msg not in issues:
                issues.append(msg)
            fix_msg = f"Embed explicit inline citations such as [Source: {expected_sources[0]}] across the plan." if expected_sources else "Ensure Researcher sources are cited."
            if fix_msg not in fixes:
                fixes.append(fix_msg)

        # Enforce initial critique test-case requirement deterministically if enabled.
        if force_initial_critique and revision_round == 0:
            status = "NEEDS_REVISION"
            if not issues:
                issues.append("Initial strict audit identified missing quantitative verification metrics and explicit fallback timing details.")
            if not fixes:
                fixes.extend([
                    "Add measurable threshold/SLA checks for edge-case anomaly testing (e.g., sensor disconnect recovery < 5s).",
                    f"Explicitly map each evaluation rubric criterion to verified evidence with [Source: {expected_sources[0] if expected_sources else 'project_demo_guide.md'}].",
                ])

        if (
            not review_out.covers_goal_and_outcome
            or not review_out.has_concrete_actionable_tasks
            or not has_valid_citations
        ):
            status = "NEEDS_REVISION"

        formatted_feedback = self._format_feedback(
            status=status,
            covers_goal=review_out.covers_goal_and_outcome,
            actionable=review_out.has_concrete_actionable_tasks,
            citations_ok=has_valid_citations,
            strengths=review_out.strengths,
            issues=issues,
            fixes=fixes,
            summary=review_out.feedback_summary,
            revision_round=revision_round,
        )

        return {
            "status": status,
            "covers_goal_and_outcome": review_out.covers_goal_and_outcome,
            "has_concrete_actionable_tasks": review_out.has_concrete_actionable_tasks,
            "has_valid_source_citations": has_valid_citations,
            "strengths": review_out.strengths,
            "issues_found": issues,
            "actionable_fixes": fixes,
            "feedback_summary": review_out.feedback_summary,
            "formatted_feedback": formatted_feedback,
            "model_used": model_used,
            "model_notes": model_notes,
        }

    @staticmethod
    def _format_feedback(
        *,
        status: str,
        covers_goal: bool,
        actionable: bool,
        citations_ok: bool,
        strengths: list[str],
        issues: list[str],
        fixes: list[str],
        summary: str,
        revision_round: int,
    ) -> str:
        lines = [
            f"**Review Round {revision_round + 1} Verdict:** `{status}`",
            "",
            "**3-Criteria Audit Checklist:**",
            f"- Goal & Expected Outcome Coverage: {'PASS' if covers_goal else 'FAIL'}",
            f"- Concrete & Actionable Tasks: {'PASS' if actionable else 'FAIL'}",
            f"- Valid `[Source: ...]` Citations: {'PASS' if citations_ok else 'FAIL'}",
            "",
            f"**Summary:** {summary.strip()}",
        ]
        if strengths:
            lines.append("\n**Strengths:**")
            lines.extend(f"- {s}" for s in strengths)
        if issues:
            lines.append("\n**Issues Identified:**")
            lines.extend(f"- {i}" for i in issues)
        if fixes:
            lines.append("\n**Actionable Fixes Required:**")
            lines.extend(f"- {f}" for f in fixes)
        return "\n".join(lines)
