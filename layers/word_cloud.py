import requests
from env import AUTH_TOKEN
import sentry_sdk

def word_cloud(name, email):
    url = 'https://api.projectalphabet.ai/wordcloud/'
    data = {
        'name': name,
        'email': email
    }
    response = requests.post(url, json=data, headers={'Authorization': AUTH_TOKEN})
    return response.text

def update_fraud_scores(fraud_word_cloud_dict):
    if 'fraud_status' in fraud_word_cloud_dict:
        fraud_status = fraud_word_cloud_dict["fraud_status"]
        if fraud_status == 0:
            fraud_word_cloud_dict["score"] = 0.15
        elif fraud_status == 1:
            fraud_word_cloud_dict["score"] = 0.95
    return fraud_word_cloud_dict
