import time
import json
import random
import requests
from env import OPENAI_KEY

def generate_prompt(name, email, address, gender, zipCode, city):
    # Construct the prompt message with customer information using string formatting
    prompt = f'''
    You are an advanced fraud detection system trained to analyze transaction data and
    identify potential fraudulent activities. Your task is to examine the provided transaction
    details carefully and determine the likelihood of fraud. Please follow these steps:
    1.Analyze the given transaction data thoroughly.
    2.Consider various fraud indicators and patterns.
    3.Provide a fraud risk assessment (Low, Medium, or High).

    
    Customer Name: {name}, Customer Email: {email}, Customer Address: {address}, Customer zipcode: {zipCode}, Customer Gender:{gender}, Customer City: {city}.
    
    Please respond only your classification in the following JSON format:
    {{
     "classification": "chosen_classification",
     "score":"confidence_score between 0-1, (example-> 0.70, 0.65 )",
     "reason": "very short one_line_justification",
     "Summary":"a short summary of the reason"
    }}
    please give the above json object only in response
    
    
    Fraud Indicators to Consider:
      - Inconsistencies in customer information (e.g., name, address, email)
      - Unusual patterns in the transaction details
      - unusual mismatch of name, email and gender
      - Mismatches between provided information and expected norms
      - Red flags in the email address or other contact information
      - mismatch of zipcode and address and city
      - Any other relevant factors based on the given data

    **Ethical and Moral Considerations:**
     - Ensure fairness and transparency in your classification decision.
     - Use diverse and representative data to avoid biases and discrimination.
     - Consider different scenarios and make a reasonable judgement.

   
    Please take this into account when making your classification decision and provide a concise justification (`reason`) reflecting ethical principles.

    Your thoughtful classification contributes to maintaining ethical standards in our fraud detection efforts. Thank you for your careful consideration! '''
    
    return prompt

def check_moderation(text):
    headers = {
        "Authorization": f"Bearer {OPENAI_KEY}",
        "Content-Type": "application/json"
    }
    
    payload = {
        "input": text
    }
    
    response = requests.post(
        "https://api.openai.com/v1/moderations", 
        headers=headers, 
        json=payload
    )
    
    response.raise_for_status()
    moderation_results = response.json()['results'][0]
    
    return moderation_results['flagged']

def classify_with_openai(name, email, address, gender, zipCode, city):
    moderation_text = f"{name} {email} {address} {gender} {zipCode} {city}"
    
    moderation_result = check_moderation(moderation_text)
    if moderation_result:
        return {
                "score": 1.0,
                "reason": "Inappropriate content detected",
                "Summary": "Given data contains inappropriate content, Please check your data and retry",
                "layer": "Identity Signal "
            }
    
    prompt = generate_prompt(name, email, address, gender, zipCode, city)
    
    headers = {
        "Authorization": f"Bearer {OPENAI_KEY}",
        "Content-Type": "application/json"
    }
    
    payload = {
        "model": "gpt-4o-mini",
        "response_format": {"type": "json_object"},
        "messages": [
            {
                "role": "system", 
                "content": "You are an advanced fraud detection system analyzing customer data."
            },
            {
                "role": "user", 
                "content": prompt
            }
        ]
    }
    
    response = requests.post(
        "https://api.openai.com/v1/chat/completions", 
        headers=headers, 
        json=payload
    )
    
    response.raise_for_status()
    result = response.json()['choices'][0]['message']['content']
    parsed_result = json.loads(result)
    classification = parsed_result.get("classification", "").lower()

    if classification == "low":
        parsed_result['score'] = round(0.05 + (0.15 - 0.05) * random.random(), 2)
    elif classification == "medium":
        parsed_result['score'] = round(0.46 + (0.55 - 0.46) * random.random(), 2)
    elif classification == "high":
        parsed_result['score'] = round(0.91 + (0.99 - 0.91) * random.random(), 2)
    else:
        parsed_result['score'] = 0  # fallback if classification is not returned properly
    
    return {
        "score": parsed_result["score"],
        "reason": parsed_result["reason"],
        "Summary": parsed_result["Summary"],
        "layer": "Identity Signal"
    }

def classify_customer_interaction(name, email, address, gender, zipCode, city, max_retries=3):
    for attempt in range(max_retries):
        try:
            result = classify_with_openai(name, email, address, gender, zipCode, city)
            if result:
                return result
        except Exception:
            if attempt == max_retries - 1:
                raise
            time.sleep(2)
