import requests
import json
from zerobouncesdk import ZeroBounce
import re
from env import GEMINI_KEY, ZERO_BOUNCE_API_KEY

zero_bounce = ZeroBounce(ZERO_BOUNCE_API_KEY)

# Fixed URL - using v1beta and correct model name
url_gemini = f'https://generativelanguage.googleapis.com/v1/models/gemini-2.5-flash:generateContent?key={GEMINI_KEY}'

headers = {
  'Content-Type': 'application/json'
}

def generate_llm_prompt(json_response, name): 
    prompt = f"""
        
# Fraud Detection Expert Evaluation

You are a specialized fraud detection expert tasked with evaluating the legitimacy of an email validation result. Your analysis will help determine potential fraudulent activity associated with the provided email details. Please follow these steps:

## Step-by-Step Evaluation:

1. **Analyze the email validation data** from the email verifying service, which returns details such as:
   - Name of the customer
   - Email address in question
   - Validation status (whether the email is valid or invalid)
   - Sub-status of the validation result
   - Whether the email is using a free or paid service

2. **Evaluate the email address** itself by considering the following key factors:
   - **Fraud Indicators**: Look for suspicious patterns like gibberish or random letters, strange formatting, mismatched domains, or ambiguous content.
   - **Famous Figures**: If the email contains the name of a famous political figure, superstar, sports committee member, sports personality, media personality, or well-known organization, flag it with a high fraud score between 0.90 and 0.99, regardless of other indicators.
   - **Name Matching**: If the email address does not contain any part of the user's name (e.g., no match to the first or last name), flag it as potentially fraudulent. 
      - **Example**: If the user's name is "Sam Reed," normal email addresses might look like "samreedl7@yahoo.com," "sredd23@gmail.com," or "sam@gmail.com." If no such pattern exists, the email may be flagged.
   - **Suspicious or Famous Domain Names**: Emails with domains linked to free services or containing references to sports teams, celebrities (e.g., "scarlettjohansson@gmail.com"), or organizations (e.g., "nyknicks@yahoo.com") are likely fraudulent.

3. **Summarize and Provide a Decision** based on the following criteria:
   - Inconsistencies in the provided email validation details (e.g., mismatched domain, sub-status issues).
   - Unusual patterns that indicate fraud, such as the inclusion of well-known names or mismatched information.

## Email Validation Result:
- **Email**: `{json_response['address']}`
- **Status**: `{json_response['status']}`
- **Sub-status**: `{json_response['sub_status']}`
- **Free Email Provider**: `{json_response['free_email']}`
- **Did You Mean**: `{json_response['did_you_mean']}`
- **Domain**: `{json_response['domain']}`
- **Domain Age (Days)**: `{json_response['domain_age_days']}`
- **SMTP Provider**: `{json_response['smtp_provider']}`
- **MX Record Found**: `{json_response['mx_found']}`
- **MX Record**: `{json_response['mx_record']}`
- **Name**: `{name}`

## Analysis Criteria:
- Assess inconsistencies in the provided information.
- Look for unusual patterns that may indicate fraud.
- If the email contains the name of a famous political figure, superstar, sports committee member, sports personality, or media personality, automatically assign a high fraud score between 0.90 and 0.99, regardless of other indicators.
- Check whether the email contains parts of the user's name. If not, flag as potentially fraudulent.
- Look for suspicious use of famous entities (e.g., sports teams or celebrities) in the email.

### Output Format:
Please provide your findings in the following JSON format:
{{
    "fraud_score": "score between 0 and 1 (e.g., 0.70, 0.85)",
    "reason": "a brief justification for your assessment",
    "summary": "a concise summary of your findings"
}}

        """

    return prompt


def zb_validate_response_to_json(zb_response):
    # Create a dictionary from the ZBValidateResponse object
    json_ready_data = {
        'address': zb_response.address,
        'status': zb_response.status.value,  # Convert enum to string
        'sub_status': zb_response.sub_status.value,  # Convert enum to string
        'free_email': zb_response.free_email,
        'did_you_mean': zb_response.did_you_mean,
        'account': zb_response.account,
        'domain': zb_response.domain,
        'domain_age_days': zb_response.domain_age_days,
        'smtp_provider': zb_response.smtp_provider,
        'mx_found': zb_response.mx_found,
        'mx_record': zb_response.mx_record,
        'firstname': zb_response.firstname,
        'lastname': zb_response.lastname,
        'gender': zb_response.gender,
        'country': zb_response.country,
        'region': zb_response.region,
        'city': zb_response.city,
        'zipcode': zb_response.zipcode,
        'processed_at': zb_response.processed_at.isoformat()  # Convert datetime to ISO 8601 string
    }

    return json_ready_data


def generate_email_validate_response(email, name):
    response = zero_bounce.validate(email)
    res = zb_validate_response_to_json(response)
    prompt = generate_llm_prompt(res, name)
    payload = json.dumps({
        "contents": [
            {
                "parts": [
                    {
                        "text": prompt
                    }
                ]
            }
        ]
    })
    result = requests.request("POST", url_gemini, headers=headers, data=payload)
    result_json = result.json()
    
    if 'candidates' not in result_json:
        if 'error' in result_json:
            error_msg = result_json['error'].get('message', 'Unknown API error')
            return {
                "error": f"Gemini API error: {error_msg}",
                "layer": "Domain Validation"
            }
        
        if 'promptFeedback' in result_json:
            block_reason = result_json['promptFeedback'].get('blockReason', 'Unknown')
            return {
                "error": f"Content blocked by safety filters: {block_reason}",
                "layer": "Domain Validation"
            }
        return {
            "error": "Invalid API response structure",
            "layer": "Domain Validation"
        }
    try:
        json_text = result_json['candidates'][0]['content']['parts'][0]['text']
    except (KeyError, IndexError):
        return {
            "error": "Failed to parse API response",
            "layer": "Domain Validation"
        }
    
    json_match = re.search(r'```json\n({.*?})\n```', json_text, re.DOTALL)
    if not json_match:
        json_match = re.search(r'({[\s\S]*})', json_text)
    
    if not json_match:
        return {
            "error": "Could not parse fraud detection response",
            "layer": "Domain Validation"
        }
    
    json_string = json_match.group(1)
    fraud_data = json.loads(json_string)
    
    fraud_score = fraud_data.get('fraud_score')
    reason = fraud_data.get('reason')
    summary = fraud_data.get('summary')
    
    return {
        "score": fraud_score,
        "reason": reason,
        "Summary": summary,
        "layer": "Domain Validation"
    }