#!/bin/bash

# Production startup script optimized for 20k concurrent requests
# This configuration maximizes throughput and handles high load efficiently

# Number of CPU cores (adjust based on your server)
WORKERS=$(python3 -c "import multiprocessing; print(multiprocessing.cpu_count() * 2 + 1)")

# Start Uvicorn with optimal settings for high load
uvicorn main:app \
  --host 0.0.0.0 \
  --port 8000 \
  --workers $WORKERS \
  --loop uvloop \
  --http httptools \
  --backlog 2048 \
  --limit-concurrency 20000 \
  --limit-max-requests 10000 \
  --timeout-keep-alive 5 \
  --log-level info

# Configuration Explanation:
# --workers: (CPU cores * 2) + 1 for optimal CPU utilization
# --loop uvloop: Fastest async event loop (faster than asyncio)
# --http httptools: Faster HTTP parser than default
# --backlog 2048: Queue size for pending connections
# --limit-concurrency 20000: Max concurrent connections
# --limit-max-requests 10000: Restart workers after 10k requests (prevents memory leaks)
# --timeout-keep-alive 5: Keep connections alive for 5 seconds
