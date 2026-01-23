"""
Replacement for Flask's current_app context.
Provides a simple way to check if Sentry is enabled across the application.
"""
from env import SENTRY_DSN

SENTRY_ENABLED = bool(SENTRY_DSN)

def is_sentry_enabled():
    """Check if Sentry monitoring is enabled"""
    return SENTRY_ENABLED
