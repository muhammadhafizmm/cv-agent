#!/usr/bin/env python3
"""
cv_agent.py — CLI entry point for the AI-powered CV generator.

Usage:
    python cv_agent.py "Senior Product Designer at Acme — we're looking for..."
    python cv_agent.py --job-file job.txt
    python cv_agent.py --add-knowledge
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path

import anthropic
import click
import yaml
from dotenv import load_dotenv

# Load .env from project root (no-op if file doesn't exist)
load_dotenv(Path(__file__).parent.resolve() / ".env")

# ── Resolve project root regardless of where the script is invoked from ────────
PROJECT_ROOT = Path(__file__).parent.resolve()
CONFIG_PATH = PROJECT_ROOT / "config.yaml"
PROFILE_PATH = PROJECT_ROOT / "profile.yaml"


def load_config() -> dict:
    """Load config.yaml, with .env overrides taking precedence."""
    defaults = {
        "model": "claude-opus-4-5",
        "output_dir": "output",
    }
    if CONFIG_PATH.exists():
        with open(CONFIG_PATH) as f:
            loaded = yaml.safe_load(f) or {}
        config = {**defaults, **loaded}
    else:
        config = defaults

    # .env overrides
    if os.environ.get("MODEL"):
        config["model"] = os.environ["MODEL"]
    if os.environ.get("OUTPUT_DIR"):
        config["output_dir"] = os.environ["OUTPUT_DIR"]

    return config


def load_profile() -> dict:
    """Load profile.yaml. Returns empty dict if file is missing."""
    if not PROFILE_PATH.exists():
        return {}
    with open(PROFILE_PATH) as f:
        return yaml.safe_load(f) or {}


def get_api_client() -> anthropic.Anthropic:
    """Return an Anthropic client, or exit with a helpful message if no key set."""
    api_key = os.environ.get("ANTHROPIC_API_KEY")
    if not api_key:
        click.echo(
            "\nError: ANTHROPIC_API_KEY is not set.\n"
            "Run: export ANTHROPIC_API_KEY=your_key_here\n"
            "Get a key at: https://console.anthropic.com/",
            err=True,
        )
        sys.exit(1)
    return anthropic.Anthropic(api_key=api_key)


def ensure_output_dir(output_dir: str) -> Path:
    """Create the output directory if it doesn't exist."""
    path = PROJECT_ROOT / output_dir
    path.mkdir(parents=True, exist_ok=True)
    return path


def validate_profile(profile: dict) -> bool:
    """Warn if the profile looks empty or unconfigured."""
    personal = profile.get("personal", {})
    name = personal.get("name", "")
    if not name or name == "Alex Rivera":
        click.echo(
            "Warning: profile.yaml appears to contain placeholder data.\n"
            "Run: python cv_agent.py --add-knowledge   to update your profile.\n",
            err=True,
        )
    return len(profile.get("knowledge_base", [])) > 0


# ── Add Knowledge ──────────────────────────────────────────────────────────────

ADD_KNOWLEDGE_PROMPT = """You are helping a user update their professional CV profile.

## Current profile index (quick navigation)
{index_yaml}

## New information the user wants to add
{user_input}

## Rules

ALL content lives in the `knowledge_base` section. Every entry has a `type` field:
- `experience` — a job or employment role
- `project` — a freelance or side project
- `course` — a course, bootcamp, or certification program
- `skill_set` — a collection of skills and tools
- `achievement` — a performance review, retrospective, or detailed achievement log

The knowledge_base stores rich, searchable records. These are NOT formatted as CV bullets; they are source material the CV generator mines when a relevant job appears.

Decide which of the three cases applies:

**Case A — Additional context for an existing entry** (the user describes more detail, achievements, or a review for a company/project already in the profile):
→ Add a `knowledge_base` entry with `type: achievement`. Set `organization` to match the existing entry exactly. Also add a matching entry to the `index`.

**Case B — Genuinely new content** (new job, new project, new skills, new certification not already in the profile):
→ Return a knowledge_base entry with the appropriate `type`. Also add a matching entry to the `index`.

**Case C — Correction or update to an existing entry** (wrong date, updated title, revised bullet):
→ Return the corrected knowledge_base YAML block for that entry and note in the comment that it REPLACES the existing one. The user will apply it manually. No index update needed.

Always:
- Return ONLY the new/corrected YAML block(s). Do not return the full profile.
- Format as valid YAML. Start directly with the section key.
- Summarize and extract; do not copy raw text verbatim.

knowledge_base entry structure (choose fields appropriate to the type):
knowledge_base:
  - id: "slug_style_id"                  # e.g. annual_review_traveloka_2025
    type: experience | project | course | skill_set | achievement
    organization: "Company / Team"
    title: "Role or entry title"
    period: "YYYY-MM to YYYY-MM"          # for experience / course / achievement
    location: "City, Country"             # for experience / course
    source: "description"                 # for achievement only (e.g. "2025 Annual Review")
    technologies: "Tech, Stack"           # for project only
    tags: [tag1, tag2, ...]               # domain tags for matching (e.g. web-performance, mobile, devops)
    skills_demonstrated: [...]            # concrete skills and tools evidenced by this record
    skills_structured:                    # for skill_set only
      programming_languages: "..."
      frameworks_tools: "..."
      concepts: "..."
    summary: "1–2 sentence overview of the overall accomplishment"
    highlights:
      - "Specific achievement, with metric where available"
    metrics:
      - "quantified result 1"

index entry structure:
index:
  - id: "slug_style_id"       # must match the knowledge_base entry id
    type: experience | project | course | skill_set | achievement
    label: "Human-readable one-liner"
    period: "optional"        # for experience / course / achievement

Return format:
---COMMENT---
(one sentence: what you added and where, or what needs manual replacement)
---YAML---
(the yaml block — include BOTH index and knowledge_base sections for Cases A and B)
"""


def add_knowledge_interactive(config: dict) -> None:
    """Interactive prompt to add new data to profile.yaml."""
    client = get_api_client()
    profile = load_profile()

    click.echo("\nWhat would you like to add to your profile?")
    click.echo("(new experience, skill, project, achievement, certification, etc.)\n")
    user_input = click.edit(
        "Describe what to add here. Be as detailed as possible.\n"
        "For experience: include company, title, dates, key achievements, and skills used.\n"
        "For skills: list the skills.\n"
        "For a project: include name, your role, what it did, and the impact.\n"
    )

    if not user_input or not user_input.strip():
        click.echo("Nothing entered. Aborting.")
        return

    # If the user didn't change the template, treat it as empty
    if "Describe what to add here." in user_input:
        click.echo("No new content detected. Aborting.")
        return

    click.echo("\nAnalyzing and structuring your input...")

    index_yaml = yaml.dump(profile.get("index", []), allow_unicode=True, sort_keys=False)
    prompt = ADD_KNOWLEDGE_PROMPT.format(
        index_yaml=index_yaml,
        user_input=user_input.strip(),
    )
    message = client.messages.create(
        model=config["model"],
        max_tokens=16000,
        messages=[{"role": "user", "content": prompt}],
    )

    response = message.content[0].text.strip()

    # Parse out the comment and YAML sections
    comment = ""
    yaml_block = ""
    if "---COMMENT---" in response and "---YAML---" in response:
        parts = response.split("---YAML---")
        comment = parts[0].replace("---COMMENT---", "").strip()
        yaml_block = parts[1].strip()
    else:
        # Fallback: treat whole response as YAML
        yaml_block = response

    # Validate it's parseable YAML
    try:
        new_data = yaml.safe_load(yaml_block)
        if not new_data:
            raise ValueError("Empty YAML")
    except Exception as e:
        click.echo(f"\nCould not parse Claude's response as YAML: {e}", err=True)
        click.echo(f"\nRaw response:\n{response}")
        return

    # Preview
    click.echo("\n" + "─" * 60)
    if comment:
        click.echo(f"Claude's interpretation: {comment}")
    click.echo("\nYAML to be appended to profile.yaml:")
    click.echo("─" * 60)
    click.echo(yaml_block)
    click.echo("─" * 60)

    if not click.confirm("\nAppend this to your profile?", default=True):
        click.echo("Aborted — nothing was saved.")
        return

    # Append to profile.yaml
    with open(PROFILE_PATH, "a") as f:
        f.write(f"\n# Added via --add-knowledge\n{yaml_block}\n")

    click.echo(f"\nProfile updated: {PROFILE_PATH}")
    if comment:
        click.echo(f"Added: {comment}")


# ── Generate CV ────────────────────────────────────────────────────────────────

def generate_cv_from_posting(job_text: str, config: dict) -> None:
    """Full pipeline: analyze → match → generate → build PDF."""
    from core.analyzer import analyze_job_posting
    from core.matcher import match_profile
    from core.generator import generate_cv
    from core.pdf_builder import build_pdf, make_output_filename

    if len(job_text.strip()) < 50:
        click.echo(
            "Error: Job description is too short (< 50 characters).\n"
            "Please provide the full job posting text.",
            err=True,
        )
        sys.exit(1)

    profile = load_profile()
    if not validate_profile(profile):
        click.echo(
            "Error: profile.yaml has no experience or skills data.\n"
            "Run: python cv_agent.py --add-knowledge",
            err=True,
        )
        sys.exit(1)

    client = get_api_client()
    output_dir = ensure_output_dir(config["output_dir"])
    model = config["model"]

    # Step 1: Analyze the job posting
    click.echo("\n[1/4] Analyzing job posting...")
    job_analysis = analyze_job_posting(job_text, model, client)
    job_title = job_analysis.get("job_title", "Role")
    company = job_analysis.get("company_name", "Company")
    click.echo(f"      Detected: {job_title} at {company}")

    # Step 2: Match profile to job
    click.echo("[2/4] Matching your profile to the role...")
    match_report = match_profile(profile, job_analysis)
    fit = match_report["overall_fit_score"]
    click.echo(f"      Profile fit score: {fit}/100")

    # Step 3: Generate tailored CV content
    click.echo("[3/4] Generating tailored CV content...")
    cv_data = generate_cv(job_analysis, match_report, profile, model, client)

    # Step 4: Build PDF
    click.echo("[4/4] Building PDF...")
    output_path = make_output_filename(job_title, company, str(output_dir))
    build_pdf(cv_data, output_path)

    # Cache cv_data as JSON so the PDF can be rebuilt without API calls
    json_path = Path(output_path).with_suffix(".json")
    json_path.write_text(json.dumps(cv_data, indent=2, ensure_ascii=False))

    click.echo(f"\nDone! CV saved to:\n  {output_path}\n  {json_path} (cached — use --rebuild-pdf to regenerate PDF)\n")


# ── CLI ────────────────────────────────────────────────────────────────────────

@click.command(context_settings={"help_option_names": ["-h", "--help"]})
@click.argument("job_posting", required=False)
@click.option(
    "--job-file",
    "-f",
    "job_file",
    type=click.Path(exists=True, readable=True),
    default=None,
    help="Path to a text file containing the job posting.",
)
@click.option(
    "--add-knowledge",
    "add_knowledge",
    is_flag=True,
    default=False,
    help="Interactively add new experience, skills, or achievements to your profile.",
)
@click.option(
    "--rebuild-pdf",
    "rebuild_json",
    type=click.Path(exists=True, readable=True),
    default=None,
    metavar="JSON",
    help="Rebuild PDF from a cached .json file without calling the API.",
)
def cli(
    job_posting: str | None,
    job_file: str | None,
    add_knowledge: bool,
    rebuild_json: str | None,
) -> None:
    """
    cv-agent — AI-powered CV generator.

    Generate a tailored CV by passing a job posting directly:

    \b
        python cv_agent.py "Senior Designer at Acme — we're looking for..."
        python cv_agent.py --job-file job.txt

    Rebuild a PDF from a cached JSON (no API call):

    \b
        python cv_agent.py --rebuild-pdf output/My_Role_Company_2026-04-08.json

    Or manage your profile:

    \b
        python cv_agent.py --add-knowledge
    """
    config = load_config()

    # ── --rebuild-pdf ──────────────────────────────────────────────────────
    if rebuild_json:
        from core.pdf_builder import build_pdf
        cv_data = json.loads(Path(rebuild_json).read_text())
        output_path = str(Path(rebuild_json).with_suffix(".pdf"))
        build_pdf(cv_data, output_path)
        click.echo(f"\nDone! PDF rebuilt from cache:\n  {output_path}\n")
        return

    # ── --add-knowledge ────────────────────────────────────────────────────
    if add_knowledge:
        add_knowledge_interactive(config)
        return

    # ── Generate from job posting ──────────────────────────────────────────
    if job_file:
        with open(job_file) as f:
            job_text = f.read()
    elif job_posting:
        # If the positional arg looks like a file path, read it automatically
        # instead of treating it as raw job text.
        p = Path(job_posting)
        if p.suffix in (".txt", ".md") or (p.exists() and p.is_file()):
            with open(p) as f:
                job_text = f.read()
        else:
            job_text = job_posting
    else:
        click.echo(click.get_current_context().get_help())
        sys.exit(0)

    generate_cv_from_posting(job_text, config)


if __name__ == "__main__":
    cli()
