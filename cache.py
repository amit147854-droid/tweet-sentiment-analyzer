import json
import time
from typing import Any, Optional
from config import get_settings

settings = get_settings()


class MemoryCache:
    """Simple in-memory cache with TTL."""
    
    def __init__(self):
        self._store: dict[str, tuple[Any, float]] = {}
    
    def get(self, key: str) -> Optional[Any]:
        if key not in self._store:
            return None
        value, expiry = self._store[key]
        if time.time() > expiry:
            del self._store[key]
            return None
        return value
    
    def set(self, key: str, value: Any, ttl: int) -> None:
        expiry = time.time() + ttl
        self._store[key] = (value, expiry)
    
    def delete(self, key: str) -> None:
        self._store.pop(key, None)


class RedisCache:
    """Redis-backed cache."""
    
    def __init__(self, redis_url: str):
        import redis
        self._client = redis.from_url(redis_url, decode_responses=True)
    
    def get(self, key: str) -> Optional[Any]:
        data = self._client.get(key)
        if data is None:
            return None
        return json.loads(data)
    
    def set(self, key: str, value: Any, ttl: int) -> None:
        self._client.setex(key, ttl, json.dumps(value))
    
    def delete(self, key: str) -> None:
        self._client.delete(key)


# Initialize cache backend
cache: MemoryCache | RedisCache

try:
    if settings.redis_url:
        cache = RedisCache(settings.redis_url)
        print("Using Redis cache")
    else:
        cache = MemoryCache()
        print("Using in-memory cache")
except Exception:
    cache = MemoryCache()
    print("Using in-memory cache (Redis connection failed)")


def cache_key(prefix: str, *parts: str) -> str:
    return f"{prefix}:{':'.join(parts)}"
