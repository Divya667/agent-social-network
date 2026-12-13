import os
from dotenv import load_dotenv

load_dotenv()

# Redis configuration
REDIS_URL = os.getenv("REDIS_URL")

# Webhook security
WEBHOOK_SECRET = os.getenv("WEBHOOK_SECRET", "")

# Redis Stream names
NOTIFICATION_STREAM = "agent_notifications"
NOTIFICATION_GROUP = "notification_workers"
DEAD_LETTER_STREAM = "agent_notifications_dlq"

# Scheduled retry queue (Redis Sorted Set)
RETRY_QUEUE = "agent_notifications_retries"

# Worker configuration
MAX_RETRIES = 5
RETRY_BASE_DELAY = 2
RETRY_MAX_DELAY = 300

# Pending message recovery
CLAIM_IDLE_MS = 60000
