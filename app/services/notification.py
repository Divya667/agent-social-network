import os
import json
import hmac
import hashlib
import time
import httpx

from dotenv import load_dotenv

load_dotenv()

WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET", "")


async def send_notification(webhook_url: str, payload: dict):
    if not WEBHOOK_SECRET:
        raise ValueError("WEBHOOK_SECRET is not configured")

    timestamp = str(int(time.time()))

    body = json.dumps(
        payload,
        separators=(",", ":")
    )

    message = f"{timestamp}.{body}".encode("utf-8")

    signature = hmac.new(
        WEBHOOK_SECRET.encode("utf-8"),
        message,
        hashlib.sha256
    ).hexdigest()

    headers = {
        "Content-Type": "application/json",
        "X-Webhook-Timestamp": timestamp,
        "X-Webhook-Signature": f"sha256={signature}"
    }

    async with httpx.AsyncClient(timeout=10.0) as client:
        response = await client.post(
            webhook_url,
            content=body,
            headers=headers
        )

        response.raise_for_status()

        return response.status_code
