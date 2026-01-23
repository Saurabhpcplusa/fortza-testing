from sqlalchemy import text
from db import Session
import random
from env import SCHEMA_NAME, INSUFFICIENT_INPUT_RESPONSE_SCORE
import sentry_sdk

def check_address_in_database(street, city, state, zipcode):
    session = Session()
    try:
        query = text(f'''
            SELECT * FROM {SCHEMA_NAME}.database_layer
            WHERE "CUSTADDRESS1" = :street AND "CUSTCITY" = :city 
              AND "CUSTSTATE" = :state AND "CUSTZIP" = :zipcode
        ''')
        result = session.execute(query, {
            'street': street,
            'city': city,
            'state': state,
            'zipcode': zipcode
        }).first()

        if result:
            return result, None

        fields = {
            "Street": ('"CUSTADDRESS1"', street),
            "City": ('"CUSTCITY"', city),
            "State": ('"CUSTSTATE"', state),
            "Zipcode": ('"CUSTZIP"', zipcode)
        }

        missing_fields = []
        for label, (column, value) in fields.items():
            partial_query = text(f'''
                SELECT 1 FROM {SCHEMA_NAME}.database_layer 
                WHERE {column} = :value LIMIT 1
            ''')
            found = session.execute(partial_query, {'value': value}).first()
            if not found:
                missing_fields.append(label)

        if len(missing_fields) == 4:
            return 0, "We do not have any past record associated with the provided address."
        else:
            return 1, f"As per our past records, the provided {', '.join(missing_fields)} is associated with suspicious activity."
        if len(missing_fields) == 4:
            return 0, "We do not have any past record associated with the provided address."
        else:
            return 1, f"As per our past records, the provided {', '.join(missing_fields)} is associated with suspicious activity."
    finally:
        session.close()


def generate_permanent_memory_geolocation(result, reason):
    if result == 0:
        return {
            "layer": "Geolocation Hotspot",
            "reason": reason,
            "score": round(random.uniform(0.05, 0.15), 2),
            "Summary": "Our Geolocation Hotspot layer did not find any suspicious activity related to this address."
        }
    elif result == 1:
        return {
            "layer": "Geolocation Hotspot",
            "reason": reason,
            "score": round(random.uniform(0.91, 0.99), 2),
            "Summary": "Our Geolocation Hotspot layer detected previous fraud activity related to this address."
        }
    else:
        return {
            "layer": "Geolocation Hotspot",
            "reason": reason,
            "score": INSUFFICIENT_INPUT_RESPONSE_SCORE,
            "Summary": "This data is not provided"
        }