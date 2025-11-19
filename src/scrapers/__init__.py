"""
Scrapers module for collecting local news from various sources.
"""

from .base_scraper import BaseScraper, Article
from .rss_scraper import RSSFeedScraper, MultiRSSFeedScraper
from .reddit_scraper import RedditScraper, RedditBatchScraper
from .scraper_manager import ScraperManager

__all__ = [
    "BaseScraper",
    "Article",
    "RSSFeedScraper",
    "MultiRSSFeedScraper",
    "RedditScraper",
    "RedditBatchScraper",
    "ScraperManager",
]
