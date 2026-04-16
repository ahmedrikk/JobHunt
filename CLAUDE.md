# JobHunter — AI-Powered Job Application Pipeline

## What Is This

JobHunter is an end-to-end job hunting automation system built with Python + Streamlit. It scrapes job boards (Indeed, LinkedIn, Google Jobs), evaluates fit scores, and integrates with the [career-ops](https://github.com/santifer/career-ops) agentic pipeline for ATS-optimised CV generation, offer evaluation (A-F scoring), and application tracking.

The career-ops pipeline is included as a Git submodule in `career-ops/`.

---

## Detecting the Operating System

**Detect the OS first** by checking for the presence of `C:\` paths or running `python --version` vs `python3 --version`. Windows users will typically be on PowerShell or Command Prompt; Linux/Mac users on bash/zsh. Adjust all commands in the steps below accordingly.

---

## First Run — Setup (MANDATORY)

**Before doing ANYTHING else, check if the system is set up.** Run these checks silently every time a session starts:

1. Does `venv/` exist?
2. Does `.env` exist?
3. Does `jobhunter/data/profiles/USER_PROFILE_*.md` exist (not just the TEMPLATE)?
4. Does `career-ops/cv.md` exist?
5. Does `career-ops/config/profile.yml` exist?

**If ANY of these is missing, enter onboarding mode.** Do NOT proceed with any other task until setup is complete. Guide the user step by step through the sections below.

### Step 1: Python Environment

If `venv/` does not exist:

**Linux / macOS:**
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

**Windows (PowerShell):**
```powershell
python -m venv venv
venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

> **Windows note:** If you get a PowerShell execution policy error, run this first:
> ```powershell
> Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
> ```
> If `python` is not found, make sure Python 3.10+ is installed from https://python.org and "Add Python to PATH" was checked during installation.

Then install Playwright browsers (needed for PDF generation and scraping):

**Linux / macOS:**
```bash
playwright install chromium
```

**Windows (PowerShell):**
```powershell
playwright install chromium
```

### Step 2: Environment Variables

If `.env` does not exist, create it from the template below and ask the user which LLM provider they want to use:

```env
# LLM Provider: "ollama" (local, free) or "claude" (API, paid)
LLM_PROVIDER=ollama

# Ollama config (for local LLM — used for JD cleaning, fit scoring)
OLLAMA_MODEL=gemma3
OLLAMA_BASE_URL=http://localhost:11434/v1

# Claude API config (alternative to Ollama — uncomment and fill if using Claude API)
# ANTHROPIC_API_KEY=sk-ant-...
# CLAUDE_MODEL=claude-3-5-haiku-latest
```

> **Tell the user:** "JobHunter uses a local LLM (via Ollama) by default for JD cleaning and fit scoring. This is free and runs on your machine. If you prefer to use the Claude API instead, I can configure that — you'll need an API key from Anthropic."

If the user wants Ollama, verify it's running:

**Linux / macOS:**
```bash
curl -s http://localhost:11434/api/tags | head -c 200
```

**Windows (PowerShell):**
```powershell
Invoke-RestMethod -Uri http://localhost:11434/api/tags
```

If Ollama is not installed, tell the user:
> "You need Ollama running locally. Install it from https://ollama.com — there is a native Windows installer. After installing, run `ollama pull gemma3` in PowerShell to download the model."

### Step 3: User Profile

If no `jobhunter/data/profiles/USER_PROFILE_*.md` file exists (other than the TEMPLATE), ask the user:

> "I need to create your profile. This tells the system about your experience, skills, and what you're looking for. You can either:
> 1. **Paste your CV/resume** and I'll extract everything automatically
> 2. **Tell me about yourself** — your experience, target roles, salary range — and I'll build it
> 3. **Paste your LinkedIn URL** and I'll structure what I can
>
> Which do you prefer?"

Create the file as `jobhunter/data/profiles/USER_PROFILE_{NAME}.md` using the template at `jobhunter/data/profiles/USER_PROFILE_TEMPLATE.md`. Fill in all sections from whatever the user provides.

### Step 4: Career-Ops Submodule Setup

The career-ops pipeline is the engine behind CV generation, offer evaluation, and batch processing. It lives in `career-ops/` as a Git submodule.

If `career-ops/` is empty or missing key files:

```bash
git submodule update --init --recursive
```

Then check if career-ops itself needs onboarding. The career-ops system has its own `CLAUDE.md` with detailed onboarding. **Read `career-ops/CLAUDE.md` and follow its "First Run — Onboarding" section.** The key files it needs:

1. **`career-ops/cv.md`** — The user's canonical CV in markdown. If a user profile was created in Step 3, generate this from it. The format should be clean markdown with: Summary, Experience (reverse chronological with metrics), Projects, Education, Skills.

2. **`career-ops/config/profile.yml`** — Copy from `career-ops/config/profile.example.yml` and fill in: full name, email, location, timezone, target roles, salary target, archetypes.

3. **`career-ops/modes/_profile.md`** — Copy from `career-ops/modes/_profile.template.md`. This holds the user's personalised evaluation criteria, narrative framing, and deal-breakers. Populate it from what the user shared in Step 3.

4. **`career-ops/portals.yml`** — Copy from `career-ops/templates/portals.example.yml`. Update `title_filter.positive` to match the user's target roles.

5. **`career-ops/data/applications.md`** — Create if missing:
```markdown
# Applications Tracker

| # | Date | Company | Role | Score | Status | PDF | Report | Notes |
|---|------|---------|------|-------|--------|-----|--------|-------|
```

### Step 5: Career-Ops Dependencies

Career-ops uses Node.js for PDF generation and utilities. Ensure Node.js 18+ is installed (https://nodejs.org).

**Linux / macOS:**
```bash
cd career-ops && npm install && cd ..
```

**Windows (PowerShell):**
```powershell
cd career-ops; npm install; cd ..
```

> **Windows — IMPORTANT — `batch-runner.sh` requires a bash shell.** The career-ops batch runner is a bash script (`career-ops/batch/batch-runner.sh`). On Windows, it requires one of:
> - **Git Bash** (ships with Git for Windows — https://git-scm.com/downloads) ✅ Recommended
> - **WSL2** (Windows Subsystem for Linux — installs Ubuntu inside Windows)
>
> **Tell the user:** "The career-ops batch runner uses a bash script. On Windows this requires Git Bash or WSL2 to be installed. Do you have either? If not, I recommend installing Git for Windows from https://git-scm.com — it includes Git Bash which is all you need."
>
> After confirming Git Bash is available, the `careerops_trigger.py` will automatically call the script via `bash` prefix. No additional changes are needed — the system detects Windows and launches the script correctly via Git Bash.

### Step 6: Confirmation

Once everything is set up, confirm:

> "You're all set! Here's what you can do:
>
> **Dashboard (GUI):**
> ```bash
> streamlit run jobhunter/app.py
> ```
> - Search jobs across Indeed, LinkedIn, and Google Jobs
> - Paste any job description to run the full Career-Ops pipeline
> - View evaluation reports, scores, and download tailored CVs
> - Track your entire application pipeline
>
> **CLI:**
> ```bash
> python -m jobhunter.main search --query 'Senior ML Engineer' --location 'Remote'
> python -m jobhunter.main pipeline
> ```
>
> **Career-Ops (direct):**
> - Paste a job URL or JD here and I'll evaluate it (A-F scoring + tailored CV + report)
> - Run `career-ops scan` to search 45+ company portals
>
> Everything is customisable — just ask me to change anything."

---

## Architecture Overview

```
JobApplication/
├── jobhunter/                 # Core Python application
│   ├── app.py                 # Streamlit entry point
│   ├── config.py              # All configuration + paths
│   ├── database.py            # SQLite ORM (jobs, applications, hiring managers)
│   ├── llm_client.py          # LLM abstraction (Ollama / Claude API)
│   ├── careerops_trigger.py   # Bridge to career-ops batch runner
│   ├── tailor.py              # Resume tailoring engine
│   ├── profile_loader.py      # User profile parser
│   ├── main.py                # CLI entry point
│   ├── scrapers/              # Indeed, LinkedIn, Google Jobs scrapers
│   ├── enrichment/            # Hiring manager discovery
│   ├── pages/                 # Streamlit multi-page app
│   │   ├── 1_Dashboard.py     # Overview + manual JD processing + reports
│   │   ├── 2_Search.py        # Job search across platforms
│   │   ├── 3_Pipeline.py      # Application pipeline management
│   │   ├── 4_Review.py        # Job review + Career-Ops integration
│   │   ├── 5_Analytics.py     # Application analytics
│   │   └── 6_Settings.py      # User and system settings
│   ├── data/                  # User data (gitignored)
│   │   ├── profiles/          # User profiles
│   │   └── output/            # Generated resumes and PDFs
│   ├── database/              # SQLite database (gitignored)
│   └── templates/             # HTML CV template
├── career-ops/                # Git submodule — agentic pipeline
│   ├── CLAUDE.md              # Career-ops own agent instructions
│   ├── cv.md                  # Canonical CV (user fills)
│   ├── config/                # Profile and settings
│   ├── modes/                 # Evaluation modes (oferta, contacto, deep, etc.)
│   ├── batch/                 # Batch processing runner
│   ├── reports/               # Generated evaluation reports
│   ├── output/                # Generated PDFs
│   └── ...                    # See career-ops/CLAUDE.md for full details
├── requirements.txt           # Python dependencies
├── .env                       # Environment config (gitignored)
└── .gitignore
```

---

## Key Configuration

All paths are resolved dynamically in `jobhunter/config.py`. No hardcoded absolute paths.

| Variable | Source | Default | Purpose |
|----------|--------|---------|---------|
| `LLM_PROVIDER` | `.env` | `claude` | Which LLM backend (`ollama` or `claude`) |
| `OLLAMA_MODEL` | `.env` | `gemma4` | Local model name |
| `OLLAMA_BASE_URL` | `.env` | `http://localhost:11434/v1` | Ollama API endpoint |
| `CLAUDE_MODEL` | `.env` | `claude-3-5-haiku-latest` | Claude API model |
| `ANTHROPIC_API_KEY` | `.env` | — | Claude API key (required if using Claude) |
| `CAREER_OPS_DIR` | `.env` | `./career-ops` | Path to career-ops directory |

---

## How The Pipeline Works

1. **Discover jobs** — Scrape Indeed/LinkedIn/Google Jobs via the Search page or CLI
2. **Evaluate fit** — Local LLM scores each job against the user's profile
3. **Deep evaluation** — Career-Ops pipeline runs full A-F block evaluation with Claude
4. **Generate CV** — ATS-optimised PDF tailored to the specific JD
5. **Track applications** — Dashboard shows all statuses, scores, and reports

### Manual JD Processing (Dashboard)

The Dashboard has a **"Process Job Manually"** section. Users can paste a raw JD with title and company to trigger the full career-ops pipeline without needing to scrape a URL.

### Career-Ops Integration

The career-ops pipeline is triggered via `careerops_trigger.py`. It:
1. Cleans the JD using the local LLM
2. Saves it to a temp file for the batch runner
3. Queues the job in `career-ops/batch/batch-input.tsv`
4. Launches `career-ops/batch/batch-runner.sh` in the background
5. The Review page (`4_Review.py`) shows live progress, logs, and results

**IMPORTANT:** The batch runner requires `claude` CLI (Claude Code) to be installed and authenticated. It executes `claude -p` workers for each job evaluation. This is the career-ops core engine and requires a Claude Max subscription or API access.

---

## Conventions

- **Database:** SQLite at `jobhunter/database/jobs.db`
- **Profiles:** Markdown files in `jobhunter/data/profiles/USER_PROFILE_{NAME}.md`
- **Generated output:** PDFs and markdown in `jobhunter/data/output/` (gitignored)
- **Career-ops reports:** `career-ops/reports/{###}-{company-slug}-{date}.md`
- **Career-ops CVs:** `career-ops/output/{company-slug}-cv.pdf`
- **All user data is gitignored.** Only code and templates are tracked.

---

## Ethical Use

This system is designed for **quality, not quantity**. The goal is to help find and apply to roles where there is a genuine match — not to spam companies.

- **NEVER submit an application without the user reviewing it first.**
- **Strongly discourage low-fit applications.** If a score is below 60% (JobHunter) or 4.0/5 (career-ops), recommend against applying.
- **Quality over speed.** 5 well-targeted applications beats 50 generic ones.

---

## Troubleshooting

### Linux / macOS

| Problem | Solution |
|---------|----------|
| `ModuleNotFoundError` | Activate venv: `source venv/bin/activate` |
| Streamlit won't start | Run from project root: `streamlit run jobhunter/app.py` |
| Career-Ops fails | Check `claude` CLI is installed: `claude --version` |
| Ollama not responding | Start it: `ollama serve`, pull model: `ollama pull gemma3` |
| PDF generation fails | `playwright install chromium` |
| Submodule empty | `git submodule update --init --recursive` |
| Database locked | Stop all Streamlit instances and retry |

### Windows

| Problem | Solution |
|---------|----------|
| `python3` not found | Use `python` instead; ensure Python is in PATH |
| PowerShell execution policy error | Run: `Set-ExecutionPolicy RemoteSigned -Scope CurrentUser` |
| `venv\Scripts\Activate.ps1` blocked | Same as above, or use `venv\Scripts\activate.bat` in CMD |
| `ModuleNotFoundError` | Activate venv: `venv\Scripts\Activate.ps1` (PowerShell) or `venv\Scripts\activate.bat` (CMD) |
| Streamlit won't start | Ensure venv is active, then: `streamlit run jobhunter/app.py` |
| `batch-runner.sh` fails | Install Git for Windows (includes Git Bash): https://git-scm.com |
| `bash: command not found` | Add Git Bash to PATH or run scripts explicitly via `"C:\Program Files\Git\bin\bash.exe"` |
| Ollama not responding | Open Ollama from system tray or run `ollama serve` in a separate terminal |
| PDF generation fails | `playwright install chromium` in an activated venv PowerShell |
| `npm` not found | Install Node.js 18+ from https://nodejs.org (choose LTS) |
| Submodule empty | `git submodule update --init --recursive` (run in Git Bash or PowerShell) |
| Long path errors | Enable long paths in Windows: `git config --global core.longpaths true` |
| Database locked | Close all open Streamlit browser tabs and terminal sessions, then retry |
