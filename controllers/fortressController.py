from layers.permanent_memory_user_details import check_customer_in_database,generate_permanent_memory_details
from layers.permanent_memory_geolocation import check_address_in_database,generate_permanent_memory_geolocation
from layers.word_cloud_email_verification import word_cloud_email,update_fraud_scores_email
from layers.word_cloud_name_verification import word_cloud_name,update_fraud_scores
from layers.geolocation_layer import geolocation_layer,update_geolocation_score
from layers.address_validation import validate_address
from layers.ai_layer import ai_layer,update_ai_layer_score
from layers.intenso import intenso_layer
from layers.energico import energico_layer
from layers.fbi_layer import fbi_layer
from layers.email_validate_layer import generate_email_validate_response
from layers.anomaly_layer_generator import aa
from layers.ipLayerController import getInfoBasedOnIP
from env import INSUFFICIENT_INPUT_RESPONSE_SCORE
from functools import wraps
import random
import json
import asyncio
from utils import is_blank
from services.sentry_instrumentation import capture_sentry_exceptions_and_trace, trace_db_query


@capture_sentry_exceptions_and_trace("permanent_memory_user_details")
async def permanent_memory_user_details_controller(data):
    name = data.get('customer_name')
    email = data.get('email')
    missing_fields = []
    if is_blank(name):
        missing_fields.append('customer_name')
    if is_blank(email):
        missing_fields.append('email')
    if missing_fields:
        missing_reason = f"These fields are missing or empty: {', '.join(missing_fields)}"
        permanent_memory_user_details = generate_permanent_memory_details(-1, missing_reason)
        return_data = {
            "Historical Customer Data (Deterministic)": permanent_memory_user_details}
        return return_data

    # Instrument DB query - run in thread pool to avoid blocking
    with trace_db_query("check_customer") as span:
        fraud_customer_in_database, reason = await asyncio.to_thread(
            check_customer_in_database, name, email
        )
        if span:
            span.set_tag("found_in_db", fraud_customer_in_database != -1)

    permanent_memory_user_details = generate_permanent_memory_details(fraud_customer_in_database, reason)
    return_data = {
        "Historical Customer Data (Deterministic)": permanent_memory_user_details}
    return return_data

@capture_sentry_exceptions_and_trace("gilbert_layer")
async def gilbert_layer_controller(data):
    email = data.get('email')
    name = data.get('customer_name')

    missing_fields = []
    if is_blank(email):
        missing_fields.append('email')
    if is_blank(name):
        missing_fields.append('customer_name')
    if missing_fields:
        json_data =  {"Domain Validation":{
                        "score": INSUFFICIENT_INPUT_RESPONSE_SCORE,
                        "reason": f"These fields are missing or empty: {', '.join(missing_fields)}",
                        "Summary":'This Data is not provided',
                        "layer": "Domain Validation",
                    }}
        return json_data

    # Email validation includes external API calls (ZeroBounce, Gemini)
    # These are instrumented in the email_validate_layer module
    # Run in thread pool to avoid blocking event loop
    email_validate_response = await asyncio.to_thread(
        generate_email_validate_response, email, name
    )
    return_data = {
        "Domain Validation": email_validate_response}
    return return_data

@capture_sentry_exceptions_and_trace("ip_address")
def ip_address_controller(data):
    # IP layer includes external API call (vpnapi.io)
    # This is instrumented in the ipLayerController module
    return getInfoBasedOnIP(data)

def transform_data(input_data):
    # Define the mapping of old keys to new keys
    key_mapping = {
        "customer_name": "cn",
        "order_date": "od",
        "salesperson_name": "sn",
        "cust_state": "cs",
        "cust_city": "cc",
        "dealer_name": "dn",
        "wireless_package": "wp",
        "Tntype": "tt",
        "Autopay": "ap"
    }

    # Create a new dictionary for the output
    output_data = {}
    
    # Transform the keys using the mapping
    for old_key, new_key in key_mapping.items():
        if old_key in input_data:
            output_data[new_key] = input_data[old_key]
    
    # Add any additional keys that are not mapped
    output_data["email"] = input_data["email"]
    output_data["zip_code"] = input_data["zip_code"]
    output_data["devicename"] = input_data["devicename"]
    output_data["devicetype"] = input_data["devicetype"]
    output_data["store_number"] = input_data["store_number"]
    output_data["gender"] = input_data["gender"]

    return output_data


@capture_sentry_exceptions_and_trace("anomaly_layer")
async def anomaly_layer_controller(data):
    required_params = [
        'customer_name', 'order_date', 'salesperson_name', 'cust_state', 'cust_city',
        'dealer_name', 'wireless_package', 'Tntype', 'Autopay', 'email', 'zip_code',
        'devicename', 'devicetype', 'store_number', 'gender'
    ]
    missing_fields = [param for param in required_params if is_blank(data.get(param))]
    if missing_fields:
        return {'Anomaly':{ 
                        "score": INSUFFICIENT_INPUT_RESPONSE_SCORE,
                        "reason": f"These fields are missing or empty: {', '.join(missing_fields)}",
                        "Summary":'This Data is not provided',
                        "layer": "Anomaly",
    }}
    
    td = transform_data(data)
    # Run ML model inference in thread pool
    json_data = await asyncio.to_thread(aa, td)
    if 'error' in json_data:
        return {'Anomaly':{ 
                        "score": INSUFFICIENT_INPUT_RESPONSE_SCORE,
                        "reason": f"These fields are missing or empty: {', '.join(required_params)}",
                        "Summary":'This Data is not provided',
                        "layer": "Anomaly",

    }}
        
    return {'Anomaly':{ 
                        # "classification": classification,
                        "score": round(0.91 + (0.99 - 0.91) * random.random(),2) if json_data["prediction"][0] == -1 else round (0.15 + (0.05 - 0.15) * random.random(),2),
                        "reason": json_data["reason"],
                        "Summary":json_data["Summary"],
                        # "model_name":model_name,
                        "layer": "Anomaly",

    }}


@capture_sentry_exceptions_and_trace("permanent_memory_geolocation")
async def permanent_memory_geolocation_controller(data):
    cust_street = data.get('cust_street')
    cust_state = data.get('cust_state')
    cust_city = data.get('cust_city')
    zip_code = data.get('zip_code')

    missing_fields = []
    if is_blank(cust_street):
        missing_fields.append('cust_street')
    if is_blank(cust_city):
        missing_fields.append('cust_city')
    if is_blank(cust_state):
        missing_fields.append('cust_state')
    if is_blank(zip_code):
        missing_fields.append('zip_code')
    if missing_fields:
        missing_reason = f"These fields are missing or empty: {', '.join(missing_fields)}"
        permanent_memory_geolocation = generate_permanent_memory_geolocation(-1, missing_reason)
        return_data = {
             "Geolocation Hotspot (Deterministic)": permanent_memory_geolocation,}
        return return_data

    # Instrument DB query - run in thread pool
    with trace_db_query("check_address") as span:
        fraud_address_in_database, reason = await asyncio.to_thread(
            check_address_in_database, cust_street, cust_city, cust_state, zip_code
        )
        if span:
            span.set_tag("found_in_db", fraud_address_in_database != -1)

    permanent_memory_geolocation = generate_permanent_memory_geolocation(fraud_address_in_database, reason)
    return_data = {
             "Geolocation Hotspot (Deterministic)": permanent_memory_geolocation,}

    return return_data



@capture_sentry_exceptions_and_trace("google_address_validation")
async def google_address_validation_controller(data):

    cust_street = data.get('cust_street')
    cust_state = data.get('cust_state')  
    cust_city = data.get('cust_city')
    zip_code = data.get('zip_code')

    missing_fields = []
    if is_blank(cust_street):
        missing_fields.append('cust_street')
    if is_blank(cust_city):
        missing_fields.append('cust_city')
    if is_blank(cust_state):
        missing_fields.append('cust_state')
    if is_blank(zip_code):
        missing_fields.append('zip_code')
    if missing_fields:
        missing_reason = f"These fields are missing or empty: {', '.join(missing_fields)}"
        frontend_response = {
        'layer':'Address validation',
        "status": missing_reason,
        "reason": missing_reason, 
        "Summary": "This Data is not provided",
        "score": INSUFFICIENT_INPUT_RESPONSE_SCORE,
        }
        return_data ={
        "Address validation (Deterministic)": frontend_response}
        return return_data
    

    # Run address validation in thread pool (external API call)
    validation_result = await asyncio.to_thread(
        validate_address, cust_street, cust_state, cust_city, zip_code
    )
    return_data ={
        "Address validation (Deterministic)": {
            "Summary": validation_result["Summary"],
            "layer": validation_result["layer"],
            "reason": validation_result["reason"],
            "score": validation_result["score"],
        }
    }
    return return_data

@capture_sentry_exceptions_and_trace("word_cloud_name_verification")
async def word_cloud_name_verification_controller(data):
    name = data.get('customer_name')
    if is_blank(name):
        fraud_word_cloud_dict = {
            "Summary": "This Data is not provided",
            "score": INSUFFICIENT_INPUT_RESPONSE_SCORE,
            "reason": "These fields are missing or empty: customer_name",
            "layer": "Name Recognition" }
        return_data = {"Name Recognition": fraud_word_cloud_dict,}
        return return_data
    
    # Run word cloud analysis in thread pool
    fraud_word_cloud = await asyncio.to_thread(word_cloud_name, name)
    fraud_word_cloud_dict = json.loads(fraud_word_cloud)

    if 'error' in fraud_word_cloud_dict:
        return_data = {
            "Name Recognition": {
                "Summary": "Unable to process request",
                "layer": "Name Recognition",
                "reason": "Internal Error",
                "score": 0.5,
        }}
    else:
        fraud_word_cloud_dict = update_fraud_scores(fraud_word_cloud_dict['name_result'])
    
        return_data = {"Name Recognition": {
            "Summary": fraud_word_cloud_dict["Summary"],
            "layer": fraud_word_cloud_dict["layer"],
            "reason": fraud_word_cloud_dict["reason"],
            "score": fraud_word_cloud_dict["score"],
        }}

    return return_data

@capture_sentry_exceptions_and_trace("word_cloud_email_verification")
async def word_cloud_email_verification_controller(data):

    email = data.get('email')
    if is_blank(email):
        fraud_word_cloud_dict = {
            "Summary": "This Data is not provided",
            "score": INSUFFICIENT_INPUT_RESPONSE_SCORE,
            "reason": "These fields are missing or empty: email",
            "layer": "Email Recognition" }
        return_data = {"Email Recognition": fraud_word_cloud_dict,}
        return return_data
    
    # Run word cloud analysis in thread pool
    fraud_word_cloud = await asyncio.to_thread(word_cloud_email, email)
    fraud_word_cloud_dict = json.loads(fraud_word_cloud)

    if 'error' in fraud_word_cloud_dict:
        return_data = {
            "Email Recognition": {
                "Summary": "Unable to process request",
                "layer": "Email Recognition",
                "reason": "Internal Error",
                "score": 0.5,
        }}
    else:
        fraud_word_cloud_dict = update_fraud_scores_email(fraud_word_cloud_dict['email_result'])
    
        return_data = {"Email Recognition": {
            "Summary": fraud_word_cloud_dict["Summary"],
            "layer": fraud_word_cloud_dict["layer"],
            "reason": fraud_word_cloud_dict["reason"],
            "score": fraud_word_cloud_dict["score"],
        }}

    return return_data

@capture_sentry_exceptions_and_trace("geolocation_hotspot_layer")
async def geolocation_hotspot_layer_controller(data):
    zip_code = data.get('zip_code')

    if is_blank(zip_code):
        geolocation_result ={
            'layer': 'Zip Code Proximity',
            "Summary": "This Data is not provided",
            "score": INSUFFICIENT_INPUT_RESPONSE_SCORE,
            "reason": "These fields are missing or empty: zip_code"
        }
        return_data = {
            "Zip Code Proximity":geolocation_result,}
        return return_data


    # Run geolocation analysis in thread pool
    message_from_geolocation_layer = await asyncio.to_thread(geolocation_layer, zip_code)
    message_from_geolocation_layer_dict = json.loads(message_from_geolocation_layer)
    message_from_geolocation_layer_dict = update_geolocation_score(message_from_geolocation_layer_dict, zip_code)
    return_data = {
    "Zip Code Proximity": {'layer': 'Zip Code Proximity', "Summary": message_from_geolocation_layer_dict['Summary'], "score": message_from_geolocation_layer_dict['score'], "reason": message_from_geolocation_layer_dict['reason']},}
    return return_data

@capture_sentry_exceptions_and_trace("ai_layer")
async def ai_layer_controller(data):
    required_params = [
        'order_date', 'salesperson_name', 'cust_state', 'cust_city', 'customer_name',
        'dealer_name', 'wireless_package', 'Tntype', 'Autopay', 'devicename',
        'devicetype', 'store_number'
    ]

    missing_fields = [param for param in required_params if is_blank(data[param])]
    if missing_fields:
        return_data = {
            "Previous Suspicious Activity": {
                "Summary": "This data is not provided",
                "reason": f"These fields are missing or empty: {', '.join(missing_fields)}",
                "score": INSUFFICIENT_INPUT_RESPONSE_SCORE,
                'layer': 'Previous Suspicious Activity'
            }
        }
        return return_data

    order_date = data['order_date']
    salesperson_name = data['salesperson_name']
    cust_state = data['cust_state']
    cust_city = data['cust_city']
    customer_name = data['customer_name']
    dealer_name = data['dealer_name']
    wirless_package = data['wireless_package']
    Tntype = data['Tntype']
    Autopay = data['Autopay']
    devicename = data['devicename']
    devicetype = data['devicetype']
    store_number = data['store_number']

    # Run AI layer inference in thread pool
    message_from_ai_layer = await asyncio.to_thread(
        ai_layer, order_date, salesperson_name, cust_state, cust_city, 
        customer_name, dealer_name, wirless_package, Tntype, Autopay, 
        devicename, devicetype, store_number
    )
    message_from_ai_layer = json.loads(message_from_ai_layer)
    if "error" in message_from_ai_layer:
        message_from_ai_layer = update_ai_layer_score(message_from_ai_layer)
    else:    
        GenAI_Vision = message_from_ai_layer.get("GenAI Vision", 0)
        Fusion = message_from_ai_layer.get("Fusion", 0)
        GenAI_Vision = update_ai_layer_score(GenAI_Vision)
        Fusion = update_ai_layer_score(Fusion)
    
        message_from_ai_layer ={
            "GenAI_Vision": GenAI_Vision,
            "Fusion": Fusion,
    'layer': 'Previous Suspicious Activity'
        }
    return_data = {
        "Previous Suspicious Activity": message_from_ai_layer
       

}
    return return_data

@capture_sentry_exceptions_and_trace("fbi_layer")
async def fbi_layer_controller(data):
    # FBI layer includes DB query
    # This is instrumented in the fbi_layer module
    # Run in thread pool to avoid blocking
    message_from_fbi_layer = await asyncio.to_thread(fbi_layer, data)
    return_data = {
        "FBI": message_from_fbi_layer}
    return return_data


@capture_sentry_exceptions_and_trace("intenso")
async def intenso_controller(data):
    required_params = [
        'order_date', 'salesperson_name', 'cust_state', 'cust_city', 'customer_name',
        'dealer_name', 'wireless_package', 'Tntype', 'Autopay', 'devicename',
        'devicetype', 'store_number'
    ]

    missing_fields = [param for param in required_params if is_blank(data[param])]
    if missing_fields:

        message_from_ai_layer= {
            "Previous Suspicious Activity": {
                "Summary": "This data is not provided",
                "reason": f"These fields are missing or empty: {', '.join(missing_fields)}",
                "score": INSUFFICIENT_INPUT_RESPONSE_SCORE
            }
        }

        return message_from_ai_layer

    order_date = data['order_date']
    salesperson_name = data['salesperson_name']
    cust_state = data['cust_state']
    cust_city = data['cust_city']
    customer_name = data['customer_name']
    dealer_name = data['dealer_name']
    wirless_package = data['wireless_package']
    Tntype = data['Tntype']
    Autopay = data['Autopay']
    devicename = data['devicename']
    devicetype = data['devicetype']
    store_number = parse_store_number(data)

    # Run intenso layer inference in thread pool
    message_from_ai_layer = await asyncio.to_thread(
        intenso_layer, order_date, salesperson_name, cust_state, cust_city,
        customer_name, dealer_name, wirless_package, Tntype, Autopay,
        devicename, devicetype, store_number
    )
    message_from_ai_layer = json.loads(message_from_ai_layer)
    if "error" in message_from_ai_layer:
        intenso = update_ai_layer_score(message_from_ai_layer)
    else:    
        intenso = message_from_ai_layer.get("Intenso", 0)
        intenso = update_ai_layer_score(intenso)
    
    ret_data = {
        "Previous Suspicious Activity":
            {
                "Summary":intenso["Summary"],
                "layer": "Previous Suspicious Activity",
                "reason": intenso["reason"],
                "score": f"{intenso['score']}"
            }
    }    
    return ret_data




@capture_sentry_exceptions_and_trace("energico")
async def energico_controller(data):
    required_params = [
        'order_date', 'salesperson_name', 'cust_state', 'cust_city', 'customer_name',
        'dealer_name', 'wireless_package', 'Tntype', 'Autopay', 'devicename',
        'devicetype', 'store_number'
    ]

    missing_fields = [param for param in required_params if is_blank(data[param])]
    if missing_fields:

        message_from_ai_layer= {
            "Encoder-Decoder Language": {
                "Summary": "This data is not provided",
                "reason": f"These fields are missing or empty: {', '.join(missing_fields)}",
                "score": INSUFFICIENT_INPUT_RESPONSE_SCORE
            }
        }

        return message_from_ai_layer

    order_date = data['order_date']
    salesperson_name = data['salesperson_name']
    cust_state = data['cust_state']
    cust_city = data['cust_city']
    customer_name = data['customer_name']
    dealer_name = data['dealer_name']
    wireless_package = data['wireless_package']
    Tntype = data['Tntype']
    Autopay = data['Autopay']
    devicename = data['devicename']
    devicetype = data['devicetype']
    store_number = parse_store_number(data)

    # Run energico layer inference in thread pool
    message_from_ai_layer = await asyncio.to_thread(
        energico_layer, order_date, salesperson_name, cust_state, cust_city,
        customer_name, dealer_name, wireless_package, Tntype, Autopay,
        devicename, devicetype, store_number
    )
    message_from_ai_layer = json.loads(message_from_ai_layer)

    if "error" in message_from_ai_layer:
        energico = update_ai_layer_score(message_from_ai_layer)
    else:
        energico = message_from_ai_layer.get("Energico", 0)
        energico = update_ai_layer_score(energico)
    
    # Add detail field
    energico['detail'] = 'The Energico layer employs LLMs using the transformer architecture to process text prompts and generate responses. The encoder-decoder mechanism interprets input and creates coherent, relevant text. Trained on extensive datasets, these models understand language nuances and produce accurate outputs based on the given prompt.'
    
    ret_data = {
        "Encoder-Decoder Language": {
            "Summary": energico["Summary"],
            "layer": "Encoder-Decoder Language",
            "reason": energico["reason"],
            "score": energico["score"]
        }
    }
    return ret_data

def parse_store_number(data):
    if isinstance(data['store_number'], int):
        return data['store_number']
    elif isinstance(data['store_number'], str) and data['store_number'].isdigit():
        return int(data['store_number'])
    else:
        return data['store_number']