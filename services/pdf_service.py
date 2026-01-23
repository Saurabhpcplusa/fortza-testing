import requests
from datetime import datetime
import ast
import time
import sentry_sdk


def generatePDF(email, output_json, final_summary, details_json):
    if isinstance(final_summary, str) and final_summary.startswith('"') and final_summary.endswith('"'):
        final_summary = final_summary[1:-1]
    outputJsonDict = ast.literal_eval(output_json)
    detailsJsonDict = ast.literal_eval(details_json)

    updatedDetailsDict = {}
    for key in detailsJsonDict:
        newKey = key.replace(' layer', '')
        updatedDetailsDict[newKey] = detailsJsonDict[key]
    del detailsJsonDict

    layers = []
    detailedAnalysisData = []
    layerDetails = []

    for key in outputJsonDict:
        layers.append(key)
        detailedAnalysisData.append({
            "name": key,
            "score": outputJsonDict[key]['score'],
            "reason": outputJsonDict[key]['reason'],
            "summary": outputJsonDict[key]['Summary']
        })
        for key2 in updatedDetailsDict:
            if key == key2:
                layerDetails.append({
                    "name": key,
                    "description": updatedDetailsDict[key2]
                })

    generate_url = "http://localhost:3000/report/generate"
    payload = {
        "name": email,
        "createdDate": datetime.now().strftime("%d-%B-%Y %H:%M"),
        "layers": layers,
        "layerDetails": layerDetails,
        "detailedAnalysisData": detailedAnalysisData,
        "user": email,
        "summaryText": final_summary
    }
    headers = {"Content-Type": "application/json"}

    response = requests.post(generate_url, headers=headers, json=payload)
    response.raise_for_status()
    response_data = response.json()
    jobId = response_data.get('jobId')
    if not jobId:
        return None

    status_url = f"http://localhost:3000/report/status/{jobId}"
    while True:
        status_response = requests.get(status_url)
        if status_response.status_code == 404:
            return None
        
        status_response.raise_for_status()
        status_data = status_response.json()
        status = status_data.get('status')

        if status == 'completed':
            filePath = status_data.get('filePath')
            if not filePath:
                return None
            return filePath
        elif status == 'failed':
            return None
        
        time.sleep(1)
