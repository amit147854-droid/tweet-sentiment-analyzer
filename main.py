import time
from contextlib import asynccontextmanager
from typing import Optional

from fastapi import FastAPI, Query, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel

from config import get_settings
from cache import cache, cache_key
from sentiment import get_analyzer
from twitter_client import get_twitter_client, TwitterAPIError, RateLimitError, TwitterAuthError

settings = get_settings()


# Rate limiting storage
_rate_limit_store: dict[str, list[float]] = {}


def check_rate_limit(client_ip: str) -> bool:
    """Check if client has exceeded rate limit."""
    now = time.time()
    window_start = now - settings.rate_limit_window_seconds
    
    # Get requests in current window
    requests = _rate_limit_store.get(client_ip, [])
    requests = [t for t in requests if t > window_start]
    
    if len(requests) >= settings.rate_limit_requests:
        return False
    
    requests.append(now)
    _rate_limit_store[client_ip] = requests
    return True


@asynccontextmanager
async def lifespan(app: FastAPI):
    print(f"Starting {settings.app_name}")
    print(f"Mock mode: {settings.mock_mode}")
    yield
    print("Shutting down")


app = FastAPI(
    title=settings.app_name,
    description="Real-time sentiment analysis of tweets by hashtag",
    version="1.0.0",
    lifespan=lifespan
)

# CORS
origins = [o.strip() for o in settings.cors_origins.split(",") if o.strip()]
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins if origins else ["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def rate_limit_middleware(request: Request, call_next):
    client_ip = request.client.host if request.client else "unknown"
    if not check_rate_limit(client_ip):
        return JSONResponse(
            status_code=429,
            content={"detail": "Rate limit exceeded. Please try again later."}
        )
    return await call_next(request)


# Response models
class TweetSentiment(BaseModel):
    text: str
    sentiment: str
    score: float


class SentimentSummary(BaseModel):
    positive: int
    neutral: int
    negative: int


class AnalysisResponse(BaseModel):
    hashtag: str
    total_tweets: int
    sentiment_summary: SentimentSummary
    tweets: list[TweetSentiment]


class ErrorResponse(BaseModel):
    detail: str


@app.get("/health", tags=["Health"])
async def health_check():
    return {"status": "healthy", "mock_mode": settings.mock_mode}


@app.get(
    "/analyze-hashtag",
    response_model=AnalysisResponse,
    responses={
        429: {"model": ErrorResponse, "description": "Rate limit exceeded"},
        500: {"model": ErrorResponse, "description": "Internal server error"},
    },
    tags=["Analysis"]
)
async def analyze_hashtag(
    tag: str = Query(..., description="Hashtag to analyze (e.g., AI, Cricket)"),
    max_results: int = Query(100, ge=10, le=100, description="Number of tweets to fetch (10-100)")
):
    """
    Analyze sentiment of recent tweets for a given hashtag.
    
    Results are cached for 5 minutes to avoid hitting API limits.
    """
    # Normalize hashtag
    tag = tag.strip()
    if not tag:
        raise HTTPException(status_code=400, detail="Hashtag cannot be empty")
    
    hashtag = f"#{tag.lstrip('#')}"
    cache_k = cache_key("analyze", hashtag.lower(), str(max_results))
    
    # Check cache
    cached = cache.get(cache_k)
    if cached:
        return AnalysisResponse(**cached)
    
    try:
        # Fetch tweets
        client = get_twitter_client()
        tweets = await client.search_recent_tweets(hashtag, max_results)
        
        if not tweets:
            return AnalysisResponse(
                hashtag=hashtag,
                total_tweets=0,
                sentiment_summary=SentimentSummary(positive=0, neutral=0, negative=0),
                tweets=[]
            )
        
        # Analyze sentiment
        analyzer = get_analyzer()
        results = analyzer.analyze_batch([t.text for t in tweets])
        
        # Build summary
        summary = {"positive": 0, "neutral": 0, "negative": 0}
        for r in results:
            key = r.sentiment.lower()
            summary[key] = summary.get(key, 0) + 1
        
        response_data = {
            "hashtag": hashtag,
            "total_tweets": len(results),
            "sentiment_summary": summary,
            "tweets": [
                {"text": r.text, "sentiment": r.sentiment, "score": r.score}
                for r in results
            ]
        }
        
        # Cache result
        cache.set(cache_k, response_data, settings.cache_ttl_seconds)
        
        return AnalysisResponse(**response_data)
    
    except RateLimitError as e:
        raise HTTPException(status_code=429, detail=str(e))
    except TwitterAuthError as e:
        raise HTTPException(status_code=401, detail=str(e))
    except TwitterAPIError as e:
        raise HTTPException(status_code=502, detail=str(e))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Internal error: {str(e)}")


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content={"detail": f"An unexpected error occurred: {str(exc)}"}
    )


# Serve static frontend files
app.mount("/", StaticFiles(directory="static", html=True), name="static")


if __name__ == "__main__":
    import uvicorn
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=settings.debug)
