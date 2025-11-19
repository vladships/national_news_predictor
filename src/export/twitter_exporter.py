"""
Export predictions as Twitter threads.
"""

from typing import List, Dict
from datetime import datetime, timedelta
from loguru import logger
import os

from ..database import get_session, TrendAlert, TrendPattern, ExtractedTrend

try:
    import tweepy

    TWEEPY_AVAILABLE = True
except ImportError:
    TWEEPY_AVAILABLE = False
    logger.warning("Tweepy not installed. Twitter posting will not be available.")


class TwitterExporter:
    """Export trend predictions to Twitter"""

    def __init__(self):
        self.max_tweet_length = 280
        self.thread_emoji = "🧵"
        self.alert_emoji = "🚨"

        # Initialize Twitter API if credentials available
        self.api = None
        self.client = None
        if TWEEPY_AVAILABLE:
            self._init_twitter_api()

    def _init_twitter_api(self):
        """Initialize Twitter API client"""
        try:
            # Twitter API v2 client
            bearer_token = os.getenv("TWITTER_BEARER_TOKEN")
            consumer_key = os.getenv("TWITTER_API_KEY")
            consumer_secret = os.getenv("TWITTER_API_SECRET")
            access_token = os.getenv("TWITTER_ACCESS_TOKEN")
            access_token_secret = os.getenv("TWITTER_ACCESS_TOKEN_SECRET")

            if all(
                [
                    consumer_key,
                    consumer_secret,
                    access_token,
                    access_token_secret,
                ]
            ):
                # v2 Client for posting
                self.client = tweepy.Client(
                    bearer_token=bearer_token,
                    consumer_key=consumer_key,
                    consumer_secret=consumer_secret,
                    access_token=access_token,
                    access_token_secret=access_token_secret,
                )
                logger.info("Twitter API initialized successfully")
            else:
                logger.warning("Twitter API credentials not found in environment")

        except Exception as e:
            logger.error(f"Failed to initialize Twitter API: {e}")

    def create_alert_thread(self, alert: TrendAlert) -> List[str]:
        """Create a Twitter thread for an alert"""
        session = get_session()
        tweets = []

        try:
            # Get pattern details
            pattern = (
                session.query(TrendPattern)
                .filter(TrendPattern.id == alert.pattern_id)
                .first()
            )

            if not pattern:
                return []

            # Tweet 1: Main alert
            tweet1 = f"{self.alert_emoji} TREND ALERT\n\n"
            tweet1 += f"'{alert.trend_name}' is emerging across {alert.num_cities} US cities\n\n"
            tweet1 += f"Prediction: National coverage in ~{(alert.predicted_national_date - datetime.utcnow()).days} days\n"
            tweet1 += f"Confidence: {int(alert.confidence * 100)}%\n\n"
            tweet1 += f"{self.thread_emoji} Thread 👇"
            tweets.append(tweet1)

            # Tweet 2: Cities
            tweet2 = f"Cities reporting:\n"
            cities_list = pattern.cities[:10]  # First 10 cities
            for i, city in enumerate(cities_list, 1):
                tweet2 += f"{i}. {city}\n"
            if len(pattern.cities) > 10:
                tweet2 += f"...and {len(pattern.cities) - 10} more"
            tweets.append(tweet2)

            # Tweet 3: Metrics
            tweet3 = f"📊 Trend Metrics:\n\n"
            tweet3 += f"• Velocity Score: {int(pattern.velocity_score * 100)}/100\n"
            tweet3 += f"• Geographic Spread: {int(pattern.geographic_diversity_score * 100)}/100\n"
            tweet3 += f"• Media Intensity: {int(pattern.intensity_score * 100)}/100\n"
            tweet3 += f"• Overall Score: {int(pattern.overall_score * 100)}/100"
            tweets.append(tweet3)

            # Tweet 4: Category and context
            tweet4 = f"Category: {pattern.category.upper()}\n\n"

            # Get sample articles
            sample_trends = (
                session.query(ExtractedTrend)
                .filter(ExtractedTrend.trend_name == pattern.trend_name)
                .order_by(ExtractedTrend.confidence.desc())
                .limit(2)
                .all()
            )

            if sample_trends:
                tweet4 += "Recent mentions:\n"
                for trend in sample_trends:
                    tweet4 += f"• {trend.city}, {trend.state}\n"

            tweets.append(tweet4)

            # Tweet 5: Call to action
            tweet5 = f"📈 Why it matters:\n\n"
            tweet5 += f"Local news trends often predict national coverage by 10-15 days.\n\n"
            tweet5 += f"Follow for early signals on emerging stories before they hit mainstream media."
            tweets.append(tweet5)

        finally:
            session.close()

        return tweets

    def create_daily_summary_thread(self, top_n: int = 5) -> List[str]:
        """Create daily summary thread of top trends"""
        session = get_session()
        tweets = []

        try:
            # Get top patterns from last 24 hours
            yesterday = datetime.utcnow() - timedelta(days=1)

            patterns = (
                session.query(TrendPattern)
                .filter(
                    TrendPattern.last_updated >= yesterday,
                    TrendPattern.overall_score > 0.5,
                )
                .order_by(TrendPattern.overall_score.desc())
                .limit(top_n)
                .all()
            )

            if not patterns:
                return []

            # Tweet 1: Header
            date_str = datetime.utcnow().strftime("%B %d, %Y")
            tweet1 = f"📰 Daily Trend Report - {date_str}\n\n"
            tweet1 += f"Top {len(patterns)} emerging trends from local news:\n\n"
            tweet1 += f"{self.thread_emoji} Thread 👇"
            tweets.append(tweet1)

            # Tweet for each trend
            for i, pattern in enumerate(patterns, 1):
                tweet = f"{i}. {pattern.trend_name.upper()}\n\n"
                tweet += f"📍 {pattern.num_cities} cities\n"
                tweet += f"📊 Score: {int(pattern.overall_score * 100)}/100\n"
                tweet += f"🏷️ {pattern.category}\n"

                # Add top cities
                top_cities = pattern.cities[:3]
                tweet += f"\nSeen in: {', '.join(top_cities)}"

                tweets.append(tweet)

            # Final tweet: Footer
            footer = "🔮 These local trends may hit national news in 10-15 days.\n\n"
            footer += "Follow for early trend signals."
            tweets.append(footer)

        finally:
            session.close()

        return tweets

    def format_thread_for_export(self, tweets: List[str]) -> str:
        """Format thread as text for manual posting"""
        output = []
        for i, tweet in enumerate(tweets, 1):
            output.append(f"Tweet {i}/{len(tweets)}:")
            output.append("-" * 50)
            output.append(tweet)
            output.append(f"({len(tweet)} characters)")
            output.append("")

        return "\n".join(output)

    def post_thread(self, tweets: List[str]) -> bool:
        """Post a thread to Twitter"""
        if not self.client:
            logger.error("Twitter API not initialized")
            return False

        try:
            previous_tweet_id = None

            for i, tweet in enumerate(tweets):
                # Ensure tweet is within character limit
                if len(tweet) > self.max_tweet_length:
                    tweet = tweet[: self.max_tweet_length - 3] + "..."

                # Post tweet
                if previous_tweet_id:
                    response = self.client.create_tweet(
                        text=tweet, in_reply_to_tweet_id=previous_tweet_id
                    )
                else:
                    response = self.client.create_tweet(text=tweet)

                previous_tweet_id = response.data["id"]
                logger.info(f"Posted tweet {i + 1}/{len(tweets)}")

            logger.info("Thread posted successfully")
            return True

        except Exception as e:
            logger.error(f"Error posting thread: {e}")
            return False

    def export_alert_to_file(self, alert: TrendAlert, filepath: str = None):
        """Export alert thread to text file"""
        if not filepath:
            timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
            filepath = f"data/exports/alert_{alert.id}_{timestamp}.txt"

        # Create directory if needed
        os.makedirs(os.path.dirname(filepath), exist_ok=True)

        tweets = self.create_alert_thread(alert)
        content = self.format_thread_for_export(tweets)

        with open(filepath, "w", encoding="utf-8") as f:
            f.write(f"TREND ALERT THREAD\n")
            f.write(f"Alert ID: {alert.id}\n")
            f.write(f"Generated: {datetime.utcnow()}\n")
            f.write(f"{'=' * 60}\n\n")
            f.write(content)

        logger.info(f"Alert thread exported to {filepath}")
        return filepath

    def export_daily_summary_to_file(self, filepath: str = None):
        """Export daily summary to text file"""
        if not filepath:
            timestamp = datetime.utcnow().strftime("%Y%m%d")
            filepath = f"data/exports/daily_summary_{timestamp}.txt"

        # Create directory if needed
        os.makedirs(os.path.dirname(filepath), exist_ok=True)

        tweets = self.create_daily_summary_thread()
        if not tweets:
            logger.warning("No trends for daily summary")
            return None

        content = self.format_thread_for_export(tweets)

        with open(filepath, "w", encoding="utf-8") as f:
            f.write(f"DAILY TREND SUMMARY\n")
            f.write(f"Generated: {datetime.utcnow()}\n")
            f.write(f"{'=' * 60}\n\n")
            f.write(content)

        logger.info(f"Daily summary exported to {filepath}")
        return filepath


if __name__ == "__main__":
    exporter = TwitterExporter()

    # Export daily summary
    exporter.export_daily_summary_to_file()

    # Get recent alert and export
    session = get_session()
    recent_alert = session.query(TrendAlert).order_by(TrendAlert.created_at.desc()).first()
    if recent_alert:
        exporter.export_alert_to_file(recent_alert)
    session.close()
