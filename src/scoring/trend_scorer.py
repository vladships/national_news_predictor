"""
Trend scoring system to prioritize and rank emerging trends.
"""

from typing import List, Dict
from datetime import datetime, timedelta
from loguru import logger
import numpy as np

from ..database import get_session, TrendPattern, ExtractedTrend, TrendAlert


class TrendScorer:
    """Score trends based on velocity, geographic diversity, and intensity"""

    def __init__(self):
        self.weights = {
            "velocity": 0.35,  # How fast it's spreading
            "geographic_diversity": 0.35,  # How widespread
            "intensity": 0.30,  # Media coverage intensity
        }

    def score_pattern(self, pattern: TrendPattern) -> Dict[str, float]:
        """Calculate comprehensive score for a trend pattern"""
        session = get_session()

        try:
            # Get all related trends
            trends = (
                session.query(ExtractedTrend)
                .filter(ExtractedTrend.trend_name == pattern.trend_name)
                .order_by(ExtractedTrend.published_at)
                .all()
            )

            if not trends:
                return {"velocity": 0, "geographic_diversity": 0, "intensity": 0, "overall": 0}

            # Calculate individual scores
            velocity_score = self._calculate_velocity(trends)
            geo_score = self._calculate_geographic_diversity(trends)
            intensity_score = self._calculate_intensity(trends)

            # Calculate overall score
            overall_score = (
                velocity_score * self.weights["velocity"]
                + geo_score * self.weights["geographic_diversity"]
                + intensity_score * self.weights["intensity"]
            )

            # Calculate prediction confidence
            confidence = self._calculate_confidence(
                velocity_score, geo_score, intensity_score, len(trends)
            )

            scores = {
                "velocity": velocity_score,
                "geographic_diversity": geo_score,
                "intensity": intensity_score,
                "overall": overall_score,
                "confidence": confidence,
            }

            return scores

        finally:
            session.close()

    def _calculate_velocity(self, trends: List[ExtractedTrend]) -> float:
        """Calculate how fast the trend is spreading"""
        if len(trends) < 2:
            return 0.0

        # Sort by date
        sorted_trends = sorted(trends, key=lambda t: t.published_at)

        # Calculate time windows
        time_windows = [7, 14, 21]  # days
        velocity_scores = []

        for window_days in time_windows:
            cutoff = datetime.utcnow() - timedelta(days=window_days)
            recent_trends = [t for t in sorted_trends if t.published_at >= cutoff]

            if len(recent_trends) >= 2:
                # Count unique cities in this window
                recent_cities = len(set(t.city for t in recent_trends))

                # Calculate growth rate
                days_elapsed = (
                    sorted_trends[-1].published_at - recent_trends[0].published_at
                ).days
                if days_elapsed > 0:
                    cities_per_day = recent_cities / days_elapsed
                    velocity_scores.append(min(1.0, cities_per_day * 5))  # Normalize

        if not velocity_scores:
            return 0.0

        # Weight recent velocity more heavily
        if len(velocity_scores) >= 2:
            return velocity_scores[0] * 0.5 + velocity_scores[-1] * 0.5
        else:
            return velocity_scores[0]

    def _calculate_geographic_diversity(self, trends: List[ExtractedTrend]) -> float:
        """Calculate geographic spread of the trend"""
        unique_cities = set(t.city for t in trends)
        unique_states = set(t.state for t in trends)

        # Map states to regions
        regions = self._get_regions(list(unique_states))
        unique_regions = len(set(regions.values()))

        # Scoring components
        city_score = min(1.0, len(unique_cities) / 20)  # 20 cities = max score
        state_score = min(1.0, len(unique_states) / 15)  # 15 states = max score
        region_score = min(1.0, unique_regions / 4)  # 4+ regions = max score

        # Weighted combination
        diversity_score = city_score * 0.4 + state_score * 0.4 + region_score * 0.2

        return diversity_score

    def _calculate_intensity(self, trends: List[ExtractedTrend]) -> float:
        """Calculate media coverage intensity"""
        # Number of articles
        article_count = len(trends)
        article_score = min(1.0, article_count / 50)  # 50 articles = max

        # Average confidence of extracted trends
        avg_confidence = np.mean([t.confidence for t in trends if t.confidence])

        # Recency - more recent trends score higher
        if trends:
            days_since_latest = (
                datetime.utcnow() - max(t.published_at for t in trends)
            ).days
            recency_score = max(0, 1.0 - (days_since_latest / 30))  # Decay over 30 days
        else:
            recency_score = 0

        # Combine scores
        intensity = article_score * 0.4 + avg_confidence * 0.3 + recency_score * 0.3

        return intensity

    def _calculate_confidence(
        self,
        velocity: float,
        geographic: float,
        intensity: float,
        num_mentions: int,
    ) -> float:
        """Calculate prediction confidence"""
        # Base confidence from component scores
        base_confidence = (velocity + geographic + intensity) / 3

        # Boost confidence with more data points
        data_bonus = min(0.2, num_mentions / 100)

        # Penalize if any score is very low
        min_score = min(velocity, geographic, intensity)
        if min_score < 0.2:
            penalty = 0.2
        else:
            penalty = 0

        confidence = base_confidence + data_bonus - penalty

        return max(0, min(1.0, confidence))

    def _get_regions(self, states: List[str]) -> Dict[str, str]:
        """Map states to regions"""
        region_map = {
            "Northeast": ["ME", "NH", "VT", "MA", "RI", "CT", "NY", "NJ", "PA"],
            "Southeast": [
                "DE",
                "MD",
                "DC",
                "VA",
                "WV",
                "NC",
                "SC",
                "GA",
                "FL",
                "KY",
                "TN",
                "AL",
                "MS",
                "AR",
                "LA",
            ],
            "Midwest": [
                "OH",
                "IN",
                "IL",
                "MI",
                "WI",
                "MN",
                "IA",
                "MO",
                "ND",
                "SD",
                "NE",
                "KS",
            ],
            "Southwest": ["OK", "TX", "NM", "AZ"],
            "West": [
                "MT",
                "ID",
                "WY",
                "CO",
                "UT",
                "NV",
                "CA",
                "OR",
                "WA",
                "AK",
                "HI",
            ],
        }

        state_to_region = {}
        for region, state_list in region_map.items():
            for state in state_list:
                state_to_region[state] = region

        return {state: state_to_region.get(state, "Unknown") for state in states}

    def update_all_scores(self) -> int:
        """Update scores for all active patterns"""
        session = get_session()
        updated = 0

        try:
            patterns = (
                session.query(TrendPattern)
                .filter(TrendPattern.status.in_(["emerging", "active"]))
                .all()
            )

            logger.info(f"Updating scores for {len(patterns)} patterns...")

            for pattern in patterns:
                try:
                    scores = self.score_pattern(pattern)

                    # Update pattern with scores
                    pattern.velocity_score = scores["velocity"]
                    pattern.geographic_diversity_score = scores["geographic_diversity"]
                    pattern.intensity_score = scores["intensity"]
                    pattern.overall_score = scores["overall"]
                    pattern.prediction_confidence = scores["confidence"]

                    updated += 1

                except Exception as e:
                    logger.error(f"Error scoring pattern {pattern.trend_name}: {e}")

            session.commit()
            logger.info(f"Updated scores for {updated} patterns")

        except Exception as e:
            session.rollback()
            logger.error(f"Error updating scores: {e}")

        finally:
            session.close()

        return updated

    def generate_alerts(self, score_threshold: float = 0.6) -> List[TrendAlert]:
        """Generate alerts for high-scoring trends"""
        session = get_session()
        alerts = []

        try:
            # Get high-scoring patterns without recent alerts
            patterns = (
                session.query(TrendPattern)
                .filter(
                    TrendPattern.overall_score >= score_threshold,
                    TrendPattern.status.in_(["emerging", "active"]),
                )
                .all()
            )

            for pattern in patterns:
                # Check if alert already exists in last 24 hours
                recent_alert = (
                    session.query(TrendAlert)
                    .filter(
                        TrendAlert.trend_name == pattern.trend_name,
                        TrendAlert.created_at
                        >= datetime.utcnow() - timedelta(days=1),
                    )
                    .first()
                )

                if not recent_alert:
                    alert = self._create_alert(pattern)
                    alerts.append(alert)
                    session.add(alert)

            session.commit()
            logger.info(f"Generated {len(alerts)} new alerts")

        except Exception as e:
            session.rollback()
            logger.error(f"Error generating alerts: {e}")

        finally:
            session.close()

        return alerts

    def _create_alert(self, pattern: TrendPattern) -> TrendAlert:
        """Create alert for a trending pattern"""
        # Calculate predicted national coverage date
        # Assume 10-15 day lag based on historical data
        predicted_days = 12
        predicted_date = datetime.utcnow() + timedelta(days=predicted_days)

        # Create alert message
        message = self._format_alert_message(pattern, predicted_days)

        alert = TrendAlert(
            pattern_id=pattern.id,
            trend_name=pattern.trend_name,
            alert_message=message,
            confidence=pattern.prediction_confidence,
            predicted_national_date=predicted_date,
            num_cities=pattern.num_cities,
            velocity=pattern.velocity_score,
            geographic_diversity=pattern.geographic_diversity_score,
        )

        return alert

    def _format_alert_message(self, pattern: TrendPattern, predicted_days: int) -> str:
        """Format alert message"""
        # Calculate change from previous week
        session = get_session()
        week_ago = datetime.utcnow() - timedelta(days=7)

        trends_this_week = (
            session.query(ExtractedTrend)
            .filter(
                ExtractedTrend.trend_name == pattern.trend_name,
                ExtractedTrend.published_at >= week_ago,
            )
            .count()
        )

        trends_last_week = (
            session.query(ExtractedTrend)
            .filter(
                ExtractedTrend.trend_name == pattern.trend_name,
                ExtractedTrend.published_at >= week_ago - timedelta(days=7),
                ExtractedTrend.published_at < week_ago,
            )
            .count()
        )

        session.close()

        if trends_last_week > 0:
            percent_change = int(
                ((trends_this_week - trends_last_week) / trends_last_week) * 100
            )
            change_text = f"up {percent_change}%" if percent_change > 0 else f"down {abs(percent_change)}%"
        else:
            change_text = "new trend"

        message = (
            f"ALERT: '{pattern.trend_name}' mentioned in {pattern.num_cities} cities this week "
            f"({change_text} from last week). "
            f"Prediction: National media coverage in {predicted_days} days. "
            f"Confidence: {int(pattern.prediction_confidence * 100)}%"
        )

        return message


if __name__ == "__main__":
    scorer = TrendScorer()
    scorer.update_all_scores()
    alerts = scorer.generate_alerts()
    for alert in alerts:
        print(alert.alert_message)
