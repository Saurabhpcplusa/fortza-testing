from models.fbi import FBIData
from db import Session
import random
import sentry_sdk

def calculate_fbi_score(data):
    session = Session()    
    try:
        input_name = data.get('name')
        input_gender = data.get('gender')

        query = session.query(FBIData).filter(
            (FBIData.name == input_name) | (FBIData.gender == input_gender)
        ).all()

        name_match = any(record.name == input_name for record in query)
        gender_match = any(record.gender == input_gender for record in query)

        if name_match and gender_match:
            return  round(0.91 + (0.99 - 0.91) * random.random(),2)
        elif name_match:
            return round(0.46 + (0.55 - 0.46) * random.random(), 2) 
        else:
            return round(0.05 + (0.15 - 0.05) * random.random(), 2)
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()  