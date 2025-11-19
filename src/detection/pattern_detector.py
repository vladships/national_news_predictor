"""
Pattern detection system for identifying emerging national trends.
"""

from typing import List, Dict, Tuple
from datetime import datetime, timedelta
from collections import defaultdict
from loguru import logger
from sqlalchemy import func
import numpy as np

from ..database import get_session, ExtractedTrend, TrendPattern, NationalCoverage


class PatternDetector:
    """Detect patterns in local news that predict national trends"""

    def __init__(self, min_cities: int = 3, time_window_days: int = 14):
        """
        Args:
            min_cities: Minimum cities required to consider a pattern
            time_window_days: Time window to look for patterns
        """
        self.min_cities = min_cities
        self.time_window_days = time_window_days

    def detect_patterns(self) -> List[TrendPattern]:
        """Detect emerging patterns across cities"""
        session = get_session()
        patterns = []

        try:
            # Get recent trends
            cutoff_date = datetime.utcnow() - timedelta(days=self.time_window_days)

            trends = (
                session.query(ExtractedTrend)
                .filter(ExtractedTrend.published_at >= cutoff_date)
                .all()
            )

            # Group trends by normalized name
            trend_groups = self._group_trends(trends)

            logger.info(f"Found {len(trend_groups)} unique trend patterns")

            # Analyze each trend group
            for trend_name, trend_list in trend_groups.items():
                if len(set(t.city for t in trend_list)) >= self.min_cities:
                    pattern = self._analyze_trend_group(trend_name, trend_list)
                    if pattern:
                        patterns.append(pattern)

            logger.info(f"Detected {len(patterns)} significant patterns")

        except Exception as e:
            logger.error(f"Error detecting patterns: {e}")

        finally:
            session.close()

        return patterns

    def _group_trends(self, trends: List[ExtractedTrend]) -> Dict[str, List]:
        """Group similar trends together"""
        groups = defaultdict(list)

        for trend in trends:
            # Normalize trend name for grouping
            normalized_name = self._normalize_name(trend.trend_name)
            groups[normalized_name].append(trend)

        return groups

    def _normalize_name(self, name: str) -> str:
        """Normalize trend name for matching"""
        # Convert to lowercase
        name = name.lower().strip()

        # Remove common variations
        replacements = {
            "shortages": "shortage",
            "crises": "crisis",
            "increases": "increase",
            "spikes": "spike",
        }

        for old, new in replacements.items():
            name = name.replace(old, new)

        return name

    def _analyze_trend_group(
        self, trend_name: str, trends: List[ExtractedTrend]
    ) -> TrendPattern:
        """Analyze a group of related trends"""
        # Get unique cities
        cities = list(set(t.city for t in trends))
        num_cities = len(cities)

        # Sort trends by date
        sorted_trends = sorted(trends, key=lambda t: t.published_at)

        # Get date range
        first_detected = sorted_trends[0].published_at
        last_updated = sorted_trends[-1].published_at

        # Determine category (most common)
        categories = [t.category for t in trends if t.category]
        category = max(set(categories), key=categories.count) if categories else "other"

        # Calculate if this pattern already exists
        session = get_session()
        existing = (
            session.query(TrendPattern).filter_by(trend_name=trend_name).first()
        )

        if existing:
            # Update existing pattern
            pattern = existing
            pattern.cities = cities
            pattern.num_cities = num_cities
            pattern.last_updated = last_updated
        else:
            # Create new pattern
            pattern = TrendPattern(
                trend_name=trend_name,
                category=category,
                first_detected=first_detected,
                last_updated=last_updated,
                cities=cities,
                num_cities=num_cities,
                status="emerging",
            )

        session.close()

        return pattern

    def calculate_time_lag(
        self, pattern: TrendPattern
    ) -> Tuple[float, List[Dict]]:
        """Calculate time lag between local emergence and national coverage"""
        session = get_session()

        try:
            # Find national coverage for this trend
            national_coverage = (
                session.query(NationalCoverage)
                .filter(
                    NationalCoverage.trend_name == pattern.trend_name,
                    NationalCoverage.covered_at >= pattern.first_detected,
                )
                .order_by(NationalCoverage.covered_at)
                .all()
            )

            if not national_coverage:
                return None, []

            # Calculate lag for each national mention
            lags = []
            for coverage in national_coverage:
                lag_days = (coverage.covered_at - pattern.first_detected).days
                lags.append(
                    {
                        "source": coverage.source,
                        "covered_at": coverage.covered_at,
                        "lag_days": lag_days,
                    }
                )

            # Calculate average lag
            avg_lag = np.mean([l["lag_days"] for l in lags])

            return avg_lag, lags

        except Exception as e:
            logger.error(f"Error calculating time lag: {e}")
            return None, []

        finally:
            session.close()

    def update_patterns(self) -> int:
        """Update all pattern records in database"""
        patterns = self.detect_patterns()
        session = get_session()
        updated = 0

        try:
            for pattern in patterns:
                # Check if pattern exists
                existing = (
                    session.query(TrendPattern)
                    .filter_by(trend_name=pattern.trend_name)
                    .first()
                )

                if existing:
                    # Update existing
                    existing.cities = pattern.cities
                    existing.num_cities = pattern.num_cities
                    existing.last_updated = pattern.last_updated
                    existing.category = pattern.category
                else:
                    # Add new
                    session.add(pattern)

                updated += 1

            session.commit()
            logger.info(f"Updated {updated} patterns in database")

        except Exception as e:
            session.rollback()
            logger.error(f"Error updating patterns: {e}")

        finally:
            session.close()

        return updated

    def get_active_patterns(self, min_score: float = 0.5) -> List[TrendPattern]:
        """Get currently active patterns above score threshold"""
        session = get_session()

        try:
            patterns = (
                session.query(TrendPattern)
                .filter(
                    TrendPattern.status.in_(["emerging", "active"]),
                    TrendPattern.overall_score >= min_score,
                )
                .order_by(TrendPattern.overall_score.desc())
                .all()
            )

            return patterns

        finally:
            session.close()

    def analyze_geographic_spread(self, pattern: TrendPattern) -> Dict:
        """Analyze geographic spread of a trend"""
        session = get_session()

        try:
            # Get all trends for this pattern
            trends = (
                session.query(ExtractedTrend)
                .filter(ExtractedTrend.trend_name == pattern.trend_name)
                .all()
            )

            # Group by state
            states = defaultdict(list)
            for trend in trends:
                states[trend.state].append(trend.city)

            # Calculate diversity metrics
            num_states = len(states)
            num_cities = len(set(t.city for t in trends))

            # Regional distribution
            regions = self._map_states_to_regions(list(states.keys()))
            num_regions = len(set(regions.values()))

            return {
                "num_states": num_states,
                "num_cities": num_cities,
                "num_regions": num_regions,
                "states": dict(states),
                "regions": regions,
            }

        finally:
            session.close()

    def _map_states_to_regions(self, states: List[str]) -> Dict[str, str]:
        """Map states to US regions"""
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

        # Reverse mapping
        state_to_region = {}
        for region, state_list in region_map.items():
            for state in state_list:
                state_to_region[state] = region

        return {state: state_to_region.get(state, "Unknown") for state in states}


if __name__ == "__main__":
    detector = PatternDetector(min_cities=3)
    patterns = detector.detect_patterns()
    detector.update_patterns()
