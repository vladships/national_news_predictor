"""
Historical validation and backtesting system.
"""

from typing import List, Dict, Tuple
from datetime import datetime, timedelta
from loguru import logger
import pandas as pd
import numpy as np

from ..database import (
    get_session,
    TrendPattern,
    TrendAlert,
    NationalCoverage,
    ExtractedTrend,
)


class TrendBacktester:
    """Validate trend predictions against historical data"""

    def __init__(self):
        self.accuracy_threshold_days = 7  # Prediction within 7 days is "accurate"

    def validate_predictions(self) -> Dict:
        """Validate all predictions against actual national coverage"""
        session = get_session()
        results = {
            "total_predictions": 0,
            "validated": 0,
            "accurate": 0,
            "early": 0,
            "late": 0,
            "false_positive": 0,
            "accuracy_rate": 0.0,
            "avg_time_error": 0.0,
        }

        try:
            # Get all alerts
            alerts = session.query(TrendAlert).all()
            results["total_predictions"] = len(alerts)

            time_errors = []

            for alert in alerts:
                # Check if we have national coverage data
                coverage = (
                    session.query(NationalCoverage)
                    .filter(
                        NationalCoverage.trend_name == alert.trend_name,
                        NationalCoverage.covered_at >= alert.created_at,
                    )
                    .order_by(NationalCoverage.covered_at)
                    .first()
                )

                if coverage:
                    results["validated"] += 1

                    # Calculate time difference
                    predicted_date = alert.predicted_national_date
                    actual_date = coverage.covered_at
                    time_diff = (actual_date - predicted_date).days

                    time_errors.append(abs(time_diff))

                    # Update alert
                    alert.actual_national_date = actual_date

                    # Check accuracy
                    if abs(time_diff) <= self.accuracy_threshold_days:
                        alert.was_accurate = 1
                        results["accurate"] += 1
                    else:
                        alert.was_accurate = 0
                        if time_diff < 0:
                            results["early"] += 1
                        else:
                            results["late"] += 1

                else:
                    # Check if enough time has passed
                    days_since_prediction = (
                        datetime.utcnow() - alert.predicted_national_date
                    ).days

                    if days_since_prediction > 30:
                        # Likely false positive
                        alert.was_accurate = 0
                        results["false_positive"] += 1
                        results["validated"] += 1

            # Calculate metrics
            if results["validated"] > 0:
                results["accuracy_rate"] = results["accurate"] / results["validated"]

            if time_errors:
                results["avg_time_error"] = np.mean(time_errors)

            session.commit()

            logger.info(f"Validation Results:")
            logger.info(f"  Total Predictions: {results['total_predictions']}")
            logger.info(f"  Validated: {results['validated']}")
            logger.info(f"  Accurate: {results['accurate']}")
            logger.info(f"  Accuracy Rate: {results['accuracy_rate']:.2%}")
            logger.info(f"  Avg Time Error: {results['avg_time_error']:.1f} days")

        except Exception as e:
            session.rollback()
            logger.error(f"Error validating predictions: {e}")

        finally:
            session.close()

        return results

    def analyze_prediction_accuracy_by_category(self) -> pd.DataFrame:
        """Analyze accuracy by trend category"""
        session = get_session()

        try:
            alerts = (
                session.query(TrendAlert)
                .filter(TrendAlert.was_accurate.isnot(None))
                .all()
            )

            data = []
            for alert in alerts:
                # Get pattern to find category
                pattern = (
                    session.query(TrendPattern)
                    .filter(TrendPattern.id == alert.pattern_id)
                    .first()
                )

                if pattern:
                    data.append(
                        {
                            "category": pattern.category,
                            "accurate": alert.was_accurate == 1,
                            "trend_name": alert.trend_name,
                        }
                    )

            df = pd.DataFrame(data)

            if len(df) > 0:
                accuracy_by_category = (
                    df.groupby("category")["accurate"]
                    .agg(["sum", "count", "mean"])
                    .round(3)
                )
                accuracy_by_category.columns = [
                    "Accurate",
                    "Total",
                    "Accuracy Rate",
                ]
                return accuracy_by_category
            else:
                return pd.DataFrame()

        finally:
            session.close()

    def calculate_time_lag_statistics(self) -> Dict:
        """Calculate statistics on time lag between local and national coverage"""
        session = get_session()

        try:
            # Get validated alerts
            alerts = (
                session.query(TrendAlert)
                .filter(TrendAlert.actual_national_date.isnot(None))
                .all()
            )

            if not alerts:
                return {}

            lags = []
            for alert in alerts:
                # Get first local mention
                first_local = (
                    session.query(ExtractedTrend)
                    .filter(ExtractedTrend.trend_name == alert.trend_name)
                    .order_by(ExtractedTrend.published_at)
                    .first()
                )

                if first_local and alert.actual_national_date:
                    lag_days = (
                        alert.actual_national_date - first_local.published_at
                    ).days
                    if lag_days > 0:  # Only positive lags
                        lags.append(lag_days)

            if lags:
                stats = {
                    "mean_lag_days": np.mean(lags),
                    "median_lag_days": np.median(lags),
                    "std_lag_days": np.std(lags),
                    "min_lag_days": np.min(lags),
                    "max_lag_days": np.max(lags),
                    "percentile_25": np.percentile(lags, 25),
                    "percentile_75": np.percentile(lags, 75),
                }

                logger.info("Time Lag Statistics:")
                logger.info(f"  Mean: {stats['mean_lag_days']:.1f} days")
                logger.info(f"  Median: {stats['median_lag_days']:.1f} days")
                logger.info(
                    f"  Range: {stats['min_lag_days']}-{stats['max_lag_days']} days"
                )

                return stats
            else:
                return {}

        finally:
            session.close()

    def generate_validation_report(self) -> str:
        """Generate comprehensive validation report"""
        report = ["=" * 60]
        report.append("TREND PREDICTION VALIDATION REPORT")
        report.append(f"Generated: {datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')}")
        report.append("=" * 60)
        report.append("")

        # Overall accuracy
        results = self.validate_predictions()
        report.append("OVERALL PERFORMANCE")
        report.append("-" * 60)
        report.append(f"Total Predictions: {results['total_predictions']}")
        report.append(f"Validated: {results['validated']}")
        report.append(f"Accurate: {results['accurate']}")
        report.append(f"Early: {results['early']}")
        report.append(f"Late: {results['late']}")
        report.append(f"False Positives: {results['false_positive']}")
        report.append(f"Accuracy Rate: {results['accuracy_rate']:.2%}")
        report.append(f"Avg Time Error: {results['avg_time_error']:.1f} days")
        report.append("")

        # Category breakdown
        report.append("ACCURACY BY CATEGORY")
        report.append("-" * 60)
        category_accuracy = self.analyze_prediction_accuracy_by_category()
        if not category_accuracy.empty:
            report.append(category_accuracy.to_string())
        else:
            report.append("No validated predictions yet")
        report.append("")

        # Time lag statistics
        report.append("TIME LAG STATISTICS")
        report.append("-" * 60)
        lag_stats = self.calculate_time_lag_statistics()
        if lag_stats:
            report.append(f"Mean Lag: {lag_stats['mean_lag_days']:.1f} days")
            report.append(f"Median Lag: {lag_stats['median_lag_days']:.1f} days")
            report.append(f"Std Dev: {lag_stats['std_lag_days']:.1f} days")
            report.append(
                f"Range: {lag_stats['min_lag_days']}-{lag_stats['max_lag_days']} days"
            )
            report.append(
                f"25th-75th Percentile: {lag_stats['percentile_25']:.1f}-{lag_stats['percentile_75']:.1f} days"
            )
        else:
            report.append("Insufficient data for lag analysis")
        report.append("")

        report.append("=" * 60)

        return "\n".join(report)

    def get_best_predictions(self, limit: int = 10) -> List[TrendAlert]:
        """Get most accurate predictions"""
        session = get_session()

        try:
            alerts = (
                session.query(TrendAlert)
                .filter(TrendAlert.was_accurate == 1)
                .order_by(TrendAlert.confidence.desc())
                .limit(limit)
                .all()
            )

            return alerts

        finally:
            session.close()

    def get_missed_trends(self, limit: int = 10) -> List[Dict]:
        """Find national trends that we didn't predict"""
        session = get_session()

        try:
            # Get all national coverage
            national_trends = session.query(NationalCoverage).all()

            missed = []
            for coverage in national_trends:
                # Check if we had an alert for this trend
                alert = (
                    session.query(TrendAlert)
                    .filter(
                        TrendAlert.trend_name == coverage.trend_name,
                        TrendAlert.created_at < coverage.covered_at,
                    )
                    .first()
                )

                if not alert:
                    # Check if we had local signals
                    local_signals = (
                        session.query(ExtractedTrend)
                        .filter(
                            ExtractedTrend.trend_name == coverage.trend_name,
                            ExtractedTrend.published_at < coverage.covered_at,
                        )
                        .count()
                    )

                    missed.append(
                        {
                            "trend_name": coverage.trend_name,
                            "national_coverage": coverage.covered_at,
                            "local_signals": local_signals,
                            "source": coverage.source,
                        }
                    )

            # Sort by local signals (trends we should have caught)
            missed.sort(key=lambda x: x["local_signals"], reverse=True)

            return missed[:limit]

        finally:
            session.close()


if __name__ == "__main__":
    backtester = TrendBacktester()
    report = backtester.generate_validation_report()
    print(report)
