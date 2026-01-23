import sentry_sdk
from services.fbi_service import calculate_fbi_score
from env import INSUFFICIENT_INPUT_RESPONSE_SCORE
from utils import is_blank 

def fbi_layer(data):
    input_name = data.get('customer_name')
    input_gender = data.get('gender')

    missing_fields = []

    if is_blank(input_name):
        missing_fields.append('customer_name')
    if is_blank(input_gender):
        missing_fields.append('gender')
    if missing_fields:
        data={
        'layer':'FBI',
        'score': INSUFFICIENT_INPUT_RESPONSE_SCORE,
        'reason': f"These fields are missing or empty: {', '.join(missing_fields)}",
        'Summary':'This Data is not provided',
        }
        return data
    
    data['name'] = input_name
    data['gender'] = input_gender

    fraud_score=calculate_fbi_score(data)
    fraud=check_fraud_based_on_score(fraud_score)
    if fraud=="Fraud":
        reason="Suspicious data. Fraud probability - High! FBI verified."
        data={
        'layer':'FBI',
        'score':fraud_score,
        'reason':reason,
        'Summary':'Our FBI layer analysis indicates that the data is suspicious and considered high risk.',
    }
    else:
        reason="Trustful data. Fraud probability - Low! FBI verified."
        data={
            'layer':'FBI',
        'score':fraud_score,
        'reason':reason,
        'Summary':'Our FBI layer analysis indicates that the data is trustworthy and considered low risk.',
    }
    return data

def check_fraud_based_on_score(fraud_score):
    if fraud_score > 0.95:
        return "Fraud"
    else:
        return "Not Fraud"
