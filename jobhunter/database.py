import sqlite3
import logging
from typing import Dict, Any, List, Optional
from jobhunter.config import DB_PATH

logger = logging.getLogger(__name__)

def get_connection():
    """Returns a connection context manager to the SQLite database."""
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    """Initializes the database schema."""
    with get_connection() as conn:
        cursor = conn.cursor()
        
        # Hiring Managers Table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS hiring_managers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT,
                title TEXT,
                company TEXT,
                linkedin_url TEXT,
                email TEXT,
                connection_degree INTEGER
            )
        ''')
        
        # Jobs Table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS jobs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                source TEXT,
                external_id TEXT,
                title TEXT,
                company TEXT,
                location TEXT,
                salary_min INTEGER,
                salary_max INTEGER,
                description TEXT,
                apply_url TEXT,
                posted_date TEXT,
                discovered_date TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                status TEXT,
                fit_score INTEGER,
                positioning_used TEXT,
                hiring_manager_id INTEGER,
                tailored_resume_path TEXT,
                outreach_email TEXT,
                outreach_linkedin TEXT,
                evaluation_data TEXT,
                notes TEXT,
                FOREIGN KEY (hiring_manager_id) REFERENCES hiring_managers(id)
            )
        ''')
        
        # Applications Table
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS applications (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                job_id INTEGER,
                user_id TEXT,
                applied_date TIMESTAMP,
                method TEXT,
                response_date TIMESTAMP,
                response_type TEXT,
                notes TEXT,
                FOREIGN KEY (job_id) REFERENCES jobs(id)
            )
        ''')
        
        conn.commit()
    logger.info("Database initialized with latest schema.")

def get_pipeline_stats(user: str) -> Dict[str, int]:
    """Returns application pipeline stats for the given user."""
    # Since jobs are user-specific via applications or directly, we will just count global for MVP or join if user_id was directly on jobs. 
    # For now, we will aggregate all jobs based on their statuses as the MVP
    stats = {
        "discovered": 0,
        "ready": 0,
        "applied": 0,
        "responses": 0,
        "interviews": 0
    }
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT status, COUNT(*) as count FROM jobs GROUP BY status")
        for row in cursor.fetchall():
            status = str(row['status']).lower() if row['status'] else "discovered"
            if status in stats:
                stats[status] += row['count']
            else:
                stats["discovered"] += row['count']
                
        # For interviews/responses, maybe they are in applications table
        cursor.execute("SELECT response_type, COUNT(*) as count FROM applications GROUP BY response_type")
        for row in cursor.fetchall():
            rtype = str(row['response_type']).lower() if row['response_type'] else ""
            if rtype == "interview":
                stats["interviews"] += row['count']
            elif rtype:
                stats["responses"] += row['count']
                
    return stats

def get_high_priority_jobs(user: str, min_score: int = 75) -> List[sqlite3.Row]:
    """Returns a list of high priority jobs with score >= min_score."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM jobs WHERE fit_score >= ? ORDER BY fit_score DESC LIMIT 10", (min_score,))
        return cursor.fetchall()

def get_job(job_id: int) -> Optional[sqlite3.Row]:
    """Returns details for a specific job."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM jobs WHERE id = ?", (job_id,))
        return cursor.fetchone()

def get_all_jobs(status: str = None, min_score: int = 0, sort_by: str = "score", older_than_hours: int = None) -> List[sqlite3.Row]:
    """Returns all jobs, optionally filtered by status, minimum fit score, and age.

    Args:
        status: Filter by status (e.g., 'discovered', 'ready')
        min_score: Minimum fit score
        sort_by: Sort order - 'score' (desc), 'latest' (newest first), 'oldest' (oldest first)
        older_than_hours: Only include jobs posted within this many hours (None = show all)
    """
    with get_connection() as conn:
        cursor = conn.cursor()

        # Build WHERE clause
        where_parts = ["(fit_score IS NULL OR fit_score >= ?)"]
        params = [min_score]

        if status:
            where_parts.append("LOWER(status) = ?")
            params.append(status.lower())

        if older_than_hours is not None:
            where_parts.append("discovered_date >= datetime('now', '-' || ? || ' hours')")
            params.append(older_than_hours)

        where_clause = " AND ".join(where_parts)

        # Build ORDER BY clause
        order_by = "discovered_date DESC"  # default: latest first
        if sort_by == "score":
            order_by = "fit_score DESC, discovered_date DESC"
        elif sort_by == "oldest":
            order_by = "discovered_date ASC"

        query = f"SELECT * FROM jobs WHERE {where_clause} ORDER BY {order_by}"
        cursor.execute(query, params)
        return cursor.fetchall()


def get_jobs_by_status(status: str) -> List[sqlite3.Row]:
    """Returns jobs matching a specific status."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM jobs WHERE LOWER(status) = ? ORDER BY discovered_date DESC", (status.lower(),))
        return cursor.fetchall()


def update_job_status(job_id: int, status: str) -> None:
    """Updates the status of a job."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("UPDATE jobs SET status = ? WHERE id = ?", (status, job_id))
        conn.commit()


def get_hiring_manager(manager_id: int) -> Optional[sqlite3.Row]:
    """Returns details for a specific hiring manager."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM hiring_managers WHERE id = ?", (manager_id,))
        return cursor.fetchone()


def job_exists(external_id: str, source: str) -> bool:
    """Checks if a job with the given external_id and source already exists."""
    if not external_id:
        return False
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT 1 FROM jobs WHERE external_id = ? AND source = ? LIMIT 1",
            (external_id, source)
        )
        return cursor.fetchone() is not None


def insert_job(job_data: Dict[str, Any]) -> int:
    """Inserts a new job and returns its ID."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO jobs (source, external_id, title, company, location, salary_min, salary_max,
                              description, apply_url, posted_date, status, fit_score, notes)
            VALUES (:source, :external_id, :title, :company, :location, :salary_min, :salary_max,
                    :description, :apply_url, :posted_date, :status, :fit_score, :notes)
        """, {
            "source":      job_data.get("source", "manual"),
            "external_id": job_data.get("external_id", ""),
            "title":       job_data.get("title", ""),
            "company":     job_data.get("company", ""),
            "location":    job_data.get("location", ""),
            "salary_min":  job_data.get("salary_min"),
            "salary_max":  job_data.get("salary_max"),
            "description": job_data.get("description", ""),
            "apply_url":   job_data.get("apply_url", ""),
            "posted_date": job_data.get("posted_date", ""),
            "status":      job_data.get("status", "discovered"),
            "fit_score":   job_data.get("fit_score"),
            "notes":       job_data.get("notes", ""),
        })
        conn.commit()
        return cursor.lastrowid


def update_fit_score(job_id: int, score: int) -> None:
    """Updates the fit_score for a job."""
    with get_connection() as conn:
        conn.execute("UPDATE jobs SET fit_score = ? WHERE id = ?", (score, job_id))
        conn.commit()


def delete_job(job_id: int) -> None:
    """Deletes a job by ID."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM jobs WHERE id = ?", (job_id,))
        conn.commit()


def delete_jobs_bulk(job_ids: List[int]) -> int:
    """Deletes multiple jobs by IDs. Returns count of deleted jobs."""
    if not job_ids:
        return 0
    with get_connection() as conn:
        cursor = conn.cursor()
        placeholders = ",".join("?" * len(job_ids))
        cursor.execute(f"DELETE FROM jobs WHERE id IN ({placeholders})", job_ids)
        conn.commit()
        return cursor.rowcount


def insert_hiring_manager(manager_data: Dict[str, Any]) -> int:
    """Inserts a new hiring manager and returns their ID."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("""
            INSERT INTO hiring_managers (name, title, company, linkedin_url, email, connection_degree)
            VALUES (:name, :title, :company, :linkedin_url, :email, :connection_degree)
        """, {
            "name":              manager_data.get("name", ""),
            "title":             manager_data.get("title", ""),
            "company":           manager_data.get("company", ""),
            "linkedin_url":      manager_data.get("linkedin_url", ""),
            "email":             manager_data.get("email"),
            "connection_degree": manager_data.get("connection_degree"),
        })
        conn.commit()
        return cursor.lastrowid


def link_hiring_manager(job_id: int, manager_id: int) -> None:
    """Links a hiring manager to a job."""
    with get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute(
            "UPDATE jobs SET hiring_manager_id = ? WHERE id = ?",
            (manager_id, job_id)
        )
        conn.commit()


def get_analytics_data() -> Dict[str, Any]:
    """Returns aggregated analytics for the analytics page."""
    data: Dict[str, Any] = {
        "funnel": {},
        "by_source": {},
        "score_distribution": [],
        "top_companies": [],
        "recent": [],
    }
    with get_connection() as conn:
        cursor = conn.cursor()

        # Status funnel
        cursor.execute("SELECT LOWER(status) as s, COUNT(*) as c FROM jobs GROUP BY LOWER(status)")
        for row in cursor.fetchall():
            data["funnel"][row["s"] or "discovered"] = row["c"]

        # Source breakdown
        cursor.execute("SELECT source, COUNT(*) as c FROM jobs GROUP BY source")
        for row in cursor.fetchall():
            data["by_source"][row["source"] or "unknown"] = row["c"]

        # Score distribution
        cursor.execute("SELECT fit_score FROM jobs WHERE fit_score IS NOT NULL")
        data["score_distribution"] = [row["fit_score"] for row in cursor.fetchall()]

        # Top companies applied to
        cursor.execute("""
            SELECT company, COUNT(*) as c FROM jobs
            WHERE LOWER(status) IN ('applied','interview','offer','rejected')
            GROUP BY company ORDER BY c DESC LIMIT 10
        """)
        data["top_companies"] = [(row["company"], row["c"]) for row in cursor.fetchall()]

        # Recent 7 days
        cursor.execute("""
            SELECT DATE(discovered_date) as day, COUNT(*) as c
            FROM jobs
            WHERE discovered_date >= DATE('now','-7 days')
            GROUP BY DATE(discovered_date)
            ORDER BY day
        """)
        data["recent"] = [(row["day"], row["c"]) for row in cursor.fetchall()]

    return data


if __name__ == "__main__":
    init_db()
