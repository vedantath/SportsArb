import os

# Settings are read at import time. Keep the suite independent of the developer's .env and of the
# rate limiter (individual tests install their own limiter when they exercise it).
os.environ["RATE_LIMIT_PER_MINUTE"] = "0"
os.environ["RUN_WORKER_IN_API"] = "false"
