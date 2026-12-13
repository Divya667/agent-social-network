import json
import redis

from app.config import REDIS_URL, NOTIFICATION_STREAM

if not REDIS_URL:
    raise ValueError("REDIS_URL is not configured")

redis_client = redis.Redis.from_url(
    REDIS_URL,
    decode_responses=True,
    socket_timeout=10,
    socket_connect_timeout=5
)


def enqueue_notification(payload: dict) -> str:
    """
    Add a notification job to the Redis Stream.
    """
    message_id = redis_client.xadd(
        NOTIFICATION_STREAM,
        {
            "payload": json.dumps(payload),
            "attempts": "0"
        }
    )

    return message_id
