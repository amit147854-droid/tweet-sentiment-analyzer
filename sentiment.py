import re
from dataclasses import dataclass
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer


@dataclass
class SentimentResult:
    text: str
    sentiment: str
    score: float


class SentimentAnalyzer:
    def __init__(self):
        self.analyzer = SentimentIntensityAnalyzer()
    
    def clean_text(self, text: str) -> str:
        """Clean tweet text by removing URLs, mentions, and excessive whitespace."""
        # Remove URLs
        text = re.sub(r'http\S+|www\S+|https\S+', '', text, flags=re.IGNORECASE)
        # Remove mentions
        text = re.sub(r'@\w+', '', text)
        # Remove hashtags symbols (keep the word)
        text = re.sub(r'#(\w+)', r'\1', text)
        # Remove extra whitespace
        text = re.sub(r'\s+', ' ', text).strip()
        return text
    
    def analyze(self, text: str) -> SentimentResult:
        """Analyze sentiment of a single text."""
        cleaned = self.clean_text(text)
        scores = self.analyzer.polarity_scores(cleaned)
        compound = scores['compound']
        
        if compound >= 0.05:
            sentiment = "Positive"
        elif compound <= -0.05:
            sentiment = "Negative"
        else:
            sentiment = "Neutral"
        
        return SentimentResult(
            text=text,
            sentiment=sentiment,
            score=round(compound, 3)
        )
    
    def analyze_batch(self, texts: list[str]) -> list[SentimentResult]:
        """Analyze sentiment for a batch of texts."""
        return [self.analyze(text) for text in texts]


# Singleton instance
_analyzer: SentimentAnalyzer | None = None


def get_analyzer() -> SentimentAnalyzer:
    global _analyzer
    if _analyzer is None:
        _analyzer = SentimentAnalyzer()
    return _analyzer
