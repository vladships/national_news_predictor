"""
Reddit scraper for city subreddits.
"""

import praw
from datetime import datetime, timedelta
from typing import List, Dict
from .base_scraper import BaseScraper, Article
from loguru import logger
import os


class RedditScraper(BaseScraper):
    """Scraper for city subreddits"""

    def __init__(self, city: str, state: str, source_name: str, config: Dict = None):
        super().__init__(city, state, source_name, config)
        self.subreddit_name = config.get("subreddit") if config else None
        self.max_posts = config.get("max_posts", 100) if config else 100
        self.time_filter = config.get("time_filter", "day") if config else "day"

        # Initialize Reddit API client
        self.reddit = None
        self._init_reddit_client()

    def _init_reddit_client(self):
        """Initialize Reddit API client"""
        try:
            self.reddit = praw.Reddit(
                client_id=os.getenv("REDDIT_CLIENT_ID", ""),
                client_secret=os.getenv("REDDIT_CLIENT_SECRET", ""),
                user_agent=os.getenv(
                    "REDDIT_USER_AGENT", "LocalNewsTrendPredictor/1.0"
                ),
                username=os.getenv("REDDIT_USERNAME", ""),
                password=os.getenv("REDDIT_PASSWORD", ""),
            )
            # Test connection
            if self.reddit.read_only:
                logger.info("Reddit API initialized in read-only mode")
        except Exception as e:
            logger.error(f"Failed to initialize Reddit API: {e}")
            self.reddit = None

    def scrape(self) -> List[Article]:
        """Scrape posts from city subreddit"""
        if not self.reddit:
            logger.warning("Reddit API not initialized")
            return []

        if not self.subreddit_name:
            logger.warning(f"No subreddit configured for {self.source_name}")
            return []

        logger.info(f"Scraping r/{self.subreddit_name}")

        try:
            subreddit = self.reddit.subreddit(self.subreddit_name)
            articles = []

            # Get hot posts
            for submission in subreddit.hot(limit=self.max_posts):
                try:
                    article = self._parse_submission(submission)
                    if article and self._is_news_relevant(article):
                        articles.append(article)
                except Exception as e:
                    logger.error(f"Error parsing Reddit submission: {e}")
                    continue

            logger.info(
                f"Scraped {len(articles)} relevant posts from r/{self.subreddit_name}"
            )
            return articles

        except Exception as e:
            logger.error(f"Error scraping r/{self.subreddit_name}: {e}")
            return []

    def _parse_submission(self, submission) -> Article:
        """Parse a Reddit submission into an Article"""
        # Combine title and selftext for content
        content = submission.title
        if submission.selftext:
            content += "\n\n" + submission.selftext

        # Also include top comments for context
        submission.comments.replace_more(limit=0)
        top_comments = []
        for comment in submission.comments[:5]:  # Top 5 comments
            if hasattr(comment, "body") and len(comment.body) > 20:
                top_comments.append(comment.body)

        if top_comments:
            content += "\n\nTop comments:\n" + "\n".join(top_comments)

        # Convert Reddit timestamp to datetime
        published_at = datetime.fromtimestamp(submission.created_utc)

        url = f"https://reddit.com{submission.permalink}"

        return Article(
            url=url,
            title=submission.title,
            content=self.clean_text(content),
            source=f"Reddit r/{self.subreddit_name}",
            city=self.city,
            state=self.state,
            published_at=published_at,
            source_type="reddit",
        )

    def _is_news_relevant(self, article: Article) -> bool:
        """Filter out non-news posts"""
        # Filter out very short posts
        if len(article.content) < 100:
            return False

        # Filter out common non-news keywords
        irrelevant_keywords = [
            "visiting",
            "tourists",
            "recommendation",
            "where to eat",
            "looking for",
            "moving to",
            "just moved",
            "visiting for",
        ]

        title_lower = article.title.lower()
        for keyword in irrelevant_keywords:
            if keyword in title_lower:
                return False

        # Look for news-relevant keywords
        news_keywords = [
            "police",
            "arrest",
            "crime",
            "council",
            "mayor",
            "city hall",
            "protest",
            "shortage",
            "increase",
            "decrease",
            "crisis",
            "emergency",
            "incident",
            "investigation",
            "report",
            "announces",
        ]

        content_lower = article.content.lower()
        for keyword in news_keywords:
            if keyword in content_lower:
                return True

        # If post has high score, it might be important
        return False  # Default to false for now


class RedditBatchScraper(BaseScraper):
    """Scraper for multiple subreddits"""

    def __init__(self, subreddits: List[Dict]):
        """
        Args:
            subreddits: List of dicts with city, state, subreddit info
        """
        self.subreddits = subreddits

    def scrape(self) -> List[Article]:
        """Scrape all configured subreddits"""
        all_articles = []

        for sub_config in self.subreddits:
            scraper = RedditScraper(
                city=sub_config["city"],
                state=sub_config["state"],
                source_name=f"Reddit {sub_config['city']}",
                config={"subreddit": sub_config["subreddit"]},
            )
            articles = scraper.scrape()
            all_articles.extend(articles)

        return all_articles
