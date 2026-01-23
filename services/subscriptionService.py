from sqlalchemy import text
import sentry_sdk
from db import Session
from env import SCHEMA_NAME
import hashlib
import json

def getUserSubscription_factory(userSub, cache):
    """
    Get user subscription with simple in-memory caching.
    Converted from Flask-Caching to FastAPI-compatible caching.
    """
    # Create a cache key
    cache_key = f"user_subscription_{userSub}"
    
    # Check if result is in cache
    if cache_key in cache:
        return cache[cache_key]
    
    # If not in cache, fetch from database
    session = Session()
    try:
        userSubscriptionSql = text(f'''
            SELECT 
                email,
                user_id,
                startdate,
                enddate,
                isactive,
                layer_metadata
            FROM {SCHEMA_NAME}.user_subscription_view 
            WHERE sub = :userSub
        ''')
        result = session.execute(userSubscriptionSql, {'userSub': userSub}).first()
        
        if result:
            response = {
                "email": result.email,
                "user_id": result.user_id,
                "start_date": result.startdate.isoformat() if result.startdate else None,
                "end_date": result.enddate.isoformat() if result.enddate else None,
                "is_active": result.isactive,
                "layer_metadata": result.layer_metadata
            }, 200
        else:
            response = {"message": "User subscription not found"}, 404
        
        # Store in cache
        cache[cache_key] = response
        return response
    except Exception:
        raise
    finally:
        session.close()
