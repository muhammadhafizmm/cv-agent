"""
matcher.py — Match profile data against analyzed job requirements.

Produces a relevance report showing which knowledge_base entries
are most aligned with the job, so the generator can prioritize them.
"""

from __future__ import annotations

from typing import Any


def _normalize(text: str) -> str:
    """Lowercase and strip for case-insensitive comparison."""
    return text.lower().strip()


def _skill_overlap(profile_skills: list[str], job_skills: list[str]) -> list[str]:
    """Return skills present in both lists (case-insensitive)."""
    job_set = {_normalize(s) for s in job_skills}
    return [s for s in profile_skills if _normalize(s) in job_set]


def score_knowledge_entry(entry: dict, job_analysis: dict) -> dict:
    """
    Score a knowledge_base entry against job requirements.

    Returns the entry dict augmented with:
    - match_score: 0–100 relevance score
    - matched_skills: skills/tags that overlap with job requirements
    """
    required = job_analysis.get("required_skills", [])
    preferred = job_analysis.get("preferred_skills", [])
    keywords = job_analysis.get("keywords", [])

    all_skills = entry.get("skills_demonstrated", []) + entry.get("tags", [])

    required_matches = _skill_overlap(all_skills, required)
    preferred_matches = _skill_overlap(all_skills, preferred)
    keyword_matches = _skill_overlap(all_skills, keywords)

    score = (
        len(required_matches) * 10
        + len(preferred_matches) * 5
        + len(keyword_matches) * 3
    )
    max_possible = max(1, len(required) * 10 + len(preferred) * 5 + len(keywords) * 3)
    normalized_score = min(100, int((score / max_possible) * 100))

    return {
        **entry,
        "match_score": normalized_score,
        "matched_skills": list(set(required_matches + preferred_matches)),
    }


def match_profile(profile: dict, job_analysis: dict) -> dict:
    """
    Score and rank all knowledge_base entries against the job analysis.

    Returns a match report with:
    - ranked_knowledge: all KB entries sorted by match_score descending
    - by_type: same entries grouped by type
    - overall_fit_score: 0–100 aggregate score
    - summary: plain-text summary for debugging/logging
    """
    # Score and rank all knowledge base entries
    scored_knowledge = [
        score_knowledge_entry(entry, job_analysis)
        for entry in profile.get("knowledge_base", [])
    ]
    ranked_knowledge = sorted(scored_knowledge, key=lambda x: x["match_score"], reverse=True)

    # Group by type
    by_type: dict[str, list[dict]] = {
        "experience": [],
        "project": [],
        "course": [],
        "skill_set": [],
        "achievement": [],
    }
    for entry in ranked_knowledge:
        entry_type = entry.get("type", "")
        if entry_type in by_type:
            by_type[entry_type].append(entry)

    # Overall fit score: average of top 5 scored KB entries (excluding skill_sets
    # which score differently and may inflate or deflate the aggregate)
    top_entries = [e for e in ranked_knowledge if e.get("type") != "skill_set"][:5]
    overall_fit = (
        int(sum(e["match_score"] for e in top_entries) / len(top_entries))
        if top_entries
        else 0
    )

    top_exp = by_type["experience"][0] if by_type["experience"] else None
    summary = (
        f"Job: {job_analysis.get('job_title', 'Unknown')} at {job_analysis.get('company_name', 'Unknown')}\n"
        f"Overall fit score: {overall_fit}/100\n"
        f"Top experience: {top_exp['title'] if top_exp else 'n/a'} "
        f"(score: {top_exp['match_score'] if top_exp else 0})\n"
        f"KB entries scored: {len(ranked_knowledge)}"
    )

    return {
        "ranked_knowledge": ranked_knowledge,
        "by_type": by_type,
        "overall_fit_score": overall_fit,
        "summary": summary,
    }
