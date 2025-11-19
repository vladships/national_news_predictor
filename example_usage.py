"""
Example usage of the National News Trend Predictor system.

This script demonstrates the main functionality of the system.
"""

from src import (
    ScraperManager,
    TrendExtractor,
    PatternDetector,
    TrendScorer,
    TwitterExporter,
    TrendBacktester,
    init_db,
)
from src.database import get_session, TrendPattern, TrendAlert


def example_basic_workflow():
    """Example: Basic workflow - scrape, extract, detect, score"""
    print("=" * 60)
    print("BASIC WORKFLOW EXAMPLE")
    print("=" * 60)

    # Step 1: Initialize database (run once)
    print("\n1. Initializing database...")
    init_db()

    # Step 2: Scrape news from local sources
    print("\n2. Scraping local news...")
    scraper = ScraperManager()
    articles = scraper.scrape_all(max_workers=5)  # Use 5 threads
    saved = scraper.save_articles(articles)
    print(f"   Scraped {len(articles)} articles, saved {saved} new ones")

    # Step 3: Extract trends using NLP
    print("\n3. Extracting trends with NLP...")
    extractor = TrendExtractor()
    processed = extractor.process_batch(limit=100)
    print(f"   Processed {processed} articles")

    # Step 4: Detect patterns across cities
    print("\n4. Detecting multi-city patterns...")
    detector = PatternDetector(min_cities=3)
    updated = detector.update_patterns()
    print(f"   Found {updated} patterns")

    # Step 5: Score trends
    print("\n5. Scoring trends...")
    scorer = TrendScorer()
    scored = scorer.update_all_scores()
    print(f"   Scored {scored} patterns")

    # Step 6: Generate alerts
    print("\n6. Generating alerts...")
    alerts = scorer.generate_alerts(score_threshold=0.6)
    print(f"   Generated {len(alerts)} alerts")

    for alert in alerts[:3]:  # Show top 3
        print(f"\n   {alert.alert_message}")


def example_get_top_trends():
    """Example: Get current top trending topics"""
    print("\n" + "=" * 60)
    print("TOP TRENDS EXAMPLE")
    print("=" * 60)

    session = get_session()

    # Get top 10 trends by score
    trends = (
        session.query(TrendPattern)
        .filter(TrendPattern.overall_score > 0)
        .order_by(TrendPattern.overall_score.desc())
        .limit(10)
        .all()
    )

    print(f"\nTop {len(trends)} Trending Topics:\n")

    for i, trend in enumerate(trends, 1):
        print(f"{i}. {trend.trend_name}")
        print(f"   Score: {trend.overall_score:.2f}")
        print(f"   Cities: {trend.num_cities}")
        print(f"   Category: {trend.category}")
        print(f"   Confidence: {trend.prediction_confidence:.0%}")
        print()

    session.close()


def example_analyze_specific_trend():
    """Example: Deep dive into a specific trend"""
    print("\n" + "=" * 60)
    print("TREND ANALYSIS EXAMPLE")
    print("=" * 60)

    session = get_session()

    # Get a high-scoring trend
    trend = (
        session.query(TrendPattern)
        .filter(TrendPattern.overall_score > 0.5)
        .order_by(TrendPattern.overall_score.desc())
        .first()
    )

    if trend:
        print(f"\nAnalyzing: {trend.trend_name}\n")
        print(f"Overall Score: {trend.overall_score:.2f}")
        print(f"  - Velocity: {trend.velocity_score:.2f}")
        print(f"  - Geographic Diversity: {trend.geographic_diversity_score:.2f}")
        print(f"  - Intensity: {trend.intensity_score:.2f}")
        print(f"\nSpread:")
        print(f"  - {trend.num_cities} cities")
        print(f"  - Cities: {', '.join(trend.cities[:10])}")
        if len(trend.cities) > 10:
            print(f"    ...and {len(trend.cities) - 10} more")
        print(f"\nStatus: {trend.status}")
        print(f"First detected: {trend.first_detected}")
        print(f"Last updated: {trend.last_updated}")

        # Get pattern detector for geographic analysis
        detector = PatternDetector()
        geo_analysis = detector.analyze_geographic_spread(trend)

        print(f"\nGeographic Analysis:")
        print(f"  - {geo_analysis['num_states']} states")
        print(f"  - {geo_analysis['num_regions']} regions")
    else:
        print("No trends found yet. Run scraping and NLP first.")

    session.close()


def example_export_to_twitter():
    """Example: Export trends to Twitter format"""
    print("\n" + "=" * 60)
    print("TWITTER EXPORT EXAMPLE")
    print("=" * 60)

    exporter = TwitterExporter()

    # Export daily summary
    print("\n1. Exporting daily summary...")
    filepath = exporter.export_daily_summary_to_file()
    if filepath:
        print(f"   Saved to: {filepath}")

        # Read and display
        with open(filepath, "r") as f:
            print("\n" + f.read())

    # Export specific alert
    session = get_session()
    alert = session.query(TrendAlert).order_by(TrendAlert.created_at.desc()).first()

    if alert:
        print("\n2. Exporting alert thread...")
        filepath = exporter.export_alert_to_file(alert)
        print(f"   Saved to: {filepath}")

    session.close()


def example_validation():
    """Example: Validate prediction accuracy"""
    print("\n" + "=" * 60)
    print("VALIDATION EXAMPLE")
    print("=" * 60)

    backtester = TrendBacktester()

    # Generate validation report
    print("\n" + backtester.generate_validation_report())

    # Get best predictions
    best = backtester.get_best_predictions(limit=5)

    if best:
        print("\nBest Predictions:")
        for i, alert in enumerate(best, 1):
            print(f"\n{i}. {alert.trend_name}")
            print(f"   Confidence: {alert.confidence:.0%}")
            print(f"   Predicted: {alert.predicted_national_date}")
            print(f"   Actual: {alert.actual_national_date}")


def example_city_specific_scraping():
    """Example: Scrape specific city only"""
    print("\n" + "=" * 60)
    print("CITY-SPECIFIC SCRAPING EXAMPLE")
    print("=" * 60)

    scraper = ScraperManager()

    # Scrape only Boston
    print("\nScraping Boston sources...")
    articles = scraper.scrape_city("Boston")
    print(f"Found {len(articles)} articles from Boston")

    for article in articles[:3]:
        print(f"\n- {article.title[:80]}...")
        print(f"  Source: {article.source}")


def main():
    """Run all examples"""
    print("\n")
    print("╔" + "=" * 58 + "╗")
    print("║  NATIONAL NEWS TREND PREDICTOR - USAGE EXAMPLES          ║")
    print("╚" + "=" * 58 + "╝")

    # Run examples
    example_basic_workflow()
    example_get_top_trends()
    example_analyze_specific_trend()
    example_export_to_twitter()
    example_validation()
    example_city_specific_scraping()

    print("\n" + "=" * 60)
    print("EXAMPLES COMPLETE")
    print("=" * 60)
    print("\nFor more information, see README.md")
    print("To start the full system: python -m src.scheduler schedule")
    print("To start the dashboard: python -m src.dashboard.app")
    print()


if __name__ == "__main__":
    main()
