"""
Scraper manager to coordinate all scraping operations.
"""

import yaml
from typing import List, Dict
from pathlib import Path
from loguru import logger
from datetime import datetime
import asyncio
from concurrent.futures import ThreadPoolExecutor, as_completed

from .rss_scraper import RSSFeedScraper, MultiRSSFeedScraper
from .reddit_scraper import RedditScraper
from .base_scraper import Article, BaseScraper
from ..database import get_session, NewsArticle


class ScraperManager:
    """Manages all scraping operations"""

    def __init__(self, config_path: str = "config/cities.yaml"):
        self.config_path = config_path
        self.config = self._load_config()
        self.scrapers = []
        self._init_scrapers()

    def _load_config(self) -> Dict:
        """Load city configuration"""
        config_file = Path(self.config_path)
        if not config_file.exists():
            raise FileNotFoundError(f"Config file not found: {self.config_path}")

        with open(config_file, "r") as f:
            return yaml.safe_load(f)

    def _init_scrapers(self):
        """Initialize all scrapers from config"""
        logger.info("Initializing scrapers...")

        cities = self.config.get("cities", [])

        for city_config in cities:
            city = city_config["name"]
            state = city_config["state"]
            sources = city_config.get("sources", [])

            for source in sources:
                scraper = self._create_scraper(city, state, source)
                if scraper:
                    self.scrapers.append(scraper)

        logger.info(f"Initialized {len(self.scrapers)} scrapers")

    def _create_scraper(
        self, city: str, state: str, source_config: Dict
    ) -> BaseScraper:
        """Create appropriate scraper based on source type"""
        source_type = source_config.get("type")
        source_name = source_config.get("name", "")

        try:
            if source_type == "newspaper":
                if "rss" in source_config:
                    return RSSFeedScraper(
                        city=city,
                        state=state,
                        source_name=source_name,
                        config={"rss_url": source_config["rss"]},
                    )

            elif source_type == "reddit":
                return RedditScraper(
                    city=city,
                    state=state,
                    source_name=f"Reddit {city}",
                    config={"subreddit": source_config.get("subreddit")},
                )

            logger.warning(f"Unknown source type: {source_type} for {source_name}")
            return None

        except Exception as e:
            logger.error(f"Error creating scraper for {source_name}: {e}")
            return None

    def scrape_all(self, max_workers: int = 10) -> List[Article]:
        """Scrape all sources in parallel"""
        logger.info(f"Starting scrape of {len(self.scrapers)} sources...")
        all_articles = []

        with ThreadPoolExecutor(max_workers=max_workers) as executor:
            # Submit all scraping jobs
            future_to_scraper = {
                executor.submit(scraper.scrape): scraper for scraper in self.scrapers
            }

            # Collect results as they complete
            for future in as_completed(future_to_scraper):
                scraper = future_to_scraper[future]
                try:
                    articles = future.result()
                    all_articles.extend(articles)
                    logger.info(
                        f"✓ {scraper.source_name} ({scraper.city}): {len(articles)} articles"
                    )
                except Exception as e:
                    logger.error(f"✗ {scraper.source_name} ({scraper.city}): {e}")

        logger.info(f"Scraping complete: {len(all_articles)} total articles")
        return all_articles

    def scrape_city(self, city: str) -> List[Article]:
        """Scrape all sources for a specific city"""
        city_scrapers = [s for s in self.scrapers if s.city == city]
        logger.info(f"Scraping {len(city_scrapers)} sources for {city}...")

        all_articles = []
        for scraper in city_scrapers:
            try:
                articles = scraper.scrape()
                all_articles.extend(articles)
            except Exception as e:
                logger.error(f"Error scraping {scraper.source_name}: {e}")

        return all_articles

    def save_articles(self, articles: List[Article]) -> int:
        """Save articles to database"""
        if not articles:
            return 0

        session = get_session()
        saved_count = 0

        try:
            for article in articles:
                # Check if article already exists
                existing = (
                    session.query(NewsArticle)
                    .filter_by(url=article.url)
                    .first()
                )

                if not existing:
                    db_article = NewsArticle(**article.to_dict())
                    session.add(db_article)
                    saved_count += 1

            session.commit()
            logger.info(f"Saved {saved_count} new articles to database")

        except Exception as e:
            session.rollback()
            logger.error(f"Error saving articles: {e}")

        finally:
            session.close()

        return saved_count

    def run_scrape_cycle(self):
        """Run a complete scrape cycle"""
        logger.info("=" * 60)
        logger.info(f"Starting scrape cycle at {datetime.utcnow()}")
        logger.info("=" * 60)

        articles = self.scrape_all()
        saved = self.save_articles(articles)

        logger.info("=" * 60)
        logger.info(f"Scrape cycle complete:")
        logger.info(f"  Total articles scraped: {len(articles)}")
        logger.info(f"  New articles saved: {saved}")
        logger.info("=" * 60)

        return {"total": len(articles), "saved": saved}


if __name__ == "__main__":
    # Test scraper
    manager = ScraperManager()
    manager.run_scrape_cycle()
