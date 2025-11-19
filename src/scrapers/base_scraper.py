"""
Base scraper class and common utilities for all scrapers.
"""

from abc import ABC, abstractmethod
from datetime import datetime
from typing import List, Dict, Optional
import requests
from bs4 import BeautifulSoup
import time
from loguru import logger
import hashlib


class Article:
    """Represents a scraped article"""

    def __init__(
        self,
        url: str,
        title: str,
        content: str,
        source: str,
        city: str,
        state: str,
        published_at: Optional[datetime] = None,
        source_type: str = "newspaper",
    ):
        self.url = url
        self.title = title
        self.content = content
        self.source = source
        self.city = city
        self.state = state
        self.published_at = published_at or datetime.utcnow()
        self.source_type = source_type
        self.scraped_at = datetime.utcnow()

    def to_dict(self) -> Dict:
        """Convert to dictionary for database insertion"""
        return {
            "url": self.url,
            "title": self.title,
            "content": self.content,
            "source": self.source,
            "city": self.city,
            "state": self.state,
            "published_at": self.published_at,
            "source_type": self.source_type,
            "scraped_at": self.scraped_at,
        }

    def get_hash(self) -> str:
        """Generate unique hash for deduplication"""
        content = f"{self.title}{self.content}".encode("utf-8")
        return hashlib.md5(content).hexdigest()


class BaseScraper(ABC):
    """Base class for all news scrapers"""

    def __init__(self, city: str, state: str, source_name: str, config: Dict = None):
        self.city = city
        self.state = state
        self.source_name = source_name
        self.config = config or {}
        self.session = requests.Session()
        self.session.headers.update(
            {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36"
            }
        )

    @abstractmethod
    def scrape(self) -> List[Article]:
        """Scrape articles from the source"""
        pass

    def get_with_retry(
        self, url: str, max_retries: int = 3, delay: int = 2
    ) -> Optional[requests.Response]:
        """Fetch URL with retry logic"""
        for attempt in range(max_retries):
            try:
                response = self.session.get(url, timeout=10)
                response.raise_for_status()
                return response
            except requests.RequestException as e:
                logger.warning(
                    f"Attempt {attempt + 1}/{max_retries} failed for {url}: {e}"
                )
                if attempt < max_retries - 1:
                    time.sleep(delay * (attempt + 1))
                else:
                    logger.error(f"Failed to fetch {url} after {max_retries} attempts")
                    return None

    def parse_html(self, html: str) -> BeautifulSoup:
        """Parse HTML with BeautifulSoup"""
        return BeautifulSoup(html, "lxml")

    def clean_text(self, text: str) -> str:
        """Clean and normalize text"""
        if not text:
            return ""
        # Remove extra whitespace
        text = " ".join(text.split())
        return text.strip()

    def extract_article_text(self, soup: BeautifulSoup) -> str:
        """Extract main article text from HTML"""
        # Try common article containers
        selectors = [
            "article",
            ".article-body",
            ".story-body",
            ".entry-content",
            ".post-content",
            '[itemprop="articleBody"]',
        ]

        for selector in selectors:
            content = soup.select_one(selector)
            if content:
                # Remove script and style tags
                for tag in content.find_all(["script", "style", "nav", "aside"]):
                    tag.decompose()

                paragraphs = content.find_all("p")
                text = " ".join([p.get_text() for p in paragraphs])
                return self.clean_text(text)

        # Fallback: get all paragraphs
        paragraphs = soup.find_all("p")
        if paragraphs:
            text = " ".join([p.get_text() for p in paragraphs])
            return self.clean_text(text)

        return ""

    def __repr__(self):
        return f"<{self.__class__.__name__} city={self.city} source={self.source_name}>"
