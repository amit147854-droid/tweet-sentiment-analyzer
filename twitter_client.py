import random
import httpx
from datetime import datetime, timezone
from config import get_settings

settings = get_settings()


class Tweet:
    def __init__(self, text: str, created_at: str | None = None, author: str | None = None):
        self.text = text
        self.created_at = created_at or datetime.now(timezone.utc).isoformat()
        self.author = author or "unknown"


class TwitterClient:
    """Client for fetching tweets from Twitter/X API v2."""
    
    BASE_URL = "https://api.twitter.com/2"
    
    def __init__(self, bearer_token: str):
        self.bearer_token = bearer_token
        self.headers = {"Authorization": f"Bearer {bearer_token}"}
    
    async def search_recent_tweets(self, hashtag: str, max_results: int = 100) -> list[Tweet]:
        """Search recent tweets by hashtag using Twitter API v2."""
        # Ensure hashtag has # prefix
        if not hashtag.startswith("#"):
            hashtag = f"#{hashtag}"
        
        query = hashtag
        url = f"{self.BASE_URL}/tweets/search/recent"
        params = {
            "query": query,
            "max_results": min(max_results, 100),
            "tweet.fields": "created_at,author_id",
        }
        
        async with httpx.AsyncClient() as client:
            response = await client.get(url, headers=self.headers, params=params, timeout=30.0)
            
            if response.status_code == 429:
                raise RateLimitError("Twitter API rate limit exceeded. Please try again later.")
            if response.status_code == 401:
                raise TwitterAuthError("Invalid Twitter API credentials.")
            if response.status_code != 200:
                raise TwitterAPIError(f"Twitter API error: {response.status_code} - {response.text}")
            
            data = response.json()
            tweets = []
            for t in data.get("data", []):
                tweets.append(Tweet(
                    text=t.get("text", ""),
                    created_at=t.get("created_at"),
                    author=t.get("author_id", "unknown")
                ))
            return tweets


class MockTwitterClient:
    """Mock client that generates sample tweets for demo purposes."""
    
    MOCK_TEMPLATES = {
        "Positive": [
            "Absolutely loving the new {topic} updates! Amazing work!",
            "This is exactly what we needed! {topic} is changing everything for the better.",
            "So impressed with how {topic} has evolved. Truly groundbreaking!",
            "The future looks bright with {topic}! Can't wait to see what's next.",
            "Best thing I've seen all week! {topic} never disappoints.",
            "Incredible progress on {topic}! Hats off to everyone involved.",
            "Just tried out {topic} and I'm blown away. 10/10 would recommend!",
            "{topic} is a game changer! So much potential here.",
            "Love seeing innovation like {topic} in the industry!",
            "What a fantastic development! {topic} is going to help so many people.",
            "This made my day! {topic} delivering exactly what was promised.",
            "So much good energy around {topic} right now! Loving it!",
            "The community around {topic} is amazing. So supportive!",
            "Finally, something truly useful! {topic} exceeded my expectations.",
            "Big fan of {topic}! Keep up the great work everyone!",
        ],
        "Negative": [
            "Really disappointed with {topic}. Expected so much more.",
            "This {topic} thing is getting out of hand. Not a fan.",
            "Can't believe how bad {topic} turned out to be. Total letdown.",
            "{topic} is just another overhyped trend that will fade away.",
            "Frustrated with the lack of progress on {topic}. What's taking so long?",
            "Not impressed with {topic} at all. So many issues still.",
            "Why does {topic} always have to be so complicated? Ugh.",
            "Missed opportunity with {topic}. Could have been so much better.",
            "Tired of hearing about {topic} when it clearly doesn't work.",
            "Another day, another {topic} disappointment. When will it end?",
            "The hype around {topic} was not worth it at all.",
            "Sad to see {topic} go in this direction. Lost a supporter here.",
            "This is why I don't trust {topic} anymore. Broken promises.",
            "{topic} needs serious improvement before I'll consider it again.",
            "What a mess! {topic} is becoming a joke at this point.",
        ],
        "Neutral": [
            "Just read an article about {topic}. Interesting perspectives.",
            "What do you all think about {topic}? I'm on the fence.",
            "The discussion around {topic} is getting interesting.",
            "Saw some news about {topic} today. Not sure what to make of it.",
            "People seem divided on {topic}. What's your take?",
            "Reading up on {topic}. Lots of different opinions out there.",
            "The latest update on {topic} is here. Thoughts?",
            "Trying to understand {topic} better. Any resources?",
            "{topic} in the news again. Let's see how this plays out.",
            "Interesting developments with {topic} lately. Worth watching.",
            "Been following {topic} for a while. Still undecided.",
            "New research on {topic} published today. Mixed reactions.",
            "The debate around {topic} continues. Both sides have points.",
            "Heard about {topic} from a colleague today. Need to look into it.",
            "{topic} trends are shifting. Wonder what happens next.",
        ]
    }
    
    async def search_recent_tweets(self, hashtag: str, max_results: int = 100) -> list[Tweet]:
        """Generate mock tweets for demo/testing."""
        if not hashtag.startswith("#"):
            hashtag = f"#{hashtag}"
        
        topic = hashtag[1:]  # Remove # for template
        tweets = []
        
        # Distribute sentiments: ~45% positive, ~30% neutral, ~25% negative
        sentiments = (
            ["Positive"] * 45 +
            ["Neutral"] * 30 +
            ["Negative"] * 25
        )
        
        count = min(max_results, 100)
        for i in range(count):
            sentiment = random.choice(sentiments)
            template = random.choice(self.MOCK_TEMPLATES[sentiment])
            text = template.format(topic=topic)
            
            # Add some variation
            if random.random() > 0.7:
                text += f" #{random.choice(['news', 'tech', 'update', 'trending'])}"
            
            tweets.append(Tweet(
                text=text,
                created_at=datetime.now(timezone.utc).isoformat(),
                author=f"user_{random.randint(1000, 99999)}"
            ))
        
        return tweets


class TwitterAPIError(Exception):
    pass


class RateLimitError(TwitterAPIError):
    pass


class TwitterAuthError(TwitterAPIError):
    pass


def get_twitter_client() -> TwitterClient | MockTwitterClient:
    """Factory to return real or mock client based on settings."""
    if settings.mock_mode or not settings.twitter_bearer_token:
        return MockTwitterClient()
    return TwitterClient(settings.twitter_bearer_token)
