from redis.asyncio.client import Redis

redis_client = Redis.from_url(url="redis://127.0.0.1:6379/0", decode_responses=True)
