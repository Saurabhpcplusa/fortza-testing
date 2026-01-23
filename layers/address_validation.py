import requests
import json
import random
from env import API_KEY

URL = f'https://addressvalidation.googleapis.com/v1:validateAddress?key={API_KEY}'

def validate_address(cust_street, cust_state, cust_city, zip_code):
    address_data = {
        "address": {
            "regionCode": "US",
            "locality": cust_city,
            "administrativeArea": cust_state,
            "postalCode": zip_code,
            "addressLines": [cust_street]
        },
        "previousResponseId": "",
        "enableUspsCass": True
    }

    headers = {'Content-Type': 'application/json'}

    response = requests.post(URL, headers=headers, data=json.dumps(address_data))

    if response.status_code == 200:
        api_response = response.json()

        frontend_response = address_validation(api_response)
        return frontend_response
    else:
        print("Error validating address")
        raise Exception("Error validating address")

def calculate_score(unconfirmed_components):
    num_unconfirmed = len(unconfirmed_components)
    if num_unconfirmed == 0:
        return  round(0.15 + (0.05 - 0.15) * random.random() ,2)
    elif num_unconfirmed == 1:
        return round (0.46 + (0.55 - 0.46) * random.random(),2)
    else:
        return  round (0.91 + (0.99 - 0.91) * random.random(),2)

def address_validation(api_response):
    has_unconfirmed_components = api_response['result']['verdict'].get('hasUnconfirmedComponents', False)
    unconfirmed_components = []
    
    for component in api_response['result']['address']['addressComponents']:
        if component['confirmationLevel'] != 'CONFIRMED':
            unconfirmed_components.append(component['componentType'])
    if has_unconfirmed_components:
        status = "invalid"
        message = "We were unable to confidently validate this address and it may indicate potential fraud risk."
    else:
        status = "valid"
        message = "The address is valid and complete."
    score = calculate_score(unconfirmed_components)

    if status == "invalid":
        suggestion_details = "The address you provided may be suspicious and could indicate potential fraud. This assessment is based on the following address components that could not be confirmed: " + ", ".join(component.replace('_', ' ').title() for component in unconfirmed_components) + "."
    else:
        suggestion_details = f"Our Address validation layer confirmed the validity of this {api_response['result']['address']['formattedAddress']}."

    frontend_response = {
        'layer':'Address validation',
        "status": status,
        "reason": message,
        "Summary": suggestion_details,
        "score": score,
    }
    return frontend_response

