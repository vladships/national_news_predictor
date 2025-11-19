"""
NLP pipeline for extracting trends from news articles.
"""

import spacy
from typing import List, Dict, Tuple
from collections import Counter
from datetime import datetime
from textblob import TextBlob
from loguru import logger
import re

from ..database import get_session, NewsArticle, ExtractedTrend


class TrendExtractor:
    """Extract and categorize trends from news articles"""

    # Category keywords for classification
    CATEGORY_KEYWORDS = {
        "crime": [
            "arrest",
            "police",
            "crime",
            "murder",
            "theft",
            "robbery",
            "assault",
            "shooting",
            "violence",
            "gang",
            "drug",
            "fentanyl",
            "carjacking",
            "burglary",
        ],
        "economic": [
            "economy",
            "jobs",
            "unemployment",
            "business",
            "housing",
            "rent",
            "inflation",
            "prices",
            "shortage",
            "layoff",
            "bankruptcy",
            "market",
            "recession",
            "wage",
        ],
        "health": [
            "health",
            "hospital",
            "disease",
            "outbreak",
            "covid",
            "flu",
            "mental health",
            "healthcare",
            "epidemic",
            "vaccine",
            "pandemic",
            "medical",
            "patients",
        ],
        "political": [
            "mayor",
            "council",
            "election",
            "vote",
            "politics",
            "government",
            "legislation",
            "policy",
            "governor",
            "congress",
            "campaign",
            "ballot",
            "referendum",
        ],
        "social": [
            "protest",
            "demonstration",
            "community",
            "education",
            "school",
            "teacher",
            "homeless",
            "immigration",
            "activism",
            "social",
            "movement",
            "strike",
        ],
    }

    # Trend patterns to extract
    TREND_PATTERNS = [
        # "X shortage"
        (r"(\w+(?:\s+\w+)?)\s+shortage", "shortage"),
        # "X crisis"
        (r"(\w+(?:\s+\w+)?)\s+crisis", "crisis"),
        # "X increase/spike/surge"
        (r"(\w+(?:\s+\w+)?)\s+(?:increase|spike|surge|rising|soaring)", "increase"),
        # "X decrease/drop/decline"
        (r"(\w+(?:\s+\w+)?)\s+(?:decrease|drop|decline|falling|plummeting)", "decrease"),
        # "growing X problem"
        (r"growing\s+(\w+(?:\s+\w+)?)\s+problem", "problem"),
    ]

    def __init__(self, model: str = "en_core_web_sm"):
        """Initialize NLP models"""
        try:
            self.nlp = spacy.load(model)
        except OSError:
            logger.warning(
                f"spaCy model {model} not found. Download with: python -m spacy download {model}"
            )
            self.nlp = None

    def extract_from_article(
        self, article: NewsArticle, confidence_threshold: float = 0.3
    ) -> List[ExtractedTrend]:
        """Extract trends from a single article"""
        if not self.nlp:
            logger.warning("NLP model not loaded, skipping extraction")
            return []

        trends = []
        text = f"{article.title} {article.content}"

        # Categorize article
        category = self._categorize_article(text)

        # Extract sentiment
        sentiment = self._analyze_sentiment(text)

        # Extract entities
        entities = self._extract_entities(text)

        # Extract trend patterns
        detected_trends = self._detect_trends(text)

        # Create ExtractedTrend objects
        for trend_name, keywords, confidence in detected_trends:
            if confidence >= confidence_threshold:
                trend = ExtractedTrend(
                    article_id=article.id,
                    category=category,
                    trend_name=trend_name,
                    keywords=keywords,
                    sentiment=sentiment,
                    entities=entities,
                    city=article.city,
                    state=article.state,
                    published_at=article.published_at,
                    confidence=confidence,
                )
                trends.append(trend)

        return trends

    def _categorize_article(self, text: str) -> str:
        """Categorize article into one of the main categories"""
        text_lower = text.lower()
        category_scores = {}

        for category, keywords in self.CATEGORY_KEYWORDS.items():
            score = sum(1 for keyword in keywords if keyword in text_lower)
            category_scores[category] = score

        if not category_scores or max(category_scores.values()) == 0:
            return "other"

        return max(category_scores, key=category_scores.get)

    def _analyze_sentiment(self, text: str) -> float:
        """Analyze sentiment of text (-1 to 1)"""
        try:
            blob = TextBlob(text)
            return blob.sentiment.polarity
        except:
            return 0.0

    def _extract_entities(self, text: str) -> Dict:
        """Extract named entities from text"""
        if not self.nlp:
            return {}

        doc = self.nlp(text[:100000])  # Limit text size for performance
        entities = {
            "PERSON": [],
            "ORG": [],
            "GPE": [],  # Geopolitical entities
            "LOC": [],
        }

        for ent in doc.ents:
            if ent.label_ in entities:
                entities[ent.label_].append(ent.text)

        # Get unique entities
        for key in entities:
            entities[key] = list(set(entities[key]))[:10]  # Top 10

        return entities

    def _detect_trends(self, text: str) -> List[Tuple[str, List[str], float]]:
        """Detect trend patterns in text"""
        text_lower = text.lower()
        detected = []

        # Pattern-based detection
        for pattern, trend_type in self.TREND_PATTERNS:
            matches = re.finditer(pattern, text_lower)
            for match in matches:
                trend_name = self._normalize_trend_name(match.group(1), trend_type)
                keywords = self._extract_related_keywords(text_lower, match.group(0))
                confidence = self._calculate_confidence(text, trend_name, keywords)
                detected.append((trend_name, keywords, confidence))

        # Noun phrase extraction for additional trends
        if self.nlp:
            doc = self.nlp(text[:50000])
            noun_phrases = self._extract_key_noun_phrases(doc)
            for phrase in noun_phrases:
                if not any(phrase == d[0] for d in detected):  # Avoid duplicates
                    keywords = [phrase]
                    confidence = self._calculate_confidence(text, phrase, keywords)
                    if confidence > 0.4:
                        detected.append((phrase, keywords, confidence))

        # Deduplicate and return top trends
        return self._deduplicate_trends(detected)[:10]

    def _normalize_trend_name(self, raw_name: str, trend_type: str) -> str:
        """Normalize trend name"""
        # Clean up the name
        name = raw_name.strip()

        # Add trend type if not already present
        if trend_type not in name:
            name = f"{name} {trend_type}"

        return name

    def _extract_related_keywords(self, text: str, match: str) -> List[str]:
        """Extract keywords related to the matched trend"""
        # Get words around the match
        match_pos = text.find(match)
        if match_pos == -1:
            return [match]

        window_start = max(0, match_pos - 100)
        window_end = min(len(text), match_pos + len(match) + 100)
        context = text[window_start:window_end]

        # Extract important words
        words = re.findall(r"\b\w{4,}\b", context)
        word_freq = Counter(words)

        # Return top keywords
        top_keywords = [word for word, count in word_freq.most_common(5)]
        return top_keywords if top_keywords else [match]

    def _extract_key_noun_phrases(self, doc) -> List[str]:
        """Extract key noun phrases from spaCy doc"""
        noun_phrases = []

        for chunk in doc.noun_chunks:
            # Filter out very common/short phrases
            if len(chunk.text) > 5 and chunk.root.pos_ == "NOUN":
                noun_phrases.append(chunk.text.lower())

        # Count frequency
        phrase_freq = Counter(noun_phrases)

        # Return phrases that appear multiple times
        return [phrase for phrase, count in phrase_freq.most_common(20) if count >= 2]

    def _calculate_confidence(
        self, text: str, trend_name: str, keywords: List[str]
    ) -> float:
        """Calculate confidence score for a trend"""
        text_lower = text.lower()
        trend_lower = trend_name.lower()

        # Count occurrences
        occurrences = text_lower.count(trend_lower)

        # Count keyword occurrences
        keyword_count = sum(text_lower.count(kw.lower()) for kw in keywords)

        # Calculate score
        score = min(1.0, (occurrences * 0.3 + keyword_count * 0.1))

        # Boost score if trend appears in title
        if trend_lower in text_lower[:200]:
            score += 0.3

        return min(1.0, score)

    def _deduplicate_trends(
        self, trends: List[Tuple[str, List[str], float]]
    ) -> List[Tuple[str, List[str], float]]:
        """Remove duplicate/similar trends"""
        unique_trends = {}

        for trend_name, keywords, confidence in trends:
            # Use normalized name as key
            key = trend_name.lower().strip()

            if key not in unique_trends or confidence > unique_trends[key][2]:
                unique_trends[key] = (trend_name, keywords, confidence)

        # Sort by confidence
        return sorted(unique_trends.values(), key=lambda x: x[2], reverse=True)

    def process_batch(self, article_ids: List[int] = None, limit: int = 100) -> int:
        """Process a batch of articles"""
        session = get_session()
        processed = 0

        try:
            # Get articles to process
            query = session.query(NewsArticle)

            if article_ids:
                query = query.filter(NewsArticle.id.in_(article_ids))
            else:
                # Get recent unprocessed articles
                processed_ids = (
                    session.query(ExtractedTrend.article_id).distinct().subquery()
                )
                query = query.filter(~NewsArticle.id.in_(processed_ids))

            articles = query.limit(limit).all()

            logger.info(f"Processing {len(articles)} articles...")

            for article in articles:
                try:
                    trends = self.extract_from_article(article)

                    # Save trends
                    for trend in trends:
                        session.add(trend)

                    processed += 1

                    if processed % 10 == 0:
                        logger.info(f"Processed {processed} articles...")

                except Exception as e:
                    logger.error(f"Error processing article {article.id}: {e}")
                    continue

            session.commit()
            logger.info(f"Successfully processed {processed} articles")

        except Exception as e:
            session.rollback()
            logger.error(f"Error in batch processing: {e}")

        finally:
            session.close()

        return processed


if __name__ == "__main__":
    extractor = TrendExtractor()
    extractor.process_batch(limit=50)
