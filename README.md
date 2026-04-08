# cv-agent

An AI-powered CLI tool that generates a tailored CV for each job application using Claude.

## How it works

1. You paste a job posting (or pass a file)
2. Claude analyzes the role — extracts title, company, required skills, keywords
3. Your profile is matched against those requirements
4. Claude rewrites and prioritizes your experience to fit the role
5. A clean PDF is generated and saved to `output/`

---

## Setup

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Set your Anthropic API key

```bash
export ANTHROPIC_API_KEY=your_key_here
```

Get a key at [console.anthropic.com](https://console.anthropic.com).

### 3. Set up your profile

Copy the example profile and fill in your own data:

```bash
cp profile.example.yaml profile.yaml
```

Then edit `profile.yaml` directly, or use the interactive tool to add entries one at a time:

```bash
python cv_agent.py --add-knowledge
```

> `profile.yaml` is git-ignored — your personal data stays local.

---

## Usage

### Generate a CV from a job posting

Paste the job description directly:

```bash
python cv_agent.py "Senior Product Designer at Gojek — we're looking for a designer who..."
```

Or pass a text file:

```bash
python cv_agent.py --job-file job.txt
```

Output is saved to `output/` with the filename format:
```
Senior_Product_Designer_Gojek_2025-06-01.pdf
```

---

### Add new experience / skills to your profile

```bash
python cv_agent.py --add-knowledge
```

This opens an editor where you describe what to add. Claude will structure it into YAML and append it to `profile.yaml` after your confirmation.

---

### Help

```bash
python cv_agent.py --help
```

---

## Project structure

```
cv-agent/
├── cv_agent.py              # CLI entry point
├── profile.example.yaml     # Template — copy to profile.yaml to get started
├── profile.yaml             # Your profile (git-ignored, not committed)
├── config.yaml              # Model and output dir
├── requirements.txt
├── core/
│   ├── analyzer.py          # Job posting → structured JSON via Claude
│   ├── matcher.py           # Scores knowledge_base entries against job requirements
│   ├── generator.py         # Tailored CV content via Claude
│   └── pdf_builder.py       # Builds the final PDF with ReportLab
└── output/                  # Generated CVs and cached JSON (git-ignored)
```

### Profile format

`profile.yaml` uses a `knowledge_base`-centric format. All content — experience, projects, courses, and skills — lives as typed entries in `knowledge_base`. A lightweight `index` section helps the AI navigate quickly.

```yaml
personal:    # name, contact, links
education:   # degrees
index:       # one-liner per KB entry (id, type, label, period)
knowledge_base:
  - id: "acme_corp_se2_2022"
    type: experience       # experience | project | course | skill_set | achievement
    organization: "Acme Corp"
    ...
```

See `profile.example.yaml` for a full annotated example with all entry types.

## Configuration

Edit `config.yaml` to change defaults:

```yaml
model: claude-opus-4-5  # Claude model to use
output_dir: output      # Where PDFs are saved
```

## Extending

- **Custom PDF layout**: Edit `core/pdf_builder.py` — the `build_pdf()` function is self-contained
- **Different prompts**: Edit the prompt constants in `core/analyzer.py` and `core/generator.py`
- **More profile sections**: Add a new `type` to `knowledge_base` entries and update the generator prompt's return schema
