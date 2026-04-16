"""
LinkedIn job scraper using python-jobspy + Playwright for hiring manager discovery.

Part 1 (search_jobs): Uses jobspy for public LinkedIn job listings — no auth needed.
Part 2 (get_job_poster): Uses Playwright browser automation to find hiring managers
                         from LinkedIn job posts — requires LinkedIn login, CLI only.
"""

import json
import logging
import time
from pathlib import Path
from typing import Dict, List, Optional
from urllib.parse import urlparse, urlunparse

from jobhunter.scrapers.base_scraper import BaseScraper
from jobhunter.database import job_exists, insert_job
from jobhunter.config import DATA_DIR

logger = logging.getLogger(__name__)

SESSION_FILE = DATA_DIR / "linkedin_session.json"
USER_AGENT = (
    "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/124.0.0.0 Safari/537.36"
)


class LinkedInScraper(BaseScraper):
    """Scrapes LinkedIn job listings via python-jobspy and enriches via Playwright."""

    SOURCE_NAME = "linkedin"
    MIN_DELAY = 3.0
    MAX_DELAY = 7.0

    def __init__(self, deal_breakers=None):
        super().__init__(deal_breakers)
        self._playwright = None
        self._browser = None
        self._context = None
        self._page = None

    # ═══════════════════════════════════════════════════════════════════════════
    # Part 1 — Public job listings via jobspy (no auth)
    # ═══════════════════════════════════════════════════════════════════════════

    def search_jobs(
        self,
        query: str,
        location: str,
        pages: int = 3,
        hours_old: int = 24,
    ) -> List[int]:
        """
        Search LinkedIn for jobs using jobspy.

        Note: linkedin_fetch_description=True doubles request count.
        Keep pages ≤ 3 to avoid rate limiting.

        Args:
            query:     Job title / keywords.
            location:  City, state or "Remote".
            pages:     Number of pages (≈15 results each). Max recommended: 3.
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
            "LinkedIn: searching '%s' in '%s' (want %d results, last %dh)",
            query, location, results_wanted, hours_old,
        )

        try:
            self.rate_limit()
            df = scrape_jobs(
                site_name=["linkedin"],
                search_term=query,
                location=location,
                results_wanted=results_wanted,
                hours_old=hours_old,
                linkedin_fetch_description=True,
                verbose=0,
            )
        except Exception as e:
            logger.error("LinkedIn scrape failed for '%s' in '%s': %s", query, location, e)
            return []

        if df is None or df.empty:
            logger.info("LinkedIn: no results for '%s' in '%s'", query, location)
            return []

        logger.info("LinkedIn: got %d raw results for '%s'", len(df), query)

        new_ids: List[int] = []
        for _, row in df.iterrows():
            job_id = self._process_row(row)
            if job_id is not None:
                new_ids.append(job_id)

        logger.info(
            "LinkedIn: inserted %d new jobs (skipped %d dupes/deal-breakers)",
            len(new_ids), len(df) - len(new_ids),
        )
        return new_ids

    def _process_row(self, row) -> Optional[int]:
        """Process a single DataFrame row into a database job."""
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
                    if posted_date.lower() in ("nan", "nat"):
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
            logger.error("Failed to process LinkedIn row: %s", e, exc_info=True)
            return None

    # ═══════════════════════════════════════════════════════════════════════════
    # Part 2 — Hiring manager via Playwright (CLI only, requires auth)
    # ═══════════════════════════════════════════════════════════════════════════

    def ensure_session(self, headless: bool = False) -> bool:
        """
        Start Playwright and load or create a LinkedIn session.

        Returns True if a valid session is active.
        """
        try:
            from playwright.sync_api import sync_playwright
        except ImportError:
            logger.error(
                "Playwright is not installed. "
                "Run: pip install playwright && playwright install chromium"
            )
            return False

        if self._page is not None:
            return True

        self._playwright = sync_playwright().start()
        self._browser = self._playwright.chromium.launch(headless=headless)

        # Load saved cookies if they exist
        if SESSION_FILE.exists():
            try:
                cookies = json.loads(SESSION_FILE.read_text())
                self._context = self._browser.new_context(
                    user_agent=USER_AGENT,
                    viewport={"width": 1280, "height": 900},
                )
                self._context.add_cookies(cookies)
                self._page = self._context.new_page()

                # Verify session is valid
                self._page.goto("https://www.linkedin.com/feed/", wait_until="domcontentloaded")
                time.sleep(2)
                current_url = self._page.url

                if "/login" in current_url or "/authwall" in current_url:
                    logger.warning("LinkedIn session expired, re-login required.")
                    self._page.close()
                    self._context.close()
                    self._page = None
                    self._context = None
                else:
                    logger.info("LinkedIn session restored from cookies.")
                    return True

            except Exception as e:
                logger.warning("Failed to load LinkedIn session: %s", e)
                if self._page:
                    self._page.close()
                if self._context:
                    self._context.close()
                self._page = None
                self._context = None

        # No valid session — trigger manual login
        return self._manual_login()

    def _manual_login(self) -> bool:
        """
        Open a visible browser for manual LinkedIn login.

        Waits up to 120 seconds for the user to complete login.
        Saves cookies on success.
        """
        logger.info("Opening LinkedIn login page — please log in manually...")
        print("\n" + "=" * 60)
        print("  LINKEDIN LOGIN REQUIRED")
        print("  A browser window will open. Please log in to LinkedIn.")
        print("  The bot will wait up to 2 minutes.")
        print("=" * 60 + "\n")

        self._context = self._browser.new_context(
            user_agent=USER_AGENT,
            viewport={"width": 1280, "height": 900},
        )
        self._page = self._context.new_page()
        self._page.goto("https://www.linkedin.com/login", wait_until="domcontentloaded")

        # Wait for redirect to /feed/ which signals successful login
        try:
            self._page.wait_for_url("**/feed/**", timeout=120_000)
        except Exception:
            logger.error("LinkedIn login timed out (120s). Aborting.")
            self.close()
            return False

        # Save cookies for future sessions
        cookies = self._context.cookies()
        SESSION_FILE.parent.mkdir(parents=True, exist_ok=True)
        SESSION_FILE.write_text(json.dumps(cookies, indent=2))
        logger.info("LinkedIn session saved to %s", SESSION_FILE)
        print("✅ Login successful! Session saved.\n")
        return True

    def get_job_poster(self, job_url: str) -> Optional[Dict[str, str]]:
        """
        Navigate to a LinkedIn job URL and extract the hiring manager info.

        Returns a dict with keys: name, title, linkedin_url — or None if not found.
        Must call ensure_session() first.
        """
        if self._page is None:
            logger.error("No active Playwright session. Call ensure_session() first.")
            return None

        try:
            self.rate_limit()
            self._page.goto(job_url, wait_until="domcontentloaded")
            time.sleep(2)

            # Try multiple selectors for the hirer card
            selectors = [
                ".hirer-card__container",
                ".jobs-poster__name",
                "[data-test-hiring-team-member]",
            ]

            hirer_element = None
            for selector in selectors:
                hirer_element = self._page.query_selector(selector)
                if hirer_element:
                    break

            # If not found, scroll and retry
            if not hirer_element:
                self._page.evaluate("window.scrollBy(0, 600)")
                time.sleep(1.5)
                for selector in selectors:
                    hirer_element = self._page.query_selector(selector)
                    if hirer_element:
                        break

            if not hirer_element:
                return None

            # Extract name
            name_el = hirer_element.query_selector("span[aria-hidden='true']") or \
                       hirer_element.query_selector("strong")
            name = name_el.inner_text().strip() if name_el else None

            # Extract title
            title_el = hirer_element.query_selector(".jobs-poster__headline") or \
                        hirer_element.query_selector("span.text-body-small")
            title = title_el.inner_text().strip() if title_el else ""

            # Extract LinkedIn profile URL
            link_el = hirer_element.query_selector("a[href*='linkedin.com/in/']")
            linkedin_url = ""
            if link_el:
                raw_url = link_el.get_attribute("href") or ""
                # Strip query params
                parsed = urlparse(raw_url)
                linkedin_url = urlunparse((parsed.scheme, parsed.netloc, parsed.path, "", "", ""))

            if not name:
                return None

            return {
                "name": name,
                "title": title,
                "linkedin_url": linkedin_url,
            }

        except Exception as e:
            logger.error("Error getting job poster from %s: %s", job_url, e)
            return None

    def close(self):
        """Tear down Playwright browser, context, and playwright instance."""
        try:
            if self._page:
                self._page.close()
            if self._context:
                self._context.close()
            if self._browser:
                self._browser.close()
            if self._playwright:
                self._playwright.stop()
        except Exception as e:
            logger.debug("Cleanup error: %s", e)
        finally:
            self._page = None
            self._context = None
            self._browser = None
            self._playwright = None
