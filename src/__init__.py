"""
National News Trend Predictor

A system that scrapes local news and predicts national trends before they break.
"""

__version__ = "1.0.0"
__author__ = "National News Predictor Team"

from .database import init_db, get_session
from .scrapers import ScraperManager
from .nlp import TrendExtractor
from .detection import PatternDetector
from .scoring import TrendScorer
from .export import TwitterExporter
from .validation import TrendBacktester
from .dashboard import TrendDashboard

__all__ = [
    "init_db",
    "get_session",
    "ScraperManager",
    "TrendExtractor",
    "PatternDetector",
    "TrendScorer",
    "TwitterExporter",
    "TrendBacktester",
    "TrendDashboard",
]
