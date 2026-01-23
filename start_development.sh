#!/bin/bash

# Development startup script with auto-reload
# Optimized for local testing with reasonable concurrency

uvicorn main:app \
  --host 0.0.0.0 \
  --port 8000 \
  --reload \
  --loop uvloop \
  --http httptools \
  --backlog 512 \
  --limit-concurrency 1000 \
  --timeout-keep-alive 5 \
  --log-level debug

# Development mode with:
# --reload: Auto-reload on code changes
# --limit-concurrency 1000: Lower limit for local testing
# --log-level debug: Verbose logging for debugging
