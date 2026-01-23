import requests
import json
from env import GEMINI_KEY

url_gemini = f'https://generativelanguage.googleapis.com/v1/models/gemini-1.5-flash:generateContent?key={GEMINI_KEY}'
def response_with_openai(combined_context, prompt):
    """
    Calls the OpenAI API to generate a response based on the provided context and prompt.

    Parameters:
        combined_context (str): The input context for the AI model.
        prompt (str): The prompt for the user query.

    Returns:
        str: The generated response from the AI model.
    """
    headers = {
    'Content-Type': 'application/json'
    }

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
    if result.status_code == 200:
        response_data = result.json()
        json_text = response_data['candidates'][0]['content']['parts'][0]['text']
        cleaned_json_text = json_text.strip("```json\n").strip()
        return json.loads(cleaned_json_text)
    else:
        return None



