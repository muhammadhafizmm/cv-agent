"""
analyzer.py — Parse and analyze a job posting using Claude API.

Extracts structured data (title, company, skills, responsibilities, keywords)
so the rest of the pipeline can match and tailor the CV accordingly.
"""

import json
import anthropic


ANALYSIS_PROMPT = """You are a professional recruiter and career coach. Analyze the job posting below and extract key information as structured JSON.

Job Posting:
{job_posting}

Return ONLY valid JSON with this exact structure (no markdown, no explanation):
{{
  "job_title": "exact job title from posting",
  "company_name": "company name",
  "industry": "industry or sector",
  "seniority_level": "junior | mid | senior | lead | principal | director | vp | c-level",
  "role_type": "individual contributor | lead | manager | director | hybrid",
  "required_skills": ["skill1", "skill2"],
  "preferred_skills": ["skill1", "skill2"],
  "key_responsibilities": ["responsibility1", "responsibility2"],
  "keywords": ["important terms, tools, methodologies, and phrases to weave into a CV naturally"],
  "team_context": "brief description of team size, structure, or collaboration expectations if mentioned",
  "company_culture": "brief description of culture signals from the posting"
}}

Guidelines:
- required_skills: skills explicitly marked as required, must-have, or clearly essential
- preferred_skills: skills marked as nice-to-have, bonus, or preferred
- keywords: extract 10–20 terms that an ATS or hiring manager would look for in a strong CV
- Be precise; do not invent details not present in the posting
"""


def analyze_job_posting(job_text: str, model: str, client: anthropic.Anthropic) -> dict:
    """
    Send the job posting to Claude and return structured analysis as a dict.

    Args:
        job_text: Raw job posting text.
        model: Claude model ID to use.
        client: Initialized Anthropic client.

    Returns:
        Dict with keys: job_title, company_name, industry, seniority_level,
        role_type, required_skills, preferred_skills, key_responsibilities,
        keywords, team_context, company_culture.

    Raises:
        ValueError: If Claude returns unparseable JSON.
    """
    prompt = ANALYSIS_PROMPT.format(job_posting=job_text.strip())

    message = client.messages.create(
        model=model,
        max_tokens=16000,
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
            f"Claude returned non-JSON output during job analysis.\n"
            f"Raw response:\n{raw}\n\nJSON error: {e}"
        )
