"""Rule-based MOCK MODE responses, used when the Gemini API is unavailable.

Every response is built deterministically from the prompt the agent sent (event, topic,
allowed sources, retrieved knowledge-base text), so the full Planner -> Researcher ->
Reviewer workflow stays testable offline. Outputs are clearly labelled as mock.
"""

from __future__ import annotations

import ast
import re
from typing import Any

MOCK_MODEL_NAME = "MOCK-MODE (rule-based, no LLM)"


def _field(prompt: str, label: str, default: str = "") -> str:
    m = re.search(rf"^{re.escape(label)}:\s*(.+)$", prompt, re.M)
    return m.group(1).strip() if m else default


def _list_field(prompt: str, label: str) -> list[str]:
    raw = _field(prompt, label, "[]")
    try:
        val = ast.literal_eval(raw)
        return [str(v) for v in val] if isinstance(val, (list, tuple)) else []
    except (ValueError, SyntaxError):
        return []


def _mock_planner(prompt: str) -> dict[str, Any]:
    event = _field(prompt, "Event Name", "the event")
    topic = _field(prompt, "Topic", "the topic")
    outcome = _field(prompt, "Expected Outcome", "the expected outcome")
    return {
        "goal_summary": f"Prepare for {event} on '{topic}', delivering: {outcome}",
        "tasks": [
            {"category": "Research", "agent_name": "Researcher",
             "task_description": f"Search the approved knowledge base for guidance on '{topic}' for {event}.",
             "deliverable": "Cited research notes"},
            {"category": "Preparation", "agent_name": "Planner",
             "task_description": f"Build a timeboxed preparation schedule and milestones for {event}.",
             "deliverable": "Milestone schedule"},
            {"category": "Preparation", "agent_name": "Planner",
             "task_description": f"Draft the core deliverables: {outcome}",
             "deliverable": "Draft deliverables"},
            {"category": "Review", "agent_name": "Reviewer",
             "task_description": "Audit the combined plan for goal coverage, actionable tasks and valid [Source: ...] citations.",
             "deliverable": "Review verdict"},
        ],
    }


def _mock_researcher(prompt: str) -> dict[str, Any]:
    topic = _field(prompt, "Topic", "the topic")
    if "none cover the domain topic" in prompt or "Allowed Source Names" not in prompt:
        msg = (f"No document in knowledge_base/ covers '{topic}'. Add a Markdown guide on this topic "
               "or paste approved notes, then run again. No sources were invented.")
        return {"status": "MISSING_RESEARCH_INFO", "summary": msg, "key_findings": [],
                "sources_cited": [], "missing_topics_explanation": msg}

    allowed = _list_field(prompt, "Allowed Source Names")
    findings: list[str] = []
    used: list[str] = []
    blocks = re.split(r"^=== FILE: ", prompt, flags=re.M)[1:]
    for block in blocks:
        name = block.split(" ", 1)[0].split("\n", 1)[0].strip()
        if name not in allowed:
            continue
        lines = [re.sub(r"^[-*]\s+|\*\*", "", ln).strip() for ln in block.splitlines()]
        bullets = [ln for ln in lines if len(ln) > 50 and not ln.startswith(("#", "==="))]
        for ln in bullets[:3]:
            findings.append(f"{ln.rstrip('.')}. [Source: {name}]")
        if bullets:
            used.append(name)
        if len(findings) >= 6:
            break
    if not findings:
        msg = f"The matched files do not contain substantive material on '{topic}'."
        return {"status": "MISSING_RESEARCH_INFO", "summary": msg, "key_findings": [],
                "sources_cited": [], "missing_topics_explanation": msg}
    return {"status": "FOUND",
            "summary": f"Key guidance for '{topic}' extracted from {', '.join(used)}.",
            "key_findings": findings, "sources_cited": used, "missing_topics_explanation": ""}


def _mock_combined_plan(prompt: str) -> dict[str, Any]:
    event = _field(prompt, "Event", "the event")
    topic = _field(prompt, "Topic", "the topic")
    outcome = _field(prompt, "Expected Outcome", "the expected outcome")
    tasks = re.findall(r"^- \[(\w+)\] \((\w+)\): (.+?) \| Deliverable: (.+)$", prompt, re.M)
    cites = re.findall(r"\[Source: [^\]]+\]", prompt.split("### Grounded Research Notes")[0])
    cite = cites[0] if cites else ""
    notes_part = prompt.split("### Grounded Research Notes", 1)[-1].split("### Revision Round", 1)[0]
    findings = [ln.strip("-* ").strip() for ln in notes_part.splitlines() if "[Source:" in ln][:5]
    feedback = ""
    m = re.search(r"Reviewer Feedback to Address Completely:\n(.+?)\n\nPrevious Draft Plan:", prompt, re.S)
    if m:
        feedback = m.group(1).strip()

    md = [f"## {event}: preparation plan for {topic}", "",
          f"**Goal:** {outcome}", "", "### 1. Milestones"]
    for i, (cat, agent, desc, deliv) in enumerate(tasks, 1):
        md.append(f"{i}. **{cat}** ({agent}): {desc} Deliverable: {deliv}.")
    md += ["", "### 2. Guidance from the knowledge base"]
    md += [f"- {f}" for f in findings] or [f"- Apply the approved guide for this event {cite}"]
    md += ["", "### 3. Final checks",
           f"- Rehearse the full deliverable once end to end and confirm it meets: {outcome} {cite}".rstrip(),
           "- Keep a backup (recording or screenshots) of anything shown live."]
    notes = ""
    if feedback:
        md += ["", "### 4. Reviewer fixes applied"]
        md += [f"- {ln.strip('-* ').strip()}" for ln in feedback.splitlines() if ln.strip()]
        notes = "Addressed every Reviewer fix listed in section 4."
    return {"executive_summary": f"Plan for {event} on '{topic}' with milestones and cited guidance.",
            "action_plan_markdown": "\n".join(md), "revision_notes": notes}


def _mock_reviewer(system_instruction: str, prompt: str) -> dict[str, Any]:
    valid = _list_field(prompt, "Detected Valid [Source: ...] Citations in Draft")
    forced = "CRITICAL AUDIT DIRECTIVE" in system_instruction
    if forced or not valid:
        fixes = ["Add a specific date or hour to every milestone.",
                 "Name who owns each task.",
                 "Cite a [Source: ...] for each guidance point."]
        if not valid:
            fixes = ["Add valid [Source: ...] citations from the Researcher's verified sources."] + fixes[:2]
        return {"status": "NEEDS_REVISION", "covers_goal_and_outcome": True,
                "has_concrete_actionable_tasks": not forced, "has_valid_source_citations": bool(valid),
                "strengths": ["Covers the stated goal and expected outcome."],
                "issues_found": ["Milestones need more concrete timing and ownership." if forced
                                 else "Missing valid source citations."],
                "actionable_fixes": fixes,
                "feedback_summary": "Needs revision: see the actionable fixes."}
    return {"status": "APPROVED", "covers_goal_and_outcome": True, "has_concrete_actionable_tasks": True,
            "has_valid_source_citations": True,
            "strengths": ["Covers the goal and expected outcome.", "Milestones are actionable.",
                          f"Cites verified sources: {', '.join(valid)}."],
            "issues_found": [], "actionable_fixes": [],
            "feedback_summary": "All 3 criteria passed."}


def mock_structured(system_instruction: str, prompt: str, schema_name: str) -> dict[str, Any]:
    if schema_name == "PlannerOutput":
        return _mock_planner(prompt)
    if schema_name == "ResearchOutput":
        return _mock_researcher(prompt)
    if schema_name == "CombinedPlanOutput":
        return _mock_combined_plan(prompt)
    if schema_name == "ReviewOutput":
        return _mock_reviewer(system_instruction, prompt)
    raise ValueError(f"No mock response defined for schema {schema_name}")
