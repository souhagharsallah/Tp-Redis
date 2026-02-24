import os
import redis
import time

def connect_redis(db):
    host = os.getenv("REDIS_HOST", "redis")
    port = int(os.getenv("REDIS_PORT", "6379"))

    for i in range(20):
        try:
            r = redis.Redis(host=host, port=port, db=db, decode_responses=True)
            r.ping()
            return r
        except redis.exceptions.ConnectionError:
            time.sleep(0.5)

    raise RuntimeError("Impossible de se connecter à Redis")