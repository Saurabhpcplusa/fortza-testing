#!/usr/bin/env python3
"""
Production server launcher for high-throughput scenarios.
Target: 20,000 requests in 4 hours = 1.39 req/s minimum

Usage:
    python run_production.py

Environment variables:
    WORKERS: Number of Uvicorn workers (default: CPU cores * 2)
    HOST: Bind host (default: 0.0.0.0)
    PORT: Bind port (default: 8000)
"""
import os
import multiprocessing

def get_workers():
    """Calculate optimal worker count based on CPU cores."""
    # Default to 8 workers for production
    # Can override with WORKERS env variable
    return int(os.getenv('WORKERS', '8'))

if __name__ == "__main__":
    import uvicorn
    
    workers = get_workers()
    host = os.getenv('HOST', '0.0.0.0')
    port = int(os.getenv('PORT', 8000))
    
    print(f"""
╔══════════════════════════════════════════════════════════════╗
║           FORTZA PRODUCTION SERVER                           ║
╠══════════════════════════════════════════════════════════════╣
║  Workers: {workers:<4}  (set WORKERS env to override)              ║
║  Host:    {host:<15}                                    ║
║  Port:    {port:<5}                                              ║
║                                                              ║
║  Target: 20,000 requests / 4 hours = 1.39 req/s             ║
║  With {workers} workers @ 0.18 req/s each = {workers * 0.18:.2f} req/s capacity    ║
╚══════════════════════════════════════════════════════════════╝
    """)
    
    uvicorn.run(
        "main:app",
        host=host,
        port=port,
        workers=workers,
        loop="uvloop",  # Faster event loop
        http="httptools",  # Faster HTTP parsing
        access_log=True,  # Enable access logs to see requests
        timeout_keep_alive=30,
        limit_concurrency=100,  # Max concurrent connections per worker
        limit_max_requests=10000,  # Restart worker after N requests (memory leak prevention)
    )
