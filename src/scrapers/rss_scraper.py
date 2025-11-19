"""
RSS feed scraper for newspaper and news sources.
"""

import feedparser
from datetime import datetime
from typing import List, Dict
from .base_scraper import BaseScraper, Article
from loguru import logger
import time
from dateutil import parser as date_parser


class RSSFeedScraper(BaseScraper):
    """Scraper for RSS/Atom feeds"""

    def __init__(self, city: str, state: str, source_name: str, config: Dict = None):
        super().__init__(city, state, source_name, config)
        self.rss_url = config.get("rss_url") if config else None
        self.max_articles = config.get("max_articles", 50) if config else 50

    def scrape(self) -> List[Article]:
        """Scrape articles from RSS feed"""
        if not self.rss_url:
            logger.warning(f"No RSS URL configured for {self.source_name}")
            return []

        logger.info(f"Scraping RSS feed: {self.rss_url}")

        try:
            feed = feedparser.parse(self.rss_url)

            if feed.bozo:
                logger.warning(
                    f"RSS feed parsing warning for {self.rss_url}: {feed.bozo_exception}"
                )

            articles = []
            for entry in feed.entries[: self.max_articles]:
                try:
                    article = self._parse_entry(entry)
                    if article:
                        articles.append(article)
                except Exception as e:
                    logger.error(f"Error parsing RSS entry: {e}")
                    continue

            logger.info(f"Scraped {len(articles)} articles from {self.source_name}")
            return articles

        except Exception as e:
            logger.error(f"Error scraping RSS feed {self.rss_url}: {e}")
            return []

    def _parse_entry(self, entry) -> Article:
        """Parse a single RSS entry into an Article"""
        # Extract URL
        url = entry.get("link", "")

        # Extract title
        title = entry.get("title", "")

        # Extract content
        content = ""
        if hasattr(entry, "content"):
            content = entry.content[0].value
        elif hasattr(entry, "summary"):
            content = entry.summary
        elif hasattr(entry, "description"):
            content = entry.description

        # Clean HTML from content
        if content:
            soup = self.parse_html(content)
            content = soup.get_text()
            content = self.clean_text(content)

        # Extract published date
        published_at = None
        if hasattr(entry, "published_parsed") and entry.published_parsed:
            published_at = datetime(*entry.published_parsed[:6])
        elif hasattr(entry, "updated_parsed") and entry.updated_parsed:
            published_at = datetime(*entry.updated_parsed[:6])
        elif hasattr(entry, "published"):
            try:
                published_at = date_parser.parse(entry.published)
            except:
                pass

        # If we have a URL, try to fetch the full article
        if url and len(content) < 500:  # RSS content is often truncated
            full_content = self._fetch_full_article(url)
            if full_content:
                content = full_content

        return Article(
            url=url,
            title=title,
            content=content,
            source=self.source_name,
            city=self.city,
            state=self.state,
            published_at=published_at,
            source_type="newspaper",
        )

    def _fetch_full_article(self, url: str) -> str:
        """Fetch full article content from URL"""
        try:
            response = self.get_with_retry(url)
            if not response:
                return ""

            soup = self.parse_html(response.text)
            content = self.extract_article_text(soup)
            return content

        except Exception as e:
            logger.debug(f"Could not fetch full article from {url}: {e}")
            return ""


class MultiRSSFeedScraper(BaseScraper):
    """Scraper that handles multiple RSS feeds for a single source"""

    def __init__(self, city: str, state: str, source_name: str, config: Dict = None):
        super().__init__(city, state, source_name, config)
        self.rss_urls = config.get("rss_urls", []) if config else []
        self.max_articles_per_feed = (
            config.get("max_articles_per_feed", 20) if config else 20
        )

    def scrape(self) -> List[Article]:
        """Scrape articles from multiple RSS feeds"""
        all_articles = []

        for rss_url in self.rss_urls:
            scraper = RSSFeedScraper(
                self.city,
                self.state,
                self.source_name,
                {"rss_url": rss_url, "max_articles": self.max_articles_per_feed},
            )
            articles = scraper.scrape()
            all_articles.extend(articles)

            # Be polite - don't hammer servers
            time.sleep(1)

        # Deduplicate by URL
        seen_urls = set()
        unique_articles = []
        for article in all_articles:
            if article.url not in seen_urls:
                seen_urls.add(article.url)
                unique_articles.append(article)

        return unique_articles
