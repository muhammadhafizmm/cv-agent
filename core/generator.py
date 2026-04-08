"""
generator.py — Generate a tailored CV using Claude API.

Takes the job analysis and match report (built from knowledge_base entries),
then asks Claude to select, prioritize, and rewrite profile content to best
fit the role. Returns structured CV data ready for the PDF builder.
"""

import json
import yaml
import anthropic


GENERATION_PROMPT = """You are an expert CV writer and career coach. Your task is to produce a tailored CV for a specific job application.

## Job Analysis
{job_analysis}

## Personal Info
{personal_yaml}

## Education
{education_yaml}

## Ranked Knowledge Base Entries
All entries are scored and ranked by relevance to this job. Use them as source material.
Each entry has a `type` field: experience | project | course | skill_set | achievement.

### Experience entries (ranked by relevance)
{experience_yaml}

### Project entries (ranked by relevance)
{project_yaml}

### Course entries (ranked by relevance)
{course_yaml}

### Skill set entries
{skill_set_yaml}

### Achievement entries (mine for metrics and highlights)
{achievement_yaml}

## Match Summary
{match_summary}

## Instructions
Create a tailored CV by selecting and rewriting content from the knowledge base entries above. Return ONLY valid JSON — no markdown, no explanation.

Rules you MUST follow:
1. PRIORITIZE experience entries with higher match_score — lead with the most relevant.
2. REORDER highlights within each experience to lead with the most relevant achievements for THIS role.
3. REWRITE highlight bullets (where helpful) to emphasize what matters for this job — mirror the language and keywords from the job posting naturally, without keyword-stuffing.
4. MINE achievement entries for additional highlights and quantified metrics relevant to this role. Incorporate matching items into the experience highlights where they naturally belong.
5. SELECT the 1–2 most relevant project entries. Drop the rest.
6. SELECT 0–1 course entries only if highly relevant to the role. Omit if not relevant.
7. BUILD skills by combining skills_structured from skill_set entries with skills_demonstrated from selected experience/project entries. Surface most relevant skills first.
8. Rewrite the subtitle in personal to match this role's title if appropriate.
9. DO NOT fabricate, exaggerate, or add anything not present in the knowledge base. Only use what exists.
10. Keep language professional, achievement-oriented, and concise.
11. Include at most 3 experience entries (prioritize the most relevant).
12. Preserve inline <b>...</b> HTML tags in highlight bullets — they render as bold in the PDF.

Return JSON with this exact structure:
{{
  "personal": {{
    "name": "",
    "subtitle": "role title tailored to this application",
    "email": "",
    "phone": "",
    "linkedin": "",
    "github": "",
    "portfolio": ""
  }},
  "education": [
    {{
      "institution": "",
      "degree": "",
      "period": "",
      "notes": ""
    }}
  ],
  "experience": [
    {{
      "company": "",
      "title": "",
      "period": "",
      "location": "",
      "highlights": ["bullet text, may contain <b>bold terms</b>"]
    }}
  ],
  "freelance_projects": [
    {{
      "name": "",
      "technologies": "",
      "highlights": ["bullet text, may contain <b>bold terms</b>"]
    }}
  ],
  "courses": [
    {{
      "name": "",
      "location": "",
      "period": "",
      "highlights": ["bullet text"]
    }}
  ],
  "skills": {{
    "programming_languages": "",
    "frameworks_tools": "",
    "concepts": ""
  }}
}}
"""


def _dump_entries(entries: list[dict]) -> str:
    """Dump a list of KB entries as YAML, stripping scoring metadata."""
    if not entries:
        return "None"
    clean = [
        {k: v for k, v in e.items() if k not in ("match_score", "matched_skills")}
        for e in entries
    ]
    return yaml.dump(clean, allow_unicode=True, sort_keys=False)


def generate_cv(
    job_analysis: dict,
    match_report: dict,
    profile: dict,
    model: str,
    client: anthropic.Anthropic,
) -> dict:
    """
    Ask Claude to produce a tailored CV as structured JSON.

    Args:
        job_analysis: Output from analyzer.analyze_job_posting().
        match_report: Output from matcher.match_profile() — new shape with by_type.
        profile: Raw profile dict loaded from profile.yaml (for personal/education).
        model: Claude model ID to use.
        client: Initialized Anthropic client.

    Returns:
        Dict with the CV output structure ready for pdf_builder.

    Raises:
        ValueError: If Claude returns unparseable JSON.
    """
    by_type = match_report.get("by_type", {})

    personal = profile.get("personal", {})
    education = profile.get("education", [])

    prompt = GENERATION_PROMPT.format(
        job_analysis=json.dumps(job_analysis, indent=2),
        personal_yaml=yaml.dump(personal, allow_unicode=True, sort_keys=False),
        education_yaml=yaml.dump(education, allow_unicode=True, sort_keys=False),
        experience_yaml=_dump_entries(by_type.get("experience", [])),
        project_yaml=_dump_entries(by_type.get("project", [])),
        course_yaml=_dump_entries(by_type.get("course", [])),
        skill_set_yaml=_dump_entries(by_type.get("skill_set", [])),
        achievement_yaml=_dump_entries(by_type.get("achievement", [])),
        match_summary=match_report.get("summary", ""),
    )

    message = client.messages.create(
        model=model,
        max_tokens=4096,
        messages=[{"role": "user", "content": prompt}],
    )

    raw = message.content[0].text.strip()

    # Strip accidental markdown fences
    if raw.startswith("```"):
        raw = raw.split("```")[1]
        if raw.startswith("json"):
            raw = raw[4:]
        raw = raw.strip()

    try:
        return json.loads(raw)
    except json.JSONDecodeError as e:
        raise ValueError(
            f"Claude returned non-JSON output during CV generation.\n"
            f"Raw response:\n{raw}\n\nJSON error: {e}"
        )
