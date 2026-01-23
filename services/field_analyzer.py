
from typing import Dict, List, Any
import sentry_sdk

FIELD_DEFINITIONS = {
    "customer_name": {"type": str, "required_for_any_layer": False},
    "email": {"type": str, "required_for_any_layer": False},
    "zip_code": {"type": str, "required_for_any_layer": False},
    "order_date": {"type": str, "required_for_any_layer": False},
    "salesperson_name": {"type": str, "required_for_any_layer": False},
    "cust_street": {"type": str, "required_for_any_layer": False},
    "cust_state": {"type": str, "required_for_any_layer": False},
    "cust_city": {"type": str, "required_for_any_layer": False},
    "dealer_name": {"type": str, "required_for_any_layer": False},
    "wireless_package": {"type": str, "required_for_any_layer": False},
    "Tntype": {"type": str, "required_for_any_layer": False, "allowed_values": ["new", "port", "upgrade"]},
    "Autopay": {"type": str, "required_for_any_layer": False},
    "devicename": {"type": str, "required_for_any_layer": False},
    "devicetype": {"type": str, "required_for_any_layer": False},
    "store_number": {"type": int, "required_for_any_layer": False},
    "gender": {"type": str, "required_for_any_layer": False},
    "ipAddress": {"type": str, "required_for_any_layer": False}
}


LAYER_FIELD_REQUIREMENTS = {
    "permanent_memory_user_details_controller": {
        "required": ["customer_name", "email"],
        "optional": []
    },
    "gilbert_layer_controller": {
        "required": ["email", "customer_name"],
        "optional": []
    },
    "ip_address_controller": {
        "required": ["ipAddress"],
        "optional": []
    },
    "anomaly_layer_controller": {
        "required": ["customer_name", "order_date", "salesperson_name", "cust_state", 
                     "cust_city", "dealer_name", "wireless_package", "Tntype", "Autopay",
                     "email", "zip_code", "devicename", "devicetype", "store_number", "gender"],
        "optional": []
    },
    "permanent_memory_geolocation_controller": {
        "required": ["cust_street", "cust_state", "cust_city", "zip_code"],
        "optional": []
    },
    "google_address_validation_controller": {
        "required": ["cust_street", "cust_state", "cust_city", "zip_code"],
        "optional": []
    },
    "smarty_address_validation_controller": {
        "required": ["cust_street", "cust_state", "cust_city", "zip_code"],
        "optional": []
    },
    "word_cloud_name_verification_controller": {
        "required": ["customer_name"],
        "optional": []
    },
    "word_cloud_email_verification_controller": {
        "required": ["email"],
        "optional": []
    },
    "geolocation_hotspot_layer_controller": {
        "required": ["zip_code"],
        "optional": []
    },
    "ai_layer_controller": {
        "required": ["order_date", "salesperson_name", "cust_state", "cust_city", 
                     "customer_name", "dealer_name", "wireless_package", "Tntype", 
                     "Autopay", "devicename", "devicetype", "store_number"],
        "optional": []
    },
    "fbi_layer_controller": {
        "required": ["customer_name", "gender"],
        "optional": []
    },
    "intenso_controller": {
        "required": ["order_date", "salesperson_name", "cust_state", "cust_city", 
                     "customer_name", "dealer_name", "wireless_package", "Tntype", 
                     "Autopay", "devicename", "devicetype", "store_number"],
        "optional": []
    },
    "energico_controller": {
        "required": ["order_date", "salesperson_name", "cust_state", "cust_city", 
                     "customer_name", "dealer_name", "wireless_package", "Tntype", 
                     "Autopay", "devicename", "devicetype", "store_number"],
        "optional": []
    },
    "ai_prompt_layer_controller": {
        "required": ["customer_name", "email", "cust_street", "cust_city", "zip_code", "gender"],
        "optional": []
    }
}


def analyze_field_availability(data: Dict[str, Any]) -> Dict[str, Any]:
    available_fields = []
    missing_fields = []
    invalid_fields = []
    empty_fields = []
    type_mismatches = []
    
    for field_name, field_def in FIELD_DEFINITIONS.items():
        # Check if field exists in data
        if field_name not in data:
            missing_fields.append(field_name)
            continue
        
        field_value = data[field_name]
        expected_type = field_def["type"]
        
        # Check type
        if not isinstance(field_value, expected_type):
            type_mismatches.append({
                "field": field_name,
                "expected": expected_type.__name__,
                "got": type(field_value).__name__,
                "value": field_value
            })
            continue
        
        # Check if string fields are empty
        if expected_type == str:
            if field_value is None or not field_value.strip():
                empty_fields.append(field_name)
                continue
        
        # Check allowed values if specified
        if "allowed_values" in field_def:
            if field_value.lower() not in field_def["allowed_values"]:
                invalid_fields.append({
                    "field": field_name,
                    "reason": f"Invalid value. Allowed: {', '.join(field_def['allowed_values'])}",
                    "value": field_value
                })
                continue
        
        # Field is valid and available
        available_fields.append(field_name)
    
    return {
        "available_fields": available_fields,
        "missing_fields": missing_fields,
        "invalid_fields": invalid_fields,
        "empty_fields": empty_fields,
        "type_mismatches": type_mismatches
    }


def get_layer_field_requirements(layer_value: str) -> Dict[str, List[str]]:
    return LAYER_FIELD_REQUIREMENTS.get(layer_value, {"required": [], "optional": []})


def check_layer_field_compatibility(layer_value: str, field_analysis: Dict[str, Any]) -> Dict[str, Any]:
    requirements = get_layer_field_requirements(layer_value)
    available_set = set(field_analysis["available_fields"])
    empty_set = set(field_analysis["empty_fields"])
    missing_set = set(field_analysis["missing_fields"])
    invalid_list = field_analysis["invalid_fields"]  # List of dicts with 'field', 'reason', 'value'
    
    required_fields = set(requirements["required"])
    optional_fields = set(requirements["optional"])
    
    # Separate truly missing fields from empty fields
    missing_required = list(required_fields & missing_set)
    empty_required = list(required_fields & empty_set)
    available_optional = list(optional_fields & available_set)
    
    # Check for invalid required fields
    invalid_field_names = {item["field"] for item in invalid_list}
    invalid_required = [item for item in invalid_list if item["field"] in required_fields]
    
    # Can only execute if no missing, empty, OR invalid required fields
    can_execute = len(missing_required) == 0 and len(empty_required) == 0 and len(invalid_required) == 0
    
    return {
        "can_execute": can_execute,
        "missing_required": missing_required,
        "empty_required": empty_required,
        "invalid_required": invalid_required,
        "has_all_required": can_execute,
        "available_optional": available_optional,
        "required_fields": list(required_fields),
        "optional_fields": list(optional_fields)
    }


def categorize_layers_by_field_availability(layers: List[Dict], field_analysis: Dict[str, Any]) -> Dict[str, Any]:
    executable = []
    insufficient_data = []
    
    for layer in layers:
        layer_value = layer.get("layer_value")
        if not layer_value:
            continue
        
        compatibility = check_layer_field_compatibility(layer_value, field_analysis)
        
        if compatibility["can_execute"]:
            executable.append(layer)
        else:
            missing = compatibility["missing_required"]
            empty = compatibility["empty_required"]
            invalid = compatibility["invalid_required"]
            
            # Collect all problematic field names
            all_problematic = missing + empty + [item["field"] for item in invalid]
            
            reason_parts = []
            if missing:
                reason_parts.append(f"Missing required fields: {', '.join(missing)}")
            if empty:
                reason_parts.append(f"Empty required fields: {', '.join(empty)}")
            if invalid:
                invalid_details = [f"{item['field']} ({item['reason']})" for item in invalid]
                reason_parts.append(f"Invalid required fields: {', '.join(invalid_details)}")
            
            insufficient_data.append({
                "layer": layer,
                "missing_fields": all_problematic,
                "invalid_fields": invalid,
                "reason": "; ".join(reason_parts) if reason_parts else "Insufficient data"
            })
    
    return {
        "executable": executable,
        "insufficient_data": insufficient_data
    }


def generate_field_summary(field_analysis: Dict[str, Any]) -> str:
    total_fields = len(FIELD_DEFINITIONS)
    available = len(field_analysis["available_fields"])
    missing = len(field_analysis["missing_fields"])
    invalid = len(field_analysis["invalid_fields"])
    empty = len(field_analysis["empty_fields"])
    type_errors = len(field_analysis["type_mismatches"])
    
    summary_parts = [
        f"Field Analysis: {available}/{total_fields} fields available"
    ]
    
    if missing > 0:
        summary_parts.append(f"{missing} missing")
    if empty > 0:
        summary_parts.append(f"{empty} empty")
    if invalid > 0:
        summary_parts.append(f"{invalid} invalid")
    if type_errors > 0:
        summary_parts.append(f"{type_errors} type mismatches")
    
    return ", ".join(summary_parts)


def validate_critical_fields(field_analysis: Dict[str, Any]) -> Dict[str, Any]:
    critical_fields = [
        field for field, definition in FIELD_DEFINITIONS.items()
        if definition.get("required_for_any_layer", False)
    ]
    
    available_set = set(field_analysis["available_fields"])
    missing_critical = [f for f in critical_fields if f not in available_set]
    
    has_critical = len(missing_critical) == 0
    
    message = "All critical fields present" if has_critical else \
            f"Missing critical fields: {', '.join(missing_critical)}"
    
    return {
        "has_critical_fields": has_critical,
        "missing_critical": missing_critical,
        "message": message
    }