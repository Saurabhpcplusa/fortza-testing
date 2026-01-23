# Flask to FastAPI Migration Guide

## Overview
This guide documents the conversion of your Fortza backend from Flask to FastAPI.

## Key Changes

### 1. Package Updates

#### Removed Flask Packages:
- `Flask[async]==3.0.3` → Removed
- `Flask-Cors==4.0.1` → Removed
- `Flask-Caching==2.3.1` → Removed
- `Werkzeug==3.0.3` → Removed
- `sentry-sdk[flask]==2.18.0` → Changed to `sentry-sdk[fastapi]==2.18.0`

#### Added FastAPI Packages:
- `fastapi==0.111.1` (already present)
- `uvicorn[standard]==0.30.3` (upgraded from basic uvicorn)
- `fastapi-cache2[redis]==0.2.1` (for caching)
- `aiofiles==24.1.0` (for async file operations)
- `python-jose[cryptography]` (enhanced for JWT)

### 2. Application Structure Changes

#### Flask (app.py):
```python
from flask import Flask, request, jsonify
app = Flask(__name__)

@app.route("/endpoint", methods=["POST"])
def endpoint():
    data = request.get_json()
    return jsonify({"result": data}), 200
```

#### FastAPI (main.py):
```python
from fastapi import FastAPI, Request
app = FastAPI()

@app.post("/endpoint")
async def endpoint(request: Request):
    data = await request.json()
    return {"result": data}
```

### 3. Major Differences

#### Request Handling:
- **Flask**: `request.get_json()` (synchronous)
- **FastAPI**: `await request.json()` (asynchronous)

#### Response Handling:
- **Flask**: `jsonify()` and explicit status codes
- **FastAPI**: Direct dict return or `JSONResponse()` for custom status codes

#### Decorators:
- **Flask**: `@app.route("/path", methods=["GET", "POST"])`
- **FastAPI**: `@app.get("/path")`, `@app.post("/path")`, etc.

#### Form Data:
- **Flask**: `request.form.get("field")`
- **FastAPI**: `field: str = Form(...)`

#### File Uploads:
- **Flask**: `request.files["file"]`
- **FastAPI**: `file: UploadFile = File(...)`

#### Query Parameters:
- **Flask**: `request.args.get("param")`
- **FastAPI**: `param: str = Query(None)`

#### Headers:
- **Flask**: `request.headers.get("Header-Name")`
- **FastAPI**: `header_name: str = Header(None, alias="Header-Name")`

### 4. CORS Configuration

#### Flask:
```python
from flask_cors import CORS
CORS(app, origins=origins)
```

#### FastAPI:
```python
from fastapi.middleware.cors import CORSMiddleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
```

### 5. Caching

#### Flask-Caching:
```python
from flask_caching import Cache
cache = Cache()
cache.init_app(app, config={...})
```

#### FastAPI:
```python
from fastapi_cache import FastAPICache
from fastapi_cache.backends.inmemory import InMemoryBackend

@asynccontextmanager
async def lifespan(app: FastAPI):
    FastAPICache.init(InMemoryBackend())
    yield

app = FastAPI(lifespan=lifespan)
```

### 6. Error Handling

#### Flask:
```python
@app.errorhandler(Exception)
def handle_error(e):
    return jsonify({"error": "Something went wrong"}), 500
```

#### FastAPI:
```python
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    return JSONResponse(
        status_code=500,
        content={"error": "Something went wrong"}
    )
```

### 7. Authentication Decorators

The authentication decorators (`@validate_request`, `@requireSalesforceAuth`) need to be converted to FastAPI dependencies. This requires updating the `services/authService.py` file.

**Note**: The current `main.py` has placeholders for these. You'll need to create FastAPI dependency functions.

### 8. Sentry Integration

Sentry integration remains similar but uses FastAPI-specific integration:
- Changed from `FlaskIntegration()` to FastAPI's automatic integration
- Sentry SDK automatically detects FastAPI

## Installation Steps

1. **Backup your current environment**:
   ```bash
   cp requirements.txt requirements_flask_backup.txt
   ```

2. **Install new dependencies**:
   ```bash
   pip install -r requirements_fastapi.txt
   ```

3. **Run the FastAPI application**:
   ```bash
   # Development
   uvicorn main:app --reload --host 0.0.0.0 --port 8000
   
   # Production
   uvicorn main:app --host 0.0.0.0 --port 8000 --workers 4
   ```

## Testing Checklist

- [ ] Test basic endpoints (/, /faqs, /plans)
- [ ] Test authentication endpoints
- [ ] Test Salesforce integration endpoints
- [ ] Test file upload functionality
- [ ] Test email sending functionality
- [ ] Test all layer endpoints (gilbert_layer, anomaly_layer, etc.)
- [ ] Test AI endpoints (ai_layer, ai_layer_analysis_v2)
- [ ] Test user management endpoints
- [ ] Test build management endpoints
- [ ] Test dashboard endpoints
- [ ] Verify CORS is working correctly
- [ ] Verify Sentry error tracking
- [ ] Test caching functionality
- [ ] Load test with concurrent requests

## Next Steps

1. **Update Authentication**: Convert Flask decorators to FastAPI dependencies
2. **Update Services**: Ensure all service functions work with async/await if needed
3. **File Upload Handling**: The `upload_file` function in `user_service` may need updates to handle FastAPI's `UploadFile` type
4. **Cache Implementation**: Update services that use Flask-Caching to use the new cache system
5. **Testing**: Thoroughly test all endpoints
6. **Documentation**: FastAPI auto-generates API docs at `/docs` and `/redoc`

## Benefits of FastAPI

1. **Performance**: FastAPI is one of the fastest Python frameworks
2. **Async Support**: Native async/await support for better concurrency
3. **Auto Documentation**: Automatic OpenAPI (Swagger) documentation
4. **Type Safety**: Pydantic models provide runtime type checking
5. **Modern Python**: Uses Python 3.6+ type hints
6. **Validation**: Automatic request validation with clear error messages

## API Documentation

Once running, access interactive API documentation at:
- Swagger UI: `http://localhost:8000/docs`
- ReDoc: `http://localhost:8000/redoc`

## Common Issues & Solutions

### Issue: `await` outside async function
**Solution**: Ensure all route handlers are defined as `async def`

### Issue: File upload not working
**Solution**: Use `UploadFile = File(...)` parameter type

### Issue: Form data not parsing
**Solution**: Use `field: str = Form(...)` for form fields

### Issue: Cache not working
**Solution**: Ensure `FastAPICache.init()` is called in the lifespan context

## Performance Tuning

For production deployment:
```bash
# Use multiple workers
uvicorn main:app --workers 4 --host 0.0.0.0 --port 8000

# With Gunicorn (recommended for production)
gunicorn main:app --workers 4 --worker-class uvicorn.workers.UvicornWorker --bind 0.0.0.0:8000
```

## Environment Variables

All environment variables from `env.py` remain the same. No changes needed.

## Rollback Plan

If you need to rollback to Flask:
1. Restore `requirements_flask_backup.txt`
2. Use the original `app.py`
3. Reinstall Flask dependencies: `pip install -r requirements_flask_backup.txt`
