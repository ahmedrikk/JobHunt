"""
Indeed job scraper using python-jobspy.

Searches Indeed for jobs matching criteria, normalises results, deduplicates
against the database, and inserts new jobs.
"""

import logging
from typing import List, Optional

from jobhunter.scrapers.base_scraper import BaseScraper
from jobhunter.database import job_exists, insert_job

logger = logging.getLogger(__name__)


class IndeedScraper(BaseScraper):
    """Scrapes Indeed job listings via python-jobspy."""

    SOURCE_NAME = "indeed"
    MIN_DELAY = 2.0
    MAX_DELAY = 4.0

    def search_jobs(
        self,
        query: str,
        location: str,
        pages: int = 5,
        hours_old: int = 24,
    ) -> List[int]:
        """
        Search Indeed for jobs.

        Args:
            query:     Job title / keywords to search for.
            location:  City, state or "Remote".
            pages:     Number of pages (≈15 results each).
            hours_old: Only return jobs posted within this many hours (default 24).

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
            "Indeed: searching '%s' in '%s' (want %d results, last %dh)",
            query, location, results_wanted, hours_old,
        )

        try:
            self.rate_limit()
            df = scrape_jobs(
                site_name=["indeed"],
                search_term=query,
                location=location,
                results_wanted=results_wanted,
                hours_old=hours_old,
                country_indeed="USA",
                hyperlinks=True,
                verbose=0,
            )
        except Exception as e:
            logger.error("Indeed scrape failed for '%s' in '%s': %s", query, location, e)
            return []

        if df is None or df.empty:
            logger.info("Indeed: no results for '%s' in '%s'", query, location)
            return []

        logger.info("Indeed: got %d raw results for '%s'", len(df), query)

        new_ids: List[int] = []
        for _, row in df.iterrows():
            job_id = self._process_row(row)
            if job_id is not None:
                new_ids.append(job_id)

        logger.info(
            "Indeed: inserted %d new jobs (skipped %d dupes/deal-breakers)",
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

            # Deduplication
            if external_id and job_exists(external_id, self.SOURCE_NAME):
                return None

            description = self._safe_str(row.get("description"))

            # Deal-breaker check
            if self.is_deal_breaker(description):
                title = self._safe_str(row.get("title"))
                logger.debug("Deal breaker hit: %s", title)
                return None

            # Location handling
            location = self.normalize_location(self._safe_str(row.get("location")))
            is_remote = row.get("is_remote")
            try:
                if is_remote and bool(is_remote):
                    location = f"Remote / {location}" if location else "Remote"
            except (ValueError, TypeError):
                pass

            # Salary — use jobspy columns first, fall back to parse_salary
            salary_min = self._safe_int(row.get("min_amount"))
            salary_max = self._safe_int(row.get("max_amount"))

            if salary_min is None and salary_max is None:
                salary_text = self._safe_str(row.get("salary_source"))
                if salary_text:
                    salary_min, salary_max = self.parse_salary(salary_text)

            # Posted date
            posted = row.get("date_posted")
            posted_date = ""
            if posted is not None:
                try:
                    posted_date = posted.isoformat() if hasattr(posted, "isoformat") else str(posted)
                    if posted_date.lower() == "nan" or posted_date.lower() == "nat":
                        posted_date = ""
                except Exception:
                    posted_date = ""

            # Job type → notes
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
            logger.error("Failed to process Indeed row: %s", e, exc_info=True)
            return None
