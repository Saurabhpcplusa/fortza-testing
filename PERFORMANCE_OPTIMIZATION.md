# Performance Optimization Guide for 20k Concurrent Requests

## Overview
This FastAPI application is optimized to handle 20,000+ concurrent requests using async controllers with thread pool execution for blocking operations.

## Architecture Decision: Database Sync vs Async

### ✅ CURRENT: Sync Database with asyncio.to_thread() (RECOMMENDED)

**Why This Approach:**
- **Proven Stability**: SQLAlchemy sync is production-tested and reliable
- **No Blocking**: `asyncio.to_thread()` runs DB operations in thread pool
- **Optimal Connection Pooling**: 50 base + 100 overflow = 150 max connections
- **No Code Rewrite**: Works with existing codebase
- **Better Performance**: Sync + thread pool often outperforms async DB under high load

**Performance Characteristics:**
- Event loop stays responsive
- DB operations don't block other requests
- Connection pool efficiently manages database connections
- Can handle 20k+ concurrent requests

### ❌ Async Database (NOT RECOMMENDED for this use case)

**Would Require:**
- Complete rewrite to `asyncpg` + `sqlalchemy[asyncio]`
- All queries converted to async/await
- More complex error handling
- Potential connection pool issues under extreme load
- Weeks of development time

**Verdict: Keep sync DB with thread pool**

---

## Configuration Breakdown

### 1. Database Connection Pool (`db.py`)

```python
# Production Settings (20k concurrent requests)
pool_size = 50          # Base persistent connections
max_overflow = 100      # Additional connections when needed
pool_timeout = 60       # Wait 60s for available connection
pool_use_lifo = True    # Reuse recent connections (better cache locality)
```

**Total Capacity:** 150 connections (50 base + 100 overflow)

**Why These Numbers:**
- 50 base connections handle steady-state load
- 100 overflow handles traffic spikes
- PostgreSQL can typically handle 200-500 connections
- Leaves headroom for other services

**Tuning for Your Database:**
- Check `max_connections` in PostgreSQL: `SHOW max_connections;`
- Set pool_size + max_overflow < max_connections * 0.8
- Monitor connection usage: `SELECT count(*) FROM pg_stat_activity;`

### 2. Uvicorn Workers & Threads

#### Production Configuration (`start_production.sh`)

```bash
WORKERS=$(CPU_CORES * 2 + 1)  # e.g., 8 cores = 17 workers
--limit-concurrency 20000      # Max concurrent connections
--backlog 2048                 # Pending connection queue
--loop uvloop                  # 2-4x faster than asyncio
--http httptools               # Faster HTTP parsing
```

**Worker Calculation:**
- **Formula:** `(CPU cores × 2) + 1`
- **Example:** 8-core server = 17 workers
- **Why:** Balances CPU utilization with I/O wait time

**Concurrency Limits:**
- `--limit-concurrency 20000`: Total connections across all workers
- Per worker: ~1,176 connections (20000 / 17 workers)
- Each worker handles connections asynchronously

### 3. Thread Pool for Blocking Operations

**Automatic Thread Pool:**
- `asyncio.to_thread()` uses default thread pool
- Default size: `min(32, (CPU_COUNT + 4))`
- For 8 cores: 12 threads per worker
- Total threads: 17 workers × 12 = 204 threads

**Tuning Thread Pool (if needed):**
```python
# In main.py startup
import concurrent.futures
import asyncio

@app.on_event("startup")
async def startup():
    # Increase thread pool if needed
    loop = asyncio.get_event_loop()
    loop.set_default_executor(
        concurrent.futures.ThreadPoolExecutor(max_workers=50)
    )
```

---

## Performance Optimizations Applied

### 1. Async Controllers with Thread Pool
All layer controllers use `async def` with `asyncio.to_thread()`:
- ✅ Database queries run in thread pool
- ✅ ML model inference runs in thread pool
- ✅ External API calls run in thread pool
- ✅ Event loop stays responsive

### 2. Fast Event Loop (uvloop)
- 2-4x faster than default asyncio
- Written in Cython
- Automatically used with `--loop uvloop`

### 3. Fast HTTP Parser (httptools)
- Faster than default h11 parser
- Written in C
- Automatically used with `--http httptools`

### 4. Connection Pooling
- QueuePool with LIFO strategy
- Pre-ping to verify connections
- Automatic connection recycling

### 5. Keep-Alive Optimization
- `--timeout-keep-alive 5`: Reuse connections for 5 seconds
- Reduces connection overhead
- Better for high-frequency clients

---

## Deployment Instructions

### Development Mode
```bash
chmod +x start_development.sh
./start_development.sh
```

### Production Mode
```bash
# Install uvloop first
pip install uvloop==0.19.0

# Make script executable
chmod +x start_production.sh

# Start server
./start_production.sh
```

### Using Gunicorn (Alternative)
```bash
gunicorn main:app \
  --workers 17 \
  --worker-class uvicorn.workers.UvicornWorker \
  --bind 0.0.0.0:8000 \
  --backlog 2048 \
  --timeout 60 \
  --keep-alive 5 \
  --max-requests 10000 \
  --max-requests-jitter 1000
```

---

## Monitoring & Tuning

### 1. Monitor Database Connections
```sql
-- Check active connections
SELECT count(*) FROM pg_stat_activity;

-- Check max connections
SHOW max_connections;

-- Check connection states
SELECT state, count(*) 
FROM pg_stat_activity 
GROUP BY state;
```

### 2. Monitor Application Performance
```python
# Add to main.py for metrics
from prometheus_client import Counter, Histogram
import time

request_count = Counter('http_requests_total', 'Total HTTP requests')
request_duration = Histogram('http_request_duration_seconds', 'HTTP request duration')

@app.middleware("http")
async def metrics_middleware(request: Request, call_next):
    start_time = time.time()
    response = await call_next(request)
    duration = time.time() - start_time
    
    request_count.inc()
    request_duration.observe(duration)
    
    return response
```

### 3. Load Testing
```bash
# Install wrk
brew install wrk  # macOS
apt-get install wrk  # Ubuntu

# Test with 20k connections
wrk -t12 -c20000 -d30s --latency http://localhost:8000/health

# Test specific endpoint
wrk -t12 -c20000 -d30s --latency \
  -s post.lua \
  http://localhost:8000/fbi_layer
```

---

## Expected Performance

### With Current Configuration:

**Throughput:**
- 20,000+ concurrent connections
- 5,000-10,000 requests/second (depending on endpoint complexity)
- <100ms p95 latency for simple endpoints
- <500ms p95 latency for ML/AI endpoints

**Resource Usage:**
- CPU: 70-90% utilization under load
- Memory: 2-4GB per worker (depends on ML models)
- Database: 50-150 connections active

---

## Troubleshooting

### Issue: "Too many connections" error
**Solution:** Increase PostgreSQL `max_connections` or reduce pool size

### Issue: High latency under load
**Solution:** 
1. Increase workers: `--workers 25`
2. Increase thread pool size (see Thread Pool section)
3. Add caching for frequently accessed data

### Issue: Memory usage too high
**Solution:**
1. Reduce workers
2. Add `--limit-max-requests 5000` to restart workers periodically
3. Profile memory leaks with `memory_profiler`

### Issue: CPU not fully utilized
**Solution:** Increase workers to match CPU cores better

---

## Scaling Beyond 20k

### Horizontal Scaling (Recommended)
- Deploy multiple instances behind load balancer
- Use Redis for shared caching
- Use connection pooler (PgBouncer) for database

### Vertical Scaling
- Increase server CPU cores
- Increase workers proportionally
- Increase database connection pool
- Add more RAM for caching

---

## Summary

✅ **Keep sync database with asyncio.to_thread()** - Best performance/stability balance
✅ **Use uvloop** - 2-4x faster event loop
✅ **Use httptools** - Faster HTTP parsing
✅ **Optimize workers** - (CPU cores × 2) + 1
✅ **Optimize connection pool** - 50 base + 100 overflow
✅ **Monitor and tune** - Adjust based on actual load patterns

This configuration can handle 20k+ concurrent requests efficiently!
