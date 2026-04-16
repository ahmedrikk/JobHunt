"""
Google job scraper using python-jobspy.

NOTE: This currently searches Google Jobs Board (site_name=["google"]), not general Google Search.
Google Jobs Board is Google's dedicated job search feature with structured job data.

To search general Google Search results instead, you would need to use Google's Custom Search API
or implement a web scraper that parses Google search results. The current approach leverages
jobspy's built-in Google Jobs support for consistency with other sources.

Searches Google Jobs for jobs matching criteria, normalises results, deduplicates
against the database, and inserts new jobs.
"""

import logging
from typing import List, Optional

from jobhunter.scrapers.base_scraper import BaseScraper
from jobhunter.database import job_exists, insert_job

logger = logging.getLogger(__name__)


class GoogleScraper(BaseScraper):
    """Scrapes Google Jobs listings via python-jobspy."""

    SOURCE_NAME = "google"
    MIN_DELAY = 2.0
    MAX_DELAY = 4.0

    def search_jobs(self, query: str, location: str, pages: int = 5, hours_old: int = 24) -> List[int]:
        """
        Search Google for jobs.

        Args:
            query: Job title / keywords to search for.
            location: City, state or "Remote".
            pages: Number of pages (≈15 results each).
            hours_old: Filter to jobs posted within this many hours.

        Returns:
            List of newly inserted job database IDs.
        """
        try:
            from jobspy import scrape_jobs
        except ImportError:
            logger.error(
                "python-jobspy is not installed. "
                "Run: pip install python-jobspy"
            )
            return []

        results_wanted = pages * 15
        logger.info(
            "Google: searching '%s' in '%s' (want %d results, last %dh)",
            query, location, results_wanted, hours_old
        )

        try:
            self.rate_limit()
            df = scrape_jobs(
                site_name=["google"],
                search_term=query,
                location=location,
                results_wanted=results_wanted,
                hours_old=hours_old,
                verbose=0,
            )
        except Exception as e:
            logger.error("Google scrape failed for '%s' in '%s': %s", query, location, e)
            return []

        if df is None or df.empty:
            logger.info("Google: no results for '%s' in '%s'", query, location)
            return []

        logger.info("Google: got %d raw results for '%s'", len(df), query)

        new_ids: List[int] = []
        for _, row in df.iterrows():
            job_id = self._process_row(row)
            if job_id is not None:
                new_ids.append(job_id)

        logger.info(
            "Google: inserted %d new jobs (skipped %d dupes/deal-breakers)",
            len(new_ids), len(df) - len(new_ids),
        )
        return new_ids

    def _process_row(self, row) -> Optional[int]:
        """
        Process a single DataFrame row into a database job.

        Returns the new job ID, or None if skipped (duplicate / deal-breaker).
        """
        try:
            external_id = self._safe_str(row.get("id"))

            if external_id and job_exists(external_id, self.SOURCE_NAME):
                return None

            description = self._safe_str(row.get("description"))

            if self.is_deal_breaker(description):
                logger.debug("Deal breaker hit: %s", self._safe_str(row.get("title")))
                return None

            location = self.normalize_location(self._safe_str(row.get("location")))
            is_remote = row.get("is_remote")
            try:
                if is_remote and bool(is_remote):
                    location = f"Remote / {location}" if location else "Remote"
            except (ValueError, TypeError):
                pass

            salary_min = self._safe_int(row.get("min_amount"))
            salary_max = self._safe_int(row.get("max_amount"))

            if salary_min is None and salary_max is None:
                salary_text = self._safe_str(row.get("salary_source"))
                if salary_text:
                    salary_min, salary_max = self.parse_salary(salary_text)

            posted = row.get("date_posted")
            posted_date = ""
            if posted is not None:
                try:
                    posted_date = posted.isoformat() if hasattr(posted, "isoformat") else str(posted)
                    if posted_date.lower() == "nan" or posted_date.lower() == "nat":
                        posted_date = ""
                except Exception:
                    posted_date = ""

            job_type = self._safe_str(row.get("job_type"))
            notes = f"Job type: {job_type}" if job_type else ""

            job_data = {
                "source":      self.SOURCE_NAME,
                "external_id": external_id,
                "title":       self._safe_str(row.get("title")),
                "company":     self._safe_str(row.get("company")),
                "location":    location,
                "salary_min":  salary_min,
                "salary_max":  salary_max,
                "description": description,
                "apply_url":   self._safe_str(row.get("job_url")),
                "posted_date": posted_date,
                "status":      "discovered",
                "fit_score":   None,
                "notes":       notes,
            }
            return insert_job(job_data)

        except Exception as e:
            logger.error("Failed to process Google row: %s", e, exc_info=True)
            return None
