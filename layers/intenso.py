import requests
import sentry_sdk
from env import AUTH_TOKEN
import random

def intenso_layer(order_date,salesperson_name,cust_state,cust_city,customer_name,dealer_name,wireless_package,Tntype,Autopay,devicename,devicetype,store_number):
    url = 'https://api.projectalphabet.ai/intenso'
    data = {
        'order_date': order_date,
        'salesperson_name':salesperson_name,
        'cust_state':cust_state,
        'cust_city':cust_city,
        'customer_name':customer_name,
        'dealer_name':dealer_name,
        'wireless_package':wireless_package,
        'Tntype':Tntype,
        'Autopay':Autopay,
        'devicename':devicename,
        'devicetype':devicetype,
        'store_number':store_number
    }

    response = requests.post(url, json=data, headers={'Authorization': AUTH_TOKEN})
    return response.text

def update_ai_layer_score(message_from_ai_layer):
    if 'error' in message_from_ai_layer:
        message_from_ai_layer = {
            "Previous Suspicious Activity": {
                "Summary": "Internal Error",
                "detail": "Internal Error",
                "fraud_status": 0,
                "score" : 0.5,
                "reason": "Internal Error",
            }
        }
    
    if 'fraud_status' in message_from_ai_layer:
        fraud_status = message_from_ai_layer['fraud_status']
        if fraud_status == 0:
            message_from_ai_layer["score"] = round(0.15 + (0.05 - 0.15) * random.random(),2)
      
        elif fraud_status == 1:
            message_from_ai_layer['score'] = round( 0.91 + (0.99 - 0.91) * random.random(),2)
    return message_from_ai_layer


def ai_layer_analysis(data):
    url = 'https://api.projectalphabet.ai/intenso'
    response = requests.post(url, json=data, headers={'Authorization': AUTH_TOKEN})
    return response.text
