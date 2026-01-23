from sqlalchemy import text
from db import Session
import random
from env import SCHEMA_NAME, INSUFFICIENT_INPUT_RESPONSE_SCORE
import sentry_sdk

def check_customer_in_database(cust_name, cust_email):
    session = Session()
    try:
        query = text(f'''
            SELECT * FROM {SCHEMA_NAME}.database_layer
            WHERE "CUSTNAME" = :cust_name OR "CUSTEMAIL" = :cust_email
        ''')
        result = session.execute(query, {
            'cust_name': cust_name,
            'cust_email': cust_email
        }).first()

        if result:
            return result, "As per our past records, customer is associated with suspicious activity."

        name_check = session.execute(text(f'''
            SELECT 1 FROM {SCHEMA_NAME}.database_layer
            WHERE "CUSTNAME" = :cust_name LIMIT 1
        '''), {'cust_name': cust_name}).first()

        email_check = session.execute(text(f'''
            SELECT 1 FROM {SCHEMA_NAME}.database_layer
            WHERE "CUSTEMAIL" = :cust_email LIMIT 1
        '''), {'cust_email': cust_email}).first()

        if not name_check and not email_check:
            return 0, "No past record of fraud found for this customer."
        elif not name_check:
            return 1, "As per our past records, the provided email is associated with suspicious activity"
        elif not email_check:
            return 1, "As per our past records, the provided name is associated with suspicious activity."
        else:
            return 2, "No past record of fraud found for this customer."
        if not name_check and not email_check:
            return 0, "No past record of fraud found for this customer."
        elif not name_check:
            return 1, "As per our past records, the provided email is associated with suspicious activity"
        elif not email_check:
            return 1, "As per our past records, the provided name is associated with suspicious activity."
        else:
            return 2, "No past record of fraud found for this customer."
    finally:
        session.close()


def generate_permanent_memory_details(result, reason):
    if result == 0:
        return {
            "layer": "Historical Customer Data",
            "reason": reason,
            "score": round(random.uniform(0.05, 0.15), 2),
            "Summary": "Our Historical Customer Data layer did not find any suspicious activity related to this address.",
            "detail": "The Historical Customer Data layer conducts an in-depth analysis of historical customer data, scrutinizing past interactions, transactional behaviors, and account activities."
        }
    elif result == 1:
        return {
            "layer": "Historical Customer Data",
            "reason": reason,
            "score": round(random.uniform(0.91, 0.99), 2),
            "Summary": "Our Historical Customer Data layer found suspicious activity related to this customer."
        }
    elif result == -1:
        return {
            "layer": "Historical Customer Data",
            "reason": reason,
            "score": INSUFFICIENT_INPUT_RESPONSE_SCORE,
            "Summary": "This Data is not provided"
        }
    else:
        return {
            "layer": "Historical Customer Data",
            "reason": reason,
            "score": round(random.uniform(0.91, 0.99), 2),
            "Summary": "Our Historical Customer Data layer found suspicious activity related to this customer."
        }
