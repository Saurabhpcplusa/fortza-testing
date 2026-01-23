import os
from dotenv import load_dotenv
load_dotenv()

ENVIRONMENT = os.getenv("ENVIRONMENT", "dev").lower()
SCHEMA_NAME = os.getenv('schema_name')
DATA_ENCRYPTION_KEY = os.getenv('DATA_ENCRYPTION_KEY')
ALLEMAILS = os.getenv('EMAIL_LIST')
DB_URL = os.getenv('db_url')
FLASK_SECRET_KEY = os.getenv('FLASK_SECRET_KEY')
HUBSPOT_TOKEN = os.getenv("HUBSPOT_TOKEN")
SENDGRID_API_KEY = os.getenv("SENDGRID_API_KEY")
API_KEY = os.getenv("API_KEY")
AUTH_TOKEN = os.getenv("AUTH_TOKEN")
OPENAI_KEY = os.getenv('OPENAI_KEY')
GEMINI_KEY = os.getenv('GEMINI_KEY')
ZERO_BOUNCE_API_KEY = os.getenv('ZERO_BOUNCE_API')
FORTZA_JWT_SECRET = os.getenv('FORTZA_JWT_SECRET')
IP_LAYER_API_KEY = os.getenv('IP_LAYER_API_KEY')
API_AUDIENCE=os.getenv('API_AUDIENCE')
AUTH0_DOMAIN=os.getenv('AUTH0_DOMAIN')
SENTRY_DSN = os.getenv('SENTRY_DSN')
SENTRY_ENV = os.getenv('SENTRY_ENV', 'local')
SENTRY_TRACES_SAMPLE_RATE = float(os.getenv('SENTRY_TRACES_SAMPLE_RATE', '1.0'))
SENTRY_PROFILES_SAMPLE_RATE = float(os.getenv('SENTRY_PROFILES_SAMPLE_RATE', '1.0'))
INSUFFICIENT_INPUT_RESPONSE_SCORE = 0
LAYER_EXECUTION_TIMEOUT = float(os.getenv('LAYER_EXECUTION_TIMEOUT', '20.0'))
LAYER_MAX_WORKERS = int(os.getenv('LAYER_MAX_WORKERS', '12'))

# Production scaling settings
REQUEST_TIMEOUT = float(os.getenv('REQUEST_TIMEOUT', '45.0'))  # Server-side request timeout (must be < client timeout)
ENABLE_LAYER_CACHE = os.getenv('ENABLE_LAYER_CACHE', 'false').lower() == 'true'  # Disabled by default
LAYER_CACHE_TTL = int(os.getenv('LAYER_CACHE_TTL', '300'))  # 5 minutes cache TTL