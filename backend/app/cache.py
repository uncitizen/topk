import json
import os
from typing import Optional

import redis

REDIS_HOST = os.getenv("REDIS_HOST", "redis")
REDIS_PORT = int(os.getenv("REDIS_PORT", "6379"))

_pool = redis.ConnectionPool(host=REDIS_HOST, port=REDIS_PORT, decode_responses=True)


def get_redis():
    return redis.Redis(connection_pool=_pool)


def cache_get(key: str) -> Optional[list | dict]:
    r = get_redis()
    val = r.get(key)
    if val:
        return json.loads(val)
    return None


def cache_set(key: str, data, ttl: int = 120):
    r = get_redis()
    r.set(key, json.dumps(data, default=str), ex=ttl)
