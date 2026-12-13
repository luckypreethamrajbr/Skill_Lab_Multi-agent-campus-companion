"""Researcher Agent: searches local knowledge_base/ Markdown docs and synthesizes cited notes."""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any, Literal

from pydantic import BaseModel, Field

import llm_client

KNOWLEDGE_BASE_DIR = Path(__file__).resolve().parent.parent / "knowledge_base"
USER_NOTES_SOURCE = "User Additional Notes"

_STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "based", "by", "campus", "can",
    "case", "complete", "create", "data", "deck", "deliverable", "detailed",
    "draft", "end", "event", "expected", "for", "from", "guide", "how", "in",
    "into", "introduction", "is", "it", "live", "make", "method", "model",
    "notes", "of", "on", "or", "outcome", "overview", "plan", "prep",
    "preparation", "prepare", "process", "project", "report", "review",
    "research", "strategy", "student", "study", "system", "team", "the", "to",
    "topic", "using", "via", "with", "work", "2024", "2025", "2026", "2027",
}

_GENERIC_EVENT_WORDS = {
    "hackathon", "seminar", "technical", "demonstration", "demo", "engineering",
    "final", "year", "department", "national", "india", "smart",
}


class ResearchOutput(BaseModel):
    status: Literal["FOUND", "MISSING_RESEARCH_INFO"] = Field(
        description="FOUND if local KB docs or approved user notes cover the topic; MISSING_RESEARCH_INFO otherwise."
    )
    summary: str = Field(
        description="Concise research synthesis with [Source: filename] citations, or clear explanation of missing docs."
    )
    key_findings: list[str] = Field(
        description="Bullet findings grounded strictly in retrieved sources, each ending with [Source: filename]."
    )
    sources_cited: list[str] = Field(
        description="Exact filenames from knowledge_base/ (or 'User Additional Notes') used. Empty if MISSING_RESEARCH_INFO."
    )
    missing_topics_explanation: str = Field(
        description="Empty if FOUND; otherwise describes what topic documentation is absent from knowledge_base/."
    )


def list_knowledge_base_files(kb_dir: Path = KNOWLEDGE_BASE_DIR) -> list[dict[str, Any]]:
    """Return metadata and text content for all Markdown documents in knowledge_base/."""
    if not kb_dir.exists():
        return []
    docs: list[dict[str, Any]] = []
    for path in sorted(kb_dir.glob("*.md")):
        content = path.read_text(encoding="utf-8")
        first_line = next((line.lstrip("# ").strip() for line in content.splitlines() if line.strip()), path.name)
        docs.append(
            {
                "filename": path.name,
                "title": first_line,
                "path": str(path),
                "size_bytes": path.stat().st_size,
                "content": content,
            }
        )
    return docs


def _tokenize(text: str, *, include_event_words: bool = True) -> list[str]:
    """Extract normalized alphanumeric tokens useful for knowledge-base matching."""
    raw_tokens = re.findall(r"[a-z0-9]+", text.lower())
    filtered: list[str] = []
    for tok in raw_tokens:
        if len(tok) < 3 and tok not in {"ai", "ml", "ui", "qa"}:
            continue
        if tok in _STOPWORDS:
            continue
        if not include_event_words and tok in _GENERIC_EVENT_WORDS:
            continue
        if tok not in filtered:
            filtered.append(tok)
    return filtered


def search_local_knowledge(
    *,
    event_name: str,
    topic: str,
    expected_outcome: str,
    additional_notes: str = "",
    kb_dir: Path = KNOWLEDGE_BASE_DIR,
) -> dict[str, Any]:
    """
    Search all `.md` files in knowledge_base/ for relevance to the student's topic and event.

    Distinguishes core domain topic tokens from generic event words so specialized topics
    absent from knowledge_base/ (e.g. Post-Quantum Lattice Cryptography or Astrophysics)
    are not falsely satisfied by generic formatting guides.
    """
    docs = list_knowledge_base_files(kb_dir)
    domain_topic_tokens = _tokenize(topic, include_event_words=False)
    all_topic_tokens = _tokenize(topic, include_event_words=True)
    event_tokens = _tokenize(f"{event_name} {expected_outcome}", include_event_words=True)

    scored_docs: list[dict[str, Any]] = []
    max_domain_topic_hits = 0
    max_all_topic_hits = 0

    for doc in docs:
        content_lower = doc["content"].lower()
        filename_lower = doc["filename"].lower()

        domain_hits = [
            tok for tok in domain_topic_tokens
            if re.search(rf"\b{re.escape(tok)}\b", content_lower) or tok in filename_lower
        ]
        all_topic_hits = [
            tok for tok in all_topic_tokens
            if re.search(rf"\b{re.escape(tok)}\b", content_lower) or tok in filename_lower
        ]
        event_hits = [
            tok for tok in event_tokens
            if re.search(rf"\b{re.escape(tok)}\b", content_lower) or tok in filename_lower
        ]

        # Score domain topic matches higher than generic event matches.
        score = len(domain_hits) * 5 + len(all_topic_hits) * 3 + len(event_hits)
        max_domain_topic_hits = max(max_domain_topic_hits, len(domain_hits))
        max_all_topic_hits = max(max_all_topic_hits, len(all_topic_hits))

        if all_topic_hits or event_hits:
            scored_docs.append(
                {
                    **doc,
                    "score": score,
                    "domain_topic_hits": domain_hits,
                    "all_topic_hits": all_topic_hits,
                    "event_hits": event_hits,
                }
            )

    scored_docs.sort(key=lambda d: d["score"], reverse=True)
    has_user_notes = bool(additional_notes and additional_notes.strip())

    # If the topic contains domain-specific tokens and ZERO of them appear anywhere
    # in knowledge_base/ (and no user notes were provided), flag missing research info.
    has_topic_coverage = (
        max_domain_topic_hits > 0
        or (not domain_topic_tokens and max_all_topic_hits > 0)
        or has_user_notes
    )

    return {
        "all_kb_filenames": [d["filename"] for d in docs],
        "matched_docs": scored_docs,
        "domain_topic_tokens": domain_topic_tokens,
        "all_topic_tokens": all_topic_tokens,
        "has_topic_coverage": has_topic_coverage,
        "has_user_notes": has_user_notes,
    }


class ResearcherAgent:
    """Retrieves grounded campus guidance from knowledge_base/ without hallucinating sources."""

    name = "Researcher"

    def research(
        self,
        *,
        event_name: str,
        topic: str,
        expected_outcome: str,
        additional_notes: str = "",
    ) -> dict[str, Any]:
        """Search local Markdown docs + optional user notes and synthesize cited research notes."""
        search_result = search_local_knowledge(
            event_name=event_name,
            topic=topic,
            expected_outcome=expected_outcome,
            additional_notes=additional_notes,
        )

        available_files = search_result["all_kb_filenames"]

        # Case A: Deterministic local search confirms zero topic coverage & no user notes.
        if not search_result["has_topic_coverage"]:
            system_instruction = (
                "You are the Researcher Agent in the Multi-Agent Campus Companion system. "
                "Local search found NO documents in knowledge_base/ covering the student's requested domain topic. "
                "You MUST set status to 'MISSING_RESEARCH_INFO', leave sources_cited empty [], "
                "leave key_findings empty [], NEVER invent or cite non-existent sources, and clearly explain "
                "what topic documentation is missing and what reference notes the student should supply."
            )
            prompt = (
                f"Event Name: {event_name}\n"
                f"Topic: {topic}\n"
                f"Expected Outcome: {expected_outcome}\n"
                f"Domain Topic Keywords Searched: {search_result['domain_topic_tokens']}\n"
                f"Available Local Knowledge Base Files (none cover the domain topic): {available_files}\n\n"
                "Explain clearly why research cannot proceed without grounded documentation for this topic."
            )
            output, model_used, model_notes = llm_client.generate_structured(
                system_instruction=system_instruction,
                prompt=prompt,
                schema_model=ResearchOutput,
            )
            explanation = (
                output.missing_topics_explanation.strip()
                or output.summary.strip()
                or f"No local documentation covering '{topic}' was found in knowledge_base/."
            )
            return {
                "status": "MISSING_RESEARCH_INFO",
                "summary": explanation,
                "key_findings": [],
                "sources_cited": [],
                "missing_topics_explanation": explanation,
                "formatted_notes": f"MISSING_RESEARCH_INFO: {explanation}",
                "search_diagnostics": {
                    "available_files": available_files,
                    "domain_topic_tokens": search_result["domain_topic_tokens"],
                    "matched_files": [],
                },
                "model_used": model_used,
                "model_notes": model_notes,
            }

        # Case B: Candidate local documents and/or user notes exist.
        # Keep top relevant files (with domain topic hits prioritized) to feed grounded context.
        candidate_docs = [
            d for d in search_result["matched_docs"]
            if d["domain_topic_hits"] or d["all_topic_hits"]
        ]
        if not candidate_docs and search_result["matched_docs"]:
            candidate_docs = search_result["matched_docs"][:2]

        valid_source_names: list[str] = [d["filename"] for d in candidate_docs]
        context_blocks: list[str] = [
            f"=== FILE: {d['filename']} (Matched topic keywords: {d['all_topic_hits']}, event keywords: {d['event_hits']}) ===\n{d['content']}"
            for d in candidate_docs[:3]
        ]
        if search_result["has_user_notes"]:
            valid_source_names.append(USER_NOTES_SOURCE)
            context_blocks.append(
                f"=== FILE: {USER_NOTES_SOURCE} ===\n{additional_notes.strip()}"
            )

        system_instruction = (
            "You are the Researcher Agent in the Multi-Agent Campus Companion system. "
            "Synthesize concise, high-signal research notes STRICTLY from the provided source documents below. "
            "RULES:\n"
            "1. Only cite sources from the provided list using exact tags like [Source: filename.md].\n"
            "2. If the provided documents do NOT genuinely contain substantive material for the student's specialized topic "
            "(for instance, only generic slide formatting appears when deep domain physics/cryptography is requested), "
            "you MUST set status='MISSING_RESEARCH_INFO', leave sources_cited=[], and explain what is missing.\n"
            "3. Otherwise set status='FOUND', list 4-7 actionable key_findings each ending with [Source: filename], "
            "and list exact filenames in sources_cited."
        )

        prompt = (
            f"Event Name: {event_name}\n"
            f"Topic: {topic}\n"
            f"Expected Outcome: {expected_outcome}\n"
            f"Allowed Source Names: {valid_source_names}\n\n"
            f"Retrieved Context:\n\n" + "\n\n".join(context_blocks)
        )

        output, model_used, model_notes = llm_client.generate_structured(
            system_instruction=system_instruction,
            prompt=prompt,
            schema_model=ResearchOutput,
        )

        if output.status == "MISSING_RESEARCH_INFO":
            explanation = (
                output.missing_topics_explanation.strip()
                or output.summary.strip()
                or f"Retrieved files lacked substantive coverage for '{topic}'."
            )
            return {
                "status": "MISSING_RESEARCH_INFO",
                "summary": explanation,
                "key_findings": [],
                "sources_cited": [],
                "missing_topics_explanation": explanation,
                "formatted_notes": f"MISSING_RESEARCH_INFO: {explanation}",
                "search_diagnostics": {
                    "available_files": available_files,
                    "domain_topic_tokens": search_result["domain_topic_tokens"],
                    "matched_files": [d["filename"] for d in candidate_docs],
                },
                "model_used": model_used,
                "model_notes": model_notes,
            }

        # Sanitize cited sources so no hallucinated filenames can slip through.
        allowed_set = set(valid_source_names)
        verified_sources = [s for s in output.sources_cited if s in allowed_set]
        if not verified_sources and valid_source_names:
            verified_sources = [valid_source_names[0]]

        primary_citation = f"[Source: {verified_sources[0]}]"
        verified_findings: list[str] = []
        for finding in output.key_findings:
            cleaned_f = finding.strip()
            if not cleaned_f:
                continue
            if "[Source:" not in cleaned_f:
                cleaned_f = f"{cleaned_f} {primary_citation}"
            verified_findings.append(cleaned_f)

        formatted_notes = (
            f"**Research Summary:** {output.summary.strip()}\n\n"
            f"**Verified Sources:** {', '.join(f'`[Source: {s}]`' for s in verified_sources)}\n\n"
            "**Key Grounded Findings:**\n"
            + "\n".join(f"- {item}" for item in verified_findings)
        )

        return {
            "status": "FOUND",
            "summary": output.summary.strip(),
            "key_findings": verified_findings,
            "sources_cited": verified_sources,
            "missing_topics_explanation": "",
            "formatted_notes": formatted_notes,
            "search_diagnostics": {
                "available_files": available_files,
                "domain_topic_tokens": search_result["domain_topic_tokens"],
                "matched_files": [d["filename"] for d in candidate_docs],
            },
            "model_used": model_used,
            "model_notes": model_notes,
        }
