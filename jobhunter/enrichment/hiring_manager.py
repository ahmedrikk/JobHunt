"""
Hiring Manager Finder — enriches LinkedIn jobs with hiring manager details.

Uses the LinkedInScraper's Playwright-based get_job_poster() to discover
who posted each LinkedIn job, then saves the manager to the database and
links them to the job.

CLI only — Playwright is incompatible with Streamlit's asyncio loop.
"""

import logging
from typing import Dict, List, Optional

from jobhunter.database import (
    get_job,
    insert_hiring_manager,
    link_hiring_manager,
)
from jobhunter.scrapers.linkedin_scraper import LinkedInScraper

logger = logging.getLogger(__name__)


class HiringManagerFinder:
    """Finds and persists hiring managers for LinkedIn job posts."""

    MAX_PER_SESSION = 40  # LinkedIn rate-limit safety

    def __init__(self, deal_breakers: Optional[List[str]] = None):
        self._scraper = LinkedInScraper(deal_breakers=deal_breakers)
        self._session_ready = False

    def _ensure_session(self) -> bool:
        """Lazy-init Playwright session."""
        if not self._session_ready:
            self._session_ready = self._scraper.ensure_session(headless=False)
        return self._session_ready

    def find_from_job_post(self, job_id: int) -> Optional[Dict[str, str]]:
        """
        Look up the hiring manager for a single job.

        Skips non-LinkedIn jobs. Returns the manager dict or None.
        """
        job = get_job(job_id)
        if not job:
            logger.warning("Job %d not found in database.", job_id)
            return None

        if job["source"] != "linkedin":
            logger.debug("Job %d is not from LinkedIn (source=%s), skipping.", job_id, job["source"])
            return None

        if job["hiring_manager_id"]:
            logger.debug("Job %d already has a hiring manager.", job_id)
            return None

        apply_url = job["apply_url"]
        if not apply_url:
            return None

        if not self._ensure_session():
            logger.error("Cannot connect to LinkedIn. Aborting.")
            return None

        manager_data = self._scraper.get_job_poster(apply_url)
        if not manager_data:
            return None

        # Add company from the job record
        manager_data["company"] = job["company"] or ""

        # Persist
        manager_id = insert_hiring_manager(manager_data)
        link_hiring_manager(job_id, manager_id)

        logger.info(
            "Found hiring manager for job %d: %s (%s)",
            job_id, manager_data["name"], manager_data.get("title", ""),
        )
        return manager_data

    def enrich_batch(self, job_ids: List[int]) -> Dict[str, int]:
        """
        Enrich a batch of jobs with hiring manager info.

        Processes up to MAX_PER_SESSION jobs to respect LinkedIn rate limits.

        Returns:
            Dict with keys: processed, found, skipped.
        """
        stats = {"processed": 0, "found": 0, "skipped": 0}

        for job_id in job_ids[:self.MAX_PER_SESSION]:
            result = self.find_from_job_post(job_id)
            stats["processed"] += 1
            if result:
                stats["found"] += 1
            else:
                stats["skipped"] += 1

        remaining = len(job_ids) - stats["processed"]
        if remaining > 0:
            logger.info(
                "Rate limit reached (%d per session). %d jobs remaining for next run.",
                self.MAX_PER_SESSION, remaining,
            )

        return stats

    def close(self):
        """Clean up Playwright resources."""
        self._scraper.close()
        self._session_ready = False
