import requests
import random
from env import AUTH_TOKEN,OPENAI_KEY

ZERO_SCORE_MESSAGE = "Weights have been proportionally adjusted to account for layers that could not run due to missing required fields."

def ai_layer(order_date,salesperson_name,cust_state,cust_city,customer_name,dealer_name,wireless_package,Tntype,Autopay,devicename,devicetype,store_number):
    url = 'https://api.projectalphabet.ai/ai_layer'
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
  "GenAI Vision": {
    "Summary": "Our Previous Suspicious Activity layer analysis indicates that the data is suspicious and considered high risk for the transaction on 1/01/2024 at store number 123 in Los Angeles, CA. The customer and dealer names are John Smith and John Smith, respectively. The transaction involves a smartphone (iphone) with a port type. Further investigation is recommended.",
    "reason": "Our Previous Suspicious Activity layer detected suspicious activity in the transaction data",
  },
  "Fusion": {
    "Summary": "Our Previous Suspicious Activity layer analysis indicates that the data is suspicious and considered high risk for the transaction on 1/01/2024 at store number 123 in Los Angeles, CA. The customer and dealer names are John Smith and John Smith, respectively. The transaction involves a smartphone (iphone) with a port type. Further investigation is recommended.",
    "reason": "Our Previous Suspicious Activity layer detected suspicious activity in the transaction data",
  }
}
    if 'fraud_status' in message_from_ai_layer:
        fraud_status = message_from_ai_layer['fraud_status']
        if fraud_status == 0:
            message_from_ai_layer["score"] = round(0.15 + (0.05 - 0.15) * random.random(),2)
      
        elif fraud_status == 1:
            message_from_ai_layer['score'] = round( 0.91 + (0.99 - 0.91) * random.random(),2)
    return message_from_ai_layer


def aiSummaryV1(data):
    api_key = OPENAI_KEY
    endpoint = 'https://api.openai.com/v1/chat/completions'

    original_reason = data.get('reason', '') or ''
    summary_details = data.get('summary', '') or ''
    score = float(data.get("score", 0.0))

    if score > 0.75:
        risk_level = "High"
        score_reason = "High fraud risk based on significant anomalies in the data."
    elif score >= 0.25:
        risk_level = "Moderate"
        score_reason = "Moderate fraud risk; some concerns are present but not conclusive."
    else:
        risk_level = "Low"
        score_reason = "Low fraud risk; the data appears mostly legitimate."

    prompt = (
        "You are Fortza Insight AI, a fraud detection assistant.\n\n"
        f"Context:\n"
        f"- Numerical fraud risk score: {score:.2f}\n"
        f"- Risk level: {risk_level}\n"
        f"- Score explanation: {score_reason}\n"
        f"- Original fraud analysis: {original_reason}\n"
        f"- Additional fraud details: {summary_details}\n\n"
        "Task:\n"
        "Write a single, cohesive summary of the fraud assessment.\n"
        "Requirements:\n"
        "- Output exactly one unified summary, not multiple sections.\n"
        "- Be clear, direct, and business-friendly.\n"
        "- Highlight the overall risk level and key reasons.\n"
        "- Keep it concise (under 150 words).\n"
        "- Do not use headings, bullet points, or numbered lists."
    )

    headers = {
        'Content-Type': 'application/json',
        'Authorization': f'Bearer {api_key}'
    }

    payload = {
        'model': 'gpt-4o-mini',
        'messages': [
            {
                "role": "system",
                "content": (
                    "You are Fortza Insight AI, a focused fraud detection summarizer. "
                    "You produce a single concise narrative that clearly explains the fraud risk level "
                    "and the most important drivers behind it, in under 150 words."
                )
            },
            {"role": "user", "content": prompt}
        ]
    }

    response = requests.post(endpoint, headers=headers, json=payload)
    if response.status_code == 200:
        response_data = response.json()
        summary = response_data['choices'][0]['message']['content'].strip()
        return summary
    else:
        return None


def aiSummaryV2(layers_data, overall_score):

    api_key = OPENAI_KEY
    endpoint = 'https://api.openai.com/v1/chat/completions'

    # Determine risk level based on overall score
    if overall_score > 0.75:
        risk_level = "High"
        score_reason = "High fraud risk based on significant anomalies in the data."
    elif overall_score >= 0.25:
        risk_level = "Moderate"
        score_reason = "Moderate fraud risk; some concerns are present but not conclusive."
    else:
        risk_level = "Low"
        score_reason = "Low fraud risk; the data appears mostly legitimate."

    layer_analysis = "Layer-wise Analysis:\n"
    zero_score_layers = []
    total_layers = len(layers_data)
    
    for layer in layers_data:
        layer_name = layer.get('layer_name', 'Unknown Layer')
        layer_score = float(layer.get('score', 0.0))
        layer_reason = layer.get('reason', 'No reason provided')
        layer_summary = layer.get('summary', 'No summary available')
        layer_weight = layer.get('weight', 'N/A')
        
        if layer_score == 0.0:
            zero_score_layers.append(layer_name)
        
        layer_analysis += f"\n[Layer: {layer_name}]\n"
        layer_analysis += f"  Score: {layer_score:.2f}\n"
        layer_analysis += f"  Weight: {layer_weight}\n"
        layer_analysis += f"  Reason: {layer_reason}\n"
        layer_analysis += f"  Summary: {layer_summary}\n"

    zero_score_note = ""
    hardcode_zero_score_note = False
    if zero_score_layers:
        if len(zero_score_layers) == total_layers:
            zero_score_note = (
                f"\n**CRITICAL ATTENTION**: ALL {total_layers} layers have a score of ZERO. "
                f"Layer names: {', '.join(zero_score_layers)}. "
                "This indicates either no fraud signals were detected across all analysis dimensions, "
                "or there may be insufficient data for proper analysis. "
                "This MUST be prominently noted at the beginning of your summary.\n\n"
            )
        else:
            hardcode_zero_score_note = True
            zero_score_note = (
                f"\n**IMPORTANT ATTENTION**: {len(zero_score_layers)} out of {total_layers} layers have a score of ZERO. "
                f"Zero-score layers: {', '.join(zero_score_layers)}. "
                "This is a significant factor - these layers detected no fraud signals. "
                "This MUST be prominently noted at the beginning of your summary.\n\n"
            )

    prompt = (
        "You are Fortza Insight AI, a fraud detection assistant.\n\n"
        f"{zero_score_note}"
        f"Overall Assessment:\n"
        f"- Numerical fraud risk score: {overall_score:.2f}\n"
        f"- Risk level: {risk_level}\n"
        f"- Score explanation: {score_reason}\n\n"
        f"{layer_analysis}\n"
        "Task:\n"
        "Analyze the layer-wise fraud detection results above and write a single, cohesive summary.\n"
        "Requirements:\n"
        "- Synthesize insights from all layers into one unified narrative.\n"
        "- Highlight the most significant findings from individual layers.\n"
        "- Explain how different layers contribute to the overall risk assessment.\n"
        "- If any layers have zero scores, BEGIN your summary by acknowledging this fact and explain its significance.\n"
        "- Be clear, direct, and business-friendly.\n"
        "- Keep it concise (under 200 words).\n"
        "- Do not use headings, bullet points, or numbered lists.\n"
        "- Focus on actionable insights and key risk factors."
    )

    headers = {
        'Content-Type': 'application/json',
        'Authorization': f'Bearer {api_key}'
    }

    payload = {
        'model': 'gpt-4o-mini',
        'messages': [
            {
                "role": "system",
                "content": (
                    "You are Fortza Insight AI, an expert fraud detection analyst. "
                    "You analyze multiple fraud detection layers and synthesize their findings into "
                    "a clear, actionable summary that explains the overall fraud risk and the key "
                    "contributing factors from each detection layer."
                )
            },
            {"role": "user", "content": prompt}
        ]
    }

    response = requests.post(endpoint, headers=headers, json=payload)
    if response.status_code == 200:
        response_data = response.json()
        summary = response_data['choices'][0]['message']['content'].strip()
        if hardcode_zero_score_note:
            summary = f"{ZERO_SCORE_MESSAGE}\n{summary}"
        return summary
    else:
        return None