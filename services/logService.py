from sqlalchemy import text
from db import Session
from env import SCHEMA_NAME
import sentry_sdk

def addLog(log_message, log_details=None, api_name=None, user_id=None, log_type='error'):
    session = Session()
    try:
        safe_message = str(log_message) if log_message is not None else None
        safe_details = str(log_details) if log_details is not None else None
        safe_api = str(api_name)[:255] if api_name is not None else None
        safe_user_id = str(user_id)[:255] if user_id is not None else None
        safe_type = str(log_type)[:50] if log_type is not None else 'error'

        insert_sql = text(f"""
            INSERT INTO {SCHEMA_NAME}.logs 
                (log_message, log_details, api_name, user_id, log_type) 
            VALUES 
                (:log_message, :log_details, :api_name, :user_id, :log_type)
        """)
        session.execute(insert_sql, {
            'log_message': safe_message,
            'log_details': safe_details,
            'api_name': safe_api,
            'user_id': safe_user_id,
            'log_type': safe_type
        })
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()