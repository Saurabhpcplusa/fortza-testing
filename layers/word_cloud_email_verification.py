import requests
import random
from env import AUTH_TOKEN
import sentry_sdk

def word_cloud_email(email):
    url = 'https://api.projectalphabet.ai/word_cloud_email'
    data = { 'email': email }
    response = requests.post(url, json=data, headers={'Authorization': AUTH_TOKEN})
    return response.text

def update_fraud_scores_email(fraud_word_cloud_dict):
    if 'fraud_status' in fraud_word_cloud_dict:
        fraud_status = fraud_word_cloud_dict["fraud_status"]
        if fraud_status == 0:
            fraud_word_cloud_dict["score"] = round(0.15 + (0.05 - 0.15) * random.random(),2) 
        elif fraud_status == 1:
            fraud_word_cloud_dict["score"] = round(0.91 + (0.99 - 0.91) * random.random(),2)
    return fraud_word_cloud_dict