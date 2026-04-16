import os
import subprocess
import logging
from typing import Optional
from pathlib import Path

from jobhunter.database import get_job, update_job_status
from jobhunter.llm_client import generate_completion
from jobhunter.config import CAREER_OPS_DIR, DATA_DIR

logger = logging.getLogger(__name__)

BATCH_DIR = CAREER_OPS_DIR / "batch"
BATCH_INPUT_TSV = BATCH_DIR / "batch-input.tsv"
BATCH_RUNNER = BATCH_DIR / "batch-runner.sh"

CAREER_OPS_LOG = DATA_DIR / "careerops_last_run.log"


def get_batch_status(job_id: int) -> dict:
    """Returns the current batch processing status for a given job_id."""
    state_file = BATCH_DIR / "batch-state.tsv"
    lock_file = BATCH_DIR / "batch-runner.pid"

    # Check if batch-runner process is alive
    is_running = False
    if lock_file.exists():
        try:
            pid = int(lock_file.read_text().strip())
            os.kill(pid, 0)  # Signal 0 = check existence only
            is_running = True
        except (ValueError, OSError):
            is_running = False

    status = "none"
    score = None
    report_num = None

    if state_file.exists():
        for line in state_file.read_text(encoding="utf-8").splitlines()[1:]:
            if line.strip():
                parts = line.split("\t")
                if parts and parts[0] == str(job_id):
                    status = parts[2] if len(parts) > 2 else "unknown"
                    report_num = parts[5] if len(parts) > 5 and parts[5] not in ("-", "") else None
                    score = parts[6] if len(parts) > 6 and parts[6] not in ("-", "") else None
                    break

    # If no state entry but runner is active, treat it as processing
    if status == "none" and is_running:
        status = "processing"

    return {
        "is_running": is_running,
        "status": status,   # none | processing | completed | failed
        "score": score,
        "report_num": report_num,
    }


def get_recent_career_ops_runs(limit: int = 10) -> list:
    """Returns the most recent jobs processed by career-ops from batch-state.tsv."""
    state_file = BATCH_DIR / "batch-state.tsv"
    runs = []
    
    if state_file.exists():
        lines = state_file.read_text(encoding="utf-8").splitlines()
        # skip header
        for line in reversed(lines[1:]):
            if line.strip():
                parts = line.split("\t")
                if len(parts) >= 6:
                    job_id = parts[0]
                    url = parts[1]
                    status = parts[2]
                    report_num = parts[5] if parts[5] not in ("-", "") else None
                    score = parts[6] if len(parts) > 6 and parts[6] not in ("-", "") else None
                    runs.append({
                        "job_id": int(job_id) if job_id.isdigit() else job_id,
                        "url": url,
                        "status": status,
                        "report_num": report_num,
                        "score": score
                    })
                    if len(runs) >= limit:
                        break
                        
    return runs



def get_log_tail(n_lines: int = 30) -> str:
    """Returns the last n_lines from the career-ops run log."""
    if not CAREER_OPS_LOG.exists():
        return "No log output yet."
    try:
        lines = CAREER_OPS_LOG.read_text(encoding="utf-8", errors="replace").splitlines()
        return "\n".join(lines[-n_lines:]) if lines else "Log is empty."
    except Exception as e:
        return f"Error reading log: {e}"


def parse_report_scores(report_num: str) -> dict:
    """Parses the dimension scores from a career-ops report .md file.
    Returns a dict like: {"global": 4.7, "match": 5.0, "comp": 3.5, ...}
    """
    reports_dir = CAREER_OPS_DIR / "reports"
    matches = list(reports_dir.glob(f"{report_num}-*.md"))
    if not matches:
        return {}

    try:
        text = matches[0].read_text(encoding="utf-8", errors="replace")
    except Exception:
        return {}

    import re
    scores = {}

    # Mapping of label patterns → short key
    # Labels wrapped in (?:...) so alternation | doesn't break the outer capture group
    patterns = [
        (r"Match\s+con\s+CV|CV\s+Match",           "match"),
        (r"Alineaci[oó]n\s+North\s+Star|North\s+Star", "north_star"),
        (r"Comp(?:ensaci[oó]n)?",                   "comp"),
        (r"Se[nñ]ales\s+culturales|Cultural",        "culture"),
        (r"Legitimacy|Legitimidad",                  "legitimacy"),
        (r"GLOBAL|Global",                           "global"),
    ]

    # Match table rows like:
    #   | **Match con CV** | 5/5 | ...
    #   | **GLOBAL** | **4.7/5** | ...   ← value itself may be bolded
    for label_re, key in patterns:
        m = re.search(
            r"\|\s*\*{0,2}(?:" + label_re + r")\*{0,2}\s*\|\s*\*{0,2}([0-9]+(?:\.[0-9]+)?)\*{0,2}/5",
            text, re.IGNORECASE
        )
        if m:
            try:
                scores[key] = float(m.group(1))
            except (ValueError, TypeError):
                pass

    return scores


def clean_job_description(raw_jd: str, job_title: str) -> Optional[str]:
    """Uses the configured LLM (Gemma 4 via Ollama) to clean up raw HTML text into a clean JD."""
    system_prompt = (
        "You are a helpful assistant. Clean this raw scraped web text and output ONLY the pure, clean job description. "
        "Remove all navigation links, footer text, ads, and irrelevant boilerplate. "
        "Preserve all actual requirements, responsibilities, salary info, and company context."
    )
    user_prompt = f"JOB TITLE: {job_title}\n\nRAW TEXT:\n{raw_jd[:4000]}"
    
    cleaned = generate_completion(system_prompt, user_prompt)
    if not cleaned:
        # Fallback to the raw text if LLM fails
        return raw_jd.strip()
    return cleaned.strip()

def reset_batch_status(job_id: int) -> None:
    """Removes the job from batch-state.tsv to force a rerun if it exists."""
    state_file = BATCH_DIR / "batch-state.tsv"
    if not state_file.exists():
        return

    try:
        lines = state_file.read_text(encoding="utf-8").splitlines()
        if not lines:
            return
            
        header = lines[0]
        # Skip header and filter out the line with the matching ID
        new_lines = [header]
        for line in lines[1:]:
            if line.strip():
                parts = line.split("\t")
                if parts and parts[0] != str(job_id):
                   new_lines.append(line)
        
        state_file.write_text("\n".join(new_lines) + "\n", encoding="utf-8")
        logger.info(f"Reset batch state for job {job_id}")
    except Exception as e:
        logger.error(f"Failed to reset batch status: {e}")

def trigger_career_ops(job_id: int) -> bool:
    """Readies a job from the DB, queues it, and triggers career-ops batch-runner."""
    job = get_job(job_id)
    if not job:
        logger.error(f"Job {job_id} not found.")
        return False
    
    url = job["apply_url"] or f"local:db:job:{job_id}"
    source = job["source"] or "manual"
    notes = job["company"] or ""
    
    # 1. Clean the JD using LLM
    logger.info(f"Cleaning JD for job {job_id}...")
    clean_jd = clean_job_description(job["description"] or "", job["title"] or "")
    
    # 2. Save JD perfectly where batch-runner.sh expects it
    jd_filepath = Path(f"/tmp/batch-jd-{job_id}.txt")
    with open(jd_filepath, "w", encoding="utf-8") as f:
        f.write(f"# {job['title']} at {job['company']}\n\n")
        f.write(clean_jd)
        
    logger.info(f"Cleaned JD saved to {jd_filepath}")
    
    # 3. Handle Queueing (Prevent duplicates and reset status)
    if not BATCH_INPUT_TSV.exists():
        with open(BATCH_INPUT_TSV, "w", encoding="utf-8") as f:
            f.write("id\turl\tsource\tnotes\n")
            
    # Check if already in queue
    input_lines = BATCH_INPUT_TSV.read_text(encoding="utf-8").splitlines()
    exists = False
    new_input_lines = [input_lines[0]] if input_lines else ["id\turl\tsource\tnotes"]
    
    for line in input_lines[1:]:
        if line.strip():
            parts = line.split("\t")
            if parts and parts[0] == str(job_id):
                exists = True
                # Replace with fresh info
                new_input_lines.append(f"{job_id}\t{url}\t{source}\t{notes}")
            else:
                new_input_lines.append(line)
                
    if not exists:
        new_input_lines.append(f"{job_id}\t{url}\t{source}\t{notes}")
        
    BATCH_INPUT_TSV.write_text("\n".join(new_input_lines) + "\n", encoding="utf-8")
    
    # Crucial: Reset status in batch-state.tsv so runner doesn't skip it
    reset_batch_status(job_id)
    
    # 4. Trigger the runner asynchronously
    logger.info("Executing career-ops batch-runner...")
    log_path = CAREER_OPS_LOG

    try:
        log_file = open(log_path, "a", encoding="utf-8")
        log_file.write(f"\n--- TRIGGERED BY JOBHUNTER FOR JOB {job_id} ({job['company']}) ---\n")
        log_file.flush()

        import platform
        if platform.system() == "Windows":
            # On Windows, the .sh script needs Git Bash or WSL to run.
            # Search common Git Bash install locations first.
            git_bash_candidates = [
                r"C:\Program Files\Git\bin\bash.exe",
                r"C:\Program Files (x86)\Git\bin\bash.exe",
            ]
            bash_exe = next((p for p in git_bash_candidates if Path(p).exists()), None)

            if bash_exe:
                cmd = [bash_exe, str(BATCH_RUNNER)]
                logger.info(f"Windows: launching via Git Bash at {bash_exe}")
            else:
                # Fallback: try WSL
                cmd = ["wsl", "bash", str(BATCH_RUNNER)]
                logger.warning("Git Bash not found; falling back to WSL. "
                               "Install Git for Windows from https://git-scm.com for best results.")

            process = subprocess.Popen(
                cmd,
                cwd=str(CAREER_OPS_DIR),
                stdout=log_file,
                stderr=log_file,
                stdin=subprocess.DEVNULL,
                creationflags=subprocess.CREATE_NEW_PROCESS_GROUP,  # Windows equivalent of new session
            )
        else:
            process = subprocess.Popen(
                [str(BATCH_RUNNER)],
                cwd=str(CAREER_OPS_DIR),
                stdout=log_file,
                stderr=log_file,
                stdin=subprocess.DEVNULL,
                start_new_session=True,
            )

        logger.info(f"Batch runner launched with PID {process.pid}. Logs: {log_path}")
        return True
    except Exception as e:
        logger.error(f"Failed to trigger batch-runner: {e}")
        return False
