"""
Abstract base class for all JobHunter scrapers.

Provides shared utilities: rate limiting, salary parsing, location normalisation,
deal-breaker checking, and safe type conversions for pandas NaN values.
"""

import re
import time
import random
import logging
import math
from abc import ABC, abstractmethod
from typing import List, Optional, Tuple

logger = logging.getLogger(__name__)


class BaseScraper(ABC):
    """Base class every scraper must extend."""

    SOURCE_NAME: str = "unknown"
    MIN_DELAY: float = 2.0
    MAX_DELAY: float = 4.0

    def __init__(self, deal_breakers: Optional[List[str]] = None):
        self.deal_breakers = [db.lower() for db in (deal_breakers or [])]
        self._last_request_time: float = 0.0

    # ── Rate limiting ────────────────────────────────────────────────────────
    def rate_limit(self) -> None:
        """Sleep a random interval, enforcing minimum elapsed time since last call."""
        elapsed = time.time() - self._last_request_time
        wait = random.uniform(self.MIN_DELAY, self.MAX_DELAY)
        if elapsed < wait:
            time.sleep(wait - elapsed)
        self._last_request_time = time.time()

    # ── Salary parsing ───────────────────────────────────────────────────────
    @staticmethod
    def parse_salary(text: str) -> Tuple[Optional[int], Optional[int]]:
        """
        Parse salary strings into (min, max) integers.

        Handles formats like:
          "$70K–$90K", "$70,000 - $90,000", "$35/hr", "$120K", "70000"
        Returns (None, None) if unparseable.
        """
        if not text or not isinstance(text, str):
            return None, None

        text = text.strip().replace(",", "").replace(" ", "")

        # Hourly → annual: multiply by 2080
        hourly_match = re.search(r'\$?([\d.]+)\s*/\s*hr', text, re.IGNORECASE)
        if hourly_match:
            hourly = float(hourly_match.group(1))
            annual = int(hourly * 2080)
            return annual, annual

        # Range: $70K–$90K or $70000-$90000
        range_match = re.findall(r'\$?([\d.]+)\s*[kK]?', text)
        if len(range_match) >= 2:
            vals = []
            for v in range_match[:2]:
                num = float(v)
                if num < 1000:  # Assume K notation
                    num *= 1000
                vals.append(int(num))
            return min(vals), max(vals)

        # Single value
        if range_match:
            num = float(range_match[0])
            if num < 1000:
                num *= 1000
            return int(num), int(num)

        return None, None

    # ── Location normalisation ───────────────────────────────────────────────
    @staticmethod
    def normalize_location(location: str) -> str:
        """Strip common suffixes like (Hybrid), (On-site), (Remote)."""
        if not location or not isinstance(location, str):
            return ""
        cleaned = re.sub(r'\s*\((Hybrid|On-site|On-Site|Remote)\)\s*', '', location)
        return cleaned.strip()

    # ── Deal-breaker check ───────────────────────────────────────────────────
    def is_deal_breaker(self, description: str) -> bool:
        """Return True if the description contains any deal-breaker keywords."""
        if not description:
            return False
        desc_lower = description.lower()
        return any(db in desc_lower for db in self.deal_breakers)

    # ── Safe int conversion (pandas NaN → None) ─────────────────────────────
    @staticmethod
    def _safe_int(value) -> Optional[int]:
        """Convert a value to int, returning None for NaN/None/non-numeric."""
        if value is None:
            return None
        try:
            if isinstance(value, float) and math.isnan(value):
                return None
            return int(value)
        except (ValueError, TypeError):
            return None

    # ── Safe string conversion ───────────────────────────────────────────────
    @staticmethod
    def _safe_str(value, default: str = "") -> str:
        """Convert a value to str, returning default for NaN/None."""
        if value is None:
            return default
        try:
            if isinstance(value, float) and math.isnan(value):
                return default
        except (TypeError, ValueError):
            pass
        s = str(value).strip()
        return s if s and s.lower() != "nan" else default

    # ── Abstract interface ───────────────────────────────────────────────────
    @abstractmethod
    def search_jobs(
        self,
        query: str,
        location: str,
        pages: int = 5,
        hours_old: int = 24,
    ) -> List[int]:
        """
        Search for jobs matching the query and location.

        Args:
            query:     Job title / keywords.
            location:  City, state, or "Remote".
            pages:     Number of result pages (~15 results each).
            hours_old: Only return jobs posted within this many hours (default 24).

        Returns a list of newly inserted job IDs.
        """
        ...
