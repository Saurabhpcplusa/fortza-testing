import requests
import random
import sentry_sdk
from env import AUTH_TOKEN

def geolocation_layer(zip_code):
    url = 'https://api.projectalphabet.ai/geolocation_hotspot_layer'
    data = {'zip_code': zip_code}
    
    response = requests.post(url, json=data, headers={'Authorization': AUTH_TOKEN}, timeout=10)
    return response.text

def update_geolocation_score(geolocation_result, zip_code=None):
    if 'error' in geolocation_result:
        geolocation_result = {
            'layer': 'Zip Code Proximity',
            "Summary": f"Invalid zipcode: {zip_code}" if zip_code else "Invalid zipcode",
            "reason": f"Invalid zipcode: {zip_code}" if zip_code else "Invalid zipcode",
            "score": 0.5
        }
    if 'fraud_count' in geolocation_result:
        fraud_count = geolocation_result['fraud_count']
        if fraud_count <= 2:
            geolocation_result["score"] = round(0.15 + (0.05 - 0.15) * random.random(),2)
        elif 2 < fraud_count <= 3:
            geolocation_result['score'] = round(0.46 + (0.55 - 0.46) * random.random(),2)
        elif fraud_count > 3:
            geolocation_result['score'] = round(0.91 + (0.99 - 0.91) * random.random(),2)
    return geolocation_result
