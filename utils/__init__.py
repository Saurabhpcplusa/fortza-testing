"""
Utility modules for FastAPI application.
"""
from .app_context import SENTRY_ENABLED, is_sentry_enabled

def is_blank(value):
    """Check if a value is None or empty/whitespace string"""
    return value is None or not str(value).strip()

__all__ = ['SENTRY_ENABLED', 'is_sentry_enabled', 'is_blank']
