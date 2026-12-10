import os

DATABASE_URL = os.getenv("DATABASE_URL", "postgresql://fanfest:local_dev_only_change_me@localhost:5432/campus_fanfest")
REDIS_URL = os.getenv("REDIS_URL", "redis://localhost:6379/0")
STREAM_KEY = "reservation_requests"
CONSUMER_GROUP = "reservation_processors"
