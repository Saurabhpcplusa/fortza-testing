"""
Request-level timeout middleware to prevent client-side timeouts.
Ensures server responds before client timeout expires.
"""
import asyncio
import time
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse
from fastapi import Request
import sentry_sdk
from env import REQUEST_TIMEOUT


class TimeoutMiddleware(BaseHTTPMiddleware):
    """
    Middleware to enforce request-level timeouts.
    Prevents requests from running longer than specified timeout.
    """
    
    def __init__(self, app, timeout_seconds: float = None):
        super().__init__(app)
        self.timeout_seconds = timeout_seconds or REQUEST_TIMEOUT
    
    async def dispatch(self, request: Request, call_next):
        start_time = time.time()
        
        try:
            # Wrap the request handler with timeout
            response = await asyncio.wait_for(
                call_next(request),
                timeout=self.timeout_seconds
            )
            
            # Add processing time header
            process_time = time.time() - start_time
            response.headers["X-Process-Time"] = str(process_time)
            
            return response
            
        except asyncio.TimeoutError:
            # Request exceeded timeout - return error before client times out
            process_time = time.time() - start_time
            
            # Log to Sentry
            sentry_sdk.capture_message(
                f"Request timeout after {process_time:.2f}s",
                level="warning",
                extras={
                    "path": str(request.url.path),
                    "method": request.method,
                    "timeout_seconds": self.timeout_seconds,
                    "actual_time": process_time
                }
            )
            
            return JSONResponse(
                status_code=504,
                content={
                    "error": "Request timeout",
                    "message": f"Request processing exceeded {self.timeout_seconds}s timeout",
                    "timeout_seconds": self.timeout_seconds,
                    "processing_time": round(process_time, 2)
                },
                headers={"X-Process-Time": str(process_time)}
            )
        
        except Exception as e:
            # Other errors - let them propagate but add timing
            process_time = time.time() - start_time
            sentry_sdk.capture_exception(e)
            
            return JSONResponse(
                status_code=500,
                content={
                    "error": "Internal server error",
                    "message": str(e),
                    "processing_time": round(process_time, 2)
                },
                headers={"X-Process-Time": str(process_time)}
            )
