import asyncio
import json
import os
import socket
import time
import uuid

from redis.exceptions import ResponseError

from app.config import (
    NOTIFICATION_STREAM,
    NOTIFICATION_GROUP,
    DEAD_LETTER_STREAM,
    RETRY_QUEUE,
    MAX_RETRIES,
    RETRY_BASE_DELAY,
    RETRY_MAX_DELAY,
    CLAIM_IDLE_MS,
)

from app.services.queue import redis_client
from app.services.notification import send_notification
from app.database import SessionLocal
from app.models.routing_log import RoutingLog


CONSUMER_NAME = f"{socket.gethostname()}-{os.getpid()}"


# Atomically promote due retries and remove them from the retry queue.
PROMOTE_RETRIES_SCRIPT = """
local messages = redis.call(
    'ZRANGEBYSCORE', KEYS[1], '-inf', ARGV[1], 'LIMIT', 0, ARGV[2]
)

local promoted = 0

for _, member in ipairs(messages) do
    local item = cjson.decode(member)

    redis.call(
        'XADD', KEYS[2], '*',
        'payload', cjson.encode(item.payload),
        'attempts', tostring(item.attempts)
    )

    redis.call('ZREM', KEYS[1], member)
    promoted = promoted + 1
end

return promoted
"""


def create_consumer_group():
    try:
        redis_client.xgroup_create(
            NOTIFICATION_STREAM,
            NOTIFICATION_GROUP,
            id="0",
            mkstream=True,
        )
        print("Consumer group created.")
    except ResponseError as exc:
        if "BUSYGROUP" in str(exc):
            print("Redis consumer group already exists.")
        else:
            raise


def update_routing_status(routing_log_id, status):
    if not routing_log_id:
        return

    db = SessionLocal()

    try:
        log_id = uuid.UUID(str(routing_log_id))

        log = db.query(RoutingLog).filter(
            RoutingLog.id == log_id
        ).first()

        if log:
            log.status = status
            db.commit()

    except Exception:
        db.rollback()
        raise

    finally:
        db.close()


def schedule_retry(payload, attempts):
    delay = min(
        RETRY_BASE_DELAY ** attempts,
        RETRY_MAX_DELAY,
    )

    retry_data = {
        "payload": payload,
        "attempts": attempts,
    }

    member = json.dumps(
        retry_data,
        sort_keys=True,
        separators=(",", ":"),
    )

    redis_client.zadd(
        RETRY_QUEUE,
        {member: time.time() + delay},
    )

    print(f"Retry scheduled in {delay} seconds.")


def move_to_dead_letter(payload, attempts, error):
    redis_client.xadd(
        DEAD_LETTER_STREAM,
        {
            "payload": json.dumps(payload),
            "attempts": str(attempts),
            "error": str(error)[:1000],
            "failed_at": str(int(time.time())),
        },
    )


def promote_due_retries():
    promoted = redis_client.eval(
        PROMOTE_RETRIES_SCRIPT,
        2,
        RETRY_QUEUE,
        NOTIFICATION_STREAM,
        time.time(),
        100,
    )

    if promoted:
        print(f"Promoted {promoted} retry message(s).")


def acknowledge_message(message_id):
    redis_client.xack(
        NOTIFICATION_STREAM,
        NOTIFICATION_GROUP,
        message_id,
    )

    redis_client.xdel(
        NOTIFICATION_STREAM,
        message_id,
    )


async def process_message(message_id, data):
    try:
        payload = json.loads(data["payload"])
        attempts = int(data.get("attempts", 0))

        if not isinstance(payload, dict):
            raise ValueError("Notification payload must be an object.")

        webhook_url = payload["webhook_url"]
        routing_log_id = payload.get("routing_log_id")

    except Exception as exc:
        # Invalid messages are retained in the DLQ for inspection.
        move_to_dead_letter(data, 0, exc)
        acknowledge_message(message_id)
        print("Malformed message moved to dead-letter stream:", message_id)
        return

    try:
        notification_payload = {
            key: value
            for key, value in payload.items()
            if key not in ("webhook_url", "routing_log_id")
        }

        # The routing log ID can be used by receivers as a
        # stable delivery identifier for duplicate detection.
        notification_payload["delivery_id"] = routing_log_id

        await send_notification(
            webhook_url,
            notification_payload,
        )

        update_routing_status(routing_log_id, "NOTIFIED")
        acknowledge_message(message_id)

        print("Notification delivered:", message_id)

    except Exception as exc:
        attempts += 1
        print("Notification delivery failed:", repr(exc))

        try:
            if attempts >= MAX_RETRIES:
                move_to_dead_letter(payload, attempts, exc)
                update_routing_status(routing_log_id, "FAILED")
                acknowledge_message(message_id)

                print("Message moved to dead-letter stream:", message_id)

            else:
                schedule_retry(payload, attempts)
                update_routing_status(routing_log_id, "RETRYING")
                acknowledge_message(message_id)

        except Exception as handling_error:
            # Do not acknowledge if retry/DLQ handling or DB
            # status persistence fails. Redis can redeliver it.
            print(
                "Message handling failed; leaving it pending:",
                repr(handling_error),
            )
            raise


async def process_entries(entries):
    for message_id, data in entries:
        try:
            await process_message(message_id, data)
        except Exception as exc:
            print("Entry processing error:", repr(exc))


def recover_pending_messages():
    result = redis_client.xautoclaim(
        NOTIFICATION_STREAM,
        NOTIFICATION_GROUP,
        CONSUMER_NAME,
        min_idle_time=CLAIM_IDLE_MS,
        start_id="0-0",
        count=10,
    )

    _, messages, _ = result
    return messages


async def run_worker():
    create_consumer_group()

    print("Notification worker started.")
    print("Consumer:", CONSUMER_NAME)

    while True:
        try:
            promote_due_retries()

            pending = recover_pending_messages()

            if pending:
                await process_entries(pending)
                continue

            messages = redis_client.xreadgroup(
                NOTIFICATION_GROUP,
                CONSUMER_NAME,
                {NOTIFICATION_STREAM: ">"},
                count=10,
                block=5000,
            )

            for _, entries in messages:
                await process_entries(entries)

        except Exception as exc:
            print("Worker error:", repr(exc))
            await asyncio.sleep(3)


if __name__ == "__main__":
    asyncio.run(run_worker())
