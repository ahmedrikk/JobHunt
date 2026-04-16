import os
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables (e.g. API keys) from .env file
load_dotenv()

# LLM Configuration
LLM_PROVIDER = os.getenv("LLM_PROVIDER", "claude") # Options: "claude", "ollama", "minimax"
CLAUDE_MODEL = os.getenv("CLAUDE_MODEL", "claude-3-5-haiku-latest")
OLLAMA_MODEL = os.getenv("OLLAMA_MODEL", "gemma4")
OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434/v1")

# Paths
BASE_DIR = Path(__file__).resolve().parent.parent
JOBHUNTER_DIR = BASE_DIR / "jobhunter"
DATA_DIR = JOBHUNTER_DIR / "data"
PROFILES_DIR = DATA_DIR / "profiles"
OUTPUT_DIR = DATA_DIR / "output"
DB_DIR = JOBHUNTER_DIR / "database"
CAREER_OPS_DIR = Path(os.getenv("CAREER_OPS_DIR", str(BASE_DIR / "career-ops")))

# Ensure essential directories exist
os.makedirs(PROFILES_DIR, exist_ok=True)
os.makedirs(OUTPUT_DIR, exist_ok=True)
os.makedirs(DB_DIR, exist_ok=True)

DB_PATH = DB_DIR / "jobs.db"
ACTIVE_USER_FILE = PROFILES_DIR / "active_user.txt"

def get_active_user() -> str:
    """Returns the name of the currently active user (lowercase)"""
    if ACTIVE_USER_FILE.exists():
        return ACTIVE_USER_FILE.read_text().strip().lower()
    return ""

def set_active_user(user_name: str) -> None:
    """Sets the active user by name"""
    ACTIVE_USER_FILE.write_text(user_name.lower())
