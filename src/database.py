"""
Database models and connection management for the news predictor system.
"""

from sqlalchemy import create_engine, Column, Integer, String, DateTime, Float, JSON, Text, Index
from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker
from datetime import datetime
import os
from dotenv import load_dotenv

load_dotenv()

Base = declarative_base()


class NewsArticle(Base):
    """Stores scraped news articles"""
    __tablename__ = 'news_articles'

    id = Column(Integer, primary_key=True)
    url = Column(String(500), unique=True, nullable=False)
    title = Column(String(500))
    content = Column(Text)
    source = Column(String(200))  # newspaper name, TV station, etc.
    city = Column(String(100))
    state = Column(String(50))
    scraped_at = Column(DateTime, default=datetime.utcnow)
    published_at = Column(DateTime)
    source_type = Column(String(50))  # 'newspaper', 'tv', 'reddit', 'nextdoor'

    __table_args__ = (
        Index('idx_city_published', 'city', 'published_at'),
        Index('idx_source_published', 'source', 'published_at'),
    )


class ExtractedTrend(Base):
    """Stores NLP-extracted trends from articles"""
    __tablename__ = 'extracted_trends'

    id = Column(Integer, primary_key=True)
    article_id = Column(Integer, nullable=False)
    category = Column(String(100))  # 'crime', 'economic', 'health', 'political', 'social'
    trend_name = Column(String(200))  # normalized trend name (e.g., 'teacher shortage')
    keywords = Column(JSON)  # list of related keywords
    sentiment = Column(Float)  # -1 to 1
    entities = Column(JSON)  # extracted named entities
    city = Column(String(100))
    state = Column(String(50))
    extracted_at = Column(DateTime, default=datetime.utcnow)
    published_at = Column(DateTime)
    confidence = Column(Float)  # NLP confidence score

    __table_args__ = (
        Index('idx_trend_city_date', 'trend_name', 'city', 'published_at'),
        Index('idx_category_date', 'category', 'published_at'),
    )


class TrendPattern(Base):
    """Detected patterns across multiple cities"""
    __tablename__ = 'trend_patterns'

    id = Column(Integer, primary_key=True)
    trend_name = Column(String(200), nullable=False)
    category = Column(String(100))
    first_detected = Column(DateTime)
    last_updated = Column(DateTime, default=datetime.utcnow)

    # Cities where this trend appeared
    cities = Column(JSON)  # list of cities
    num_cities = Column(Integer, default=0)

    # Scoring metrics
    velocity_score = Column(Float)  # how fast it's spreading
    geographic_diversity_score = Column(Float)  # spread across regions
    intensity_score = Column(Float)  # media coverage intensity
    overall_score = Column(Float)  # combined score

    # Time lag analysis
    avg_time_lag_days = Column(Float)  # average days until national coverage

    # Status
    status = Column(String(50))  # 'emerging', 'active', 'peaked', 'national'
    prediction_confidence = Column(Float)

    __table_args__ = (
        Index('idx_trend_status', 'trend_name', 'status'),
        Index('idx_score_date', 'overall_score', 'last_updated'),
    )


class TrendAlert(Base):
    """Generated alerts for trending topics"""
    __tablename__ = 'trend_alerts'

    id = Column(Integer, primary_key=True)
    pattern_id = Column(Integer, nullable=False)
    trend_name = Column(String(200))
    alert_message = Column(Text)
    confidence = Column(Float)
    predicted_national_date = Column(DateTime)
    created_at = Column(DateTime, default=datetime.utcnow)

    # Metrics at time of alert
    num_cities = Column(Integer)
    velocity = Column(Float)
    geographic_diversity = Column(Float)

    # Validation
    was_accurate = Column(Integer)  # null, 0 (false), 1 (true)
    actual_national_date = Column(DateTime)

    __table_args__ = (
        Index('idx_alert_date', 'created_at'),
    )


class NationalCoverage(Base):
    """Track when trends hit national media"""
    __tablename__ = 'national_coverage'

    id = Column(Integer, primary_key=True)
    trend_name = Column(String(200))
    source = Column(String(200))  # CNN, NYT, etc.
    url = Column(String(500))
    covered_at = Column(DateTime)
    scraped_at = Column(DateTime, default=datetime.utcnow)

    __table_args__ = (
        Index('idx_trend_coverage', 'trend_name', 'covered_at'),
    )


class ScraperConfig(Base):
    """Configuration for different scraper sources"""
    __tablename__ = 'scraper_configs'

    id = Column(Integer, primary_key=True)
    city = Column(String(100))
    state = Column(String(50))
    source_name = Column(String(200))
    source_type = Column(String(50))
    source_url = Column(String(500))
    scraper_class = Column(String(100))  # which scraper to use
    config = Column(JSON)  # scraper-specific config
    is_active = Column(Integer, default=1)
    last_scraped = Column(DateTime)

    __table_args__ = (
        Index('idx_city_source', 'city', 'source_name'),
    )


# Database connection
def get_engine():
    """Create database engine"""
    db_url = os.getenv('DATABASE_URL', 'postgresql://user:password@localhost:5432/news_predictor')
    return create_engine(db_url, echo=False)


def get_session():
    """Get database session"""
    engine = get_engine()
    Session = sessionmaker(bind=engine)
    return Session()


def init_db():
    """Initialize database tables"""
    engine = get_engine()
    Base.metadata.create_all(engine)
    print("Database initialized successfully")


if __name__ == '__main__':
    init_db()
