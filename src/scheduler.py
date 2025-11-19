"""
Automated scheduler for daily scraping, analysis, and reporting.
"""

import schedule
import time
from datetime import datetime
from loguru import logger
import sys

from .scrapers import ScraperManager
from .nlp import TrendExtractor
from .detection import PatternDetector
from .scoring import TrendScorer
from .export import TwitterExporter
from .validation import TrendBacktester


class TrendPredictorScheduler:
    """Automated scheduler for the trend prediction system"""

    def __init__(self):
        self.scraper_manager = ScraperManager()
        self.trend_extractor = TrendExtractor()
        self.pattern_detector = PatternDetector()
        self.trend_scorer = TrendScorer()
        self.twitter_exporter = TwitterExporter()
        self.backtester = TrendBacktester()

    def run_scraping_job(self):
        """Scrape all sources and save articles"""
        logger.info("=" * 60)
        logger.info("STARTING SCRAPING JOB")
        logger.info("=" * 60)

        try:
            result = self.scraper_manager.run_scrape_cycle()
            logger.info(f"Scraping job complete: {result}")
            return result
        except Exception as e:
            logger.error(f"Scraping job failed: {e}")
            return None

    def run_nlp_job(self):
        """Extract trends from articles using NLP"""
        logger.info("=" * 60)
        logger.info("STARTING NLP EXTRACTION JOB")
        logger.info("=" * 60)

        try:
            processed = self.trend_extractor.process_batch(limit=200)
            logger.info(f"NLP job complete: processed {processed} articles")
            return processed
        except Exception as e:
            logger.error(f"NLP job failed: {e}")
            return 0

    def run_pattern_detection_job(self):
        """Detect patterns across cities"""
        logger.info("=" * 60)
        logger.info("STARTING PATTERN DETECTION JOB")
        logger.info("=" * 60)

        try:
            updated = self.pattern_detector.update_patterns()
            logger.info(f"Pattern detection complete: {updated} patterns updated")
            return updated
        except Exception as e:
            logger.error(f"Pattern detection job failed: {e}")
            return 0

    def run_scoring_job(self):
        """Score and rank trends"""
        logger.info("=" * 60)
        logger.info("STARTING SCORING JOB")
        logger.info("=" * 60)

        try:
            updated = self.trend_scorer.update_all_scores()
            logger.info(f"Scoring complete: {updated} patterns scored")

            # Generate alerts
            alerts = self.trend_scorer.generate_alerts(score_threshold=0.6)
            logger.info(f"Generated {len(alerts)} new alerts")

            return {"scored": updated, "alerts": len(alerts)}
        except Exception as e:
            logger.error(f"Scoring job failed: {e}")
            return None

    def run_validation_job(self):
        """Validate predictions against actual coverage"""
        logger.info("=" * 60)
        logger.info("STARTING VALIDATION JOB")
        logger.info("=" * 60)

        try:
            results = self.backtester.validate_predictions()
            logger.info(f"Validation complete: {results}")
            return results
        except Exception as e:
            logger.error(f"Validation job failed: {e}")
            return None

    def run_export_job(self):
        """Export daily summary"""
        logger.info("=" * 60)
        logger.info("STARTING EXPORT JOB")
        logger.info("=" * 60)

        try:
            filepath = self.twitter_exporter.export_daily_summary_to_file()
            if filepath:
                logger.info(f"Daily summary exported to: {filepath}")
            return filepath
        except Exception as e:
            logger.error(f"Export job failed: {e}")
            return None

    def run_full_pipeline(self):
        """Run complete analysis pipeline"""
        logger.info("=" * 70)
        logger.info(f"STARTING FULL PIPELINE - {datetime.utcnow()}")
        logger.info("=" * 70)

        start_time = time.time()

        # Step 1: Scraping
        scrape_result = self.run_scraping_job()

        # Step 2: NLP Extraction
        nlp_result = self.run_nlp_job()

        # Step 3: Pattern Detection
        pattern_result = self.run_pattern_detection_job()

        # Step 4: Scoring
        scoring_result = self.run_scoring_job()

        # Step 5: Validation
        validation_result = self.run_validation_job()

        # Step 6: Export
        export_result = self.run_export_job()

        elapsed = time.time() - start_time

        logger.info("=" * 70)
        logger.info("PIPELINE COMPLETE")
        logger.info(f"Total time: {elapsed:.1f} seconds")
        logger.info("=" * 70)

        return {
            "scrape": scrape_result,
            "nlp": nlp_result,
            "patterns": pattern_result,
            "scoring": scoring_result,
            "validation": validation_result,
            "export": export_result,
            "elapsed_seconds": elapsed,
        }

    def start_scheduler(self):
        """Start the automated scheduler"""
        logger.info("Starting automated scheduler...")

        # Schedule jobs
        # Full pipeline runs daily at 6 AM
        schedule.every().day.at("06:00").do(self.run_full_pipeline)

        # Scraping every 6 hours
        schedule.every(6).hours.do(self.run_scraping_job)

        # NLP processing every 3 hours
        schedule.every(3).hours.do(self.run_nlp_job)

        # Pattern detection and scoring every 2 hours
        schedule.every(2).hours.do(self.run_pattern_detection_job)
        schedule.every(2).hours.do(self.run_scoring_job)

        # Validation once daily
        schedule.every().day.at("12:00").do(self.run_validation_job)

        # Export daily summary at 9 AM
        schedule.every().day.at("09:00").do(self.run_export_job)

        logger.info("Scheduler started. Jobs configured:")
        logger.info("  - Full pipeline: Daily at 6:00 AM")
        logger.info("  - Scraping: Every 6 hours")
        logger.info("  - NLP extraction: Every 3 hours")
        logger.info("  - Pattern detection: Every 2 hours")
        logger.info("  - Scoring: Every 2 hours")
        logger.info("  - Validation: Daily at 12:00 PM")
        logger.info("  - Export: Daily at 9:00 AM")

        # Run initial pipeline
        logger.info("Running initial pipeline...")
        self.run_full_pipeline()

        # Keep running
        while True:
            try:
                schedule.run_pending()
                time.sleep(60)  # Check every minute
            except KeyboardInterrupt:
                logger.info("Scheduler stopped by user")
                break
            except Exception as e:
                logger.error(f"Scheduler error: {e}")
                time.sleep(60)


def main():
    """Main entry point"""
    logger.info("Initializing National News Trend Predictor...")

    scheduler = TrendPredictorScheduler()

    # Check command line arguments
    if len(sys.argv) > 1:
        command = sys.argv[1]

        if command == "scrape":
            scheduler.run_scraping_job()
        elif command == "nlp":
            scheduler.run_nlp_job()
        elif command == "detect":
            scheduler.run_pattern_detection_job()
        elif command == "score":
            scheduler.run_scoring_job()
        elif command == "validate":
            scheduler.run_validation_job()
        elif command == "export":
            scheduler.run_export_job()
        elif command == "pipeline":
            scheduler.run_full_pipeline()
        elif command == "schedule":
            scheduler.start_scheduler()
        else:
            print("Usage: python -m src.scheduler [scrape|nlp|detect|score|validate|export|pipeline|schedule]")
    else:
        # Default: run scheduler
        scheduler.start_scheduler()


if __name__ == "__main__":
    main()
