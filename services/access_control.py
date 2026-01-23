
from typing import Dict, List, Any
from datetime import datetime
import sentry_sdk


def categorize_layer_access(build_layers: List[Dict], user_layer_metadata: List[Dict]) -> Dict[str, Any]:
    accessible = []
    restricted = []
    
    # Create a set of layer IDs user has access to
    if user_layer_metadata:
        metadata_ids = {meta['layer_id'] for meta in user_layer_metadata}
    else:
        metadata_ids = set()
    
    for layer in build_layers:
        layer_id = layer.get('layer_id')
        layer_name = layer.get('layer_name', 'Unknown Layer')
        
        if layer_id in metadata_ids:
            accessible.append(layer)
        else:
            restricted.append({
                "layer_id": layer_id,
                "layer_name": layer_name,
                "layer_value": layer.get('layer_value'),
                "reason": "not_in_subscription",
                "message": f"{layer_name} is not included in your subscription plan. Upgrade to access this layer."
            })
    
    return {
        "accessible": accessible,
        "restricted": restricted,
        "summary": {
            "total": len(build_layers),
            "accessible": len(accessible),
            "restricted": len(restricted)
        }
    }


def check_subscription_validity(subscription_data: Dict[str, Any]) -> Dict[str, Any]:
    if not subscription_data:
        return {
            "is_valid": False,
            "reason": "no_subscription",
            "message": "No active subscription found",
            "end_date": None,
            "days_remaining": 0
        }
    
    is_active = subscription_data.get("isactive", False)
    end_date = subscription_data.get("enddate")
    
    if not is_active:
        return {
            "is_valid": False,
            "reason": "inactive",
            "message": "Subscription is not active",
            "end_date": str(end_date) if end_date else None,
            "days_remaining": 0
        }
    
    if end_date:
        today = datetime.now().date()
        if end_date < today:
            return {
                "is_valid": False,
                "reason": "expired",
                "message": f"Subscription expired on {end_date}",
                "end_date": str(end_date),
                "days_remaining": 0
            }
        
        days_remaining = (end_date - today).days
        return {
            "is_valid": True,
            "reason": "active",
            "message": "Subscription is active",
            "end_date": str(end_date),
            "days_remaining": days_remaining
        }
    
    # No end date but active - assume valid
    return {
        "is_valid": True,
        "reason": "active",
        "message": "Subscription is active",
        "end_date": None,
        "days_remaining": None
    }


def check_transaction_limit(current_count: int, allowed_count: int) -> Dict[str, Any]:
    remaining = allowed_count - current_count
    percentage_used = (current_count / allowed_count * 100) if allowed_count > 0 else 100
    has_capacity = current_count < allowed_count
    
    if has_capacity:
        message = f"{remaining} transactions remaining ({percentage_used:.1f}% used)"
    else:
        message = f"Transaction limit reached ({current_count}/{allowed_count})"
    
    return {
        "has_capacity": has_capacity,
        "current": current_count,
        "allowed": allowed_count,
        "remaining": remaining,
        "percentage_used": round(percentage_used, 1),
        "message": message
    }


def combine_access_and_field_restrictions(
    access_categorization: Dict[str, Any],
    field_categorization: Dict[str, Any]
) -> Dict[str, Any]:
    # Get executable layers (has sufficient fields)
    executable_by_fields = {layer['layer_id']: layer for layer in field_categorization['executable']}
    
    # Final executable: has access AND sufficient fields
    executable = []
    blocked = []
    
    # Process accessible layers
    for layer in access_categorization['accessible']:
        layer_id = layer['layer_id']
        
        if layer_id in executable_by_fields:
            # Has access and sufficient fields
            executable.append(layer)
        else:
            # Has access but insufficient fields
            field_issue = next(
                (item for item in field_categorization['insufficient_data'] 
                if item['layer']['layer_id'] == layer_id),
                None
            )
            
            blocked.append({
                "layer": layer,
                "reason": "insufficient_data",
                "access_issue": None,
                "field_issue": field_issue['reason'] if field_issue else "Unknown field issue",
                "missing_fields": field_issue['missing_fields'] if field_issue else [],
                "invalid_fields": field_issue.get('invalid_fields', []) if field_issue else [],
                "message": f"{layer['layer_name']}: {field_issue['reason']}" if field_issue else f"{layer['layer_name']}: Insufficient data"
            })
    
    # Process restricted layers (no access)
    for restricted_layer in access_categorization['restricted']:
        layer_id = restricted_layer['layer_id']
        
        # Check if it also has field issues
        field_issue = next(
            (item for item in field_categorization['insufficient_data'] 
            if item['layer']['layer_id'] == layer_id),
            None
        )
        
        if field_issue:
            # No access AND insufficient fields
            blocked.append({
                "layer": restricted_layer,
                "reason": "both",
                "access_issue": restricted_layer['message'],
                "field_issue": field_issue['reason'],
                "missing_fields": field_issue['missing_fields'],
                "invalid_fields": field_issue.get('invalid_fields', []),
                "message": f"{restricted_layer['layer_name']}: No subscription access and missing fields ({', '.join(field_issue['missing_fields'])})"
            })
        else:
            # No access but would have sufficient fields
            blocked.append({
                "layer": restricted_layer,
                "reason": "no_access",
                "access_issue": restricted_layer['message'],
                "field_issue": None,
                "missing_fields": [],
                "invalid_fields": [],
                "message": restricted_layer['message']
            })
    
    return {
        "executable": executable,
        "blocked": blocked,
        "summary": {
            "total": len(access_categorization['accessible']) + len(access_categorization['restricted']),
            "executable": len(executable),
            "blocked": len(blocked),
            "blocked_by_access": len([b for b in blocked if b['reason'] in ['no_access', 'both']]),
            "blocked_by_fields": len([b for b in blocked if b['reason'] in ['insufficient_data', 'both']])
        }
    }


def generate_access_summary_message(
    access_categorization: Dict[str, Any],
    subscription_validity: Dict[str, Any],
    transaction_limit: Dict[str, Any]
) -> str:
    parts = []
    
    # Subscription status
    if subscription_validity['is_valid']:
        if subscription_validity['days_remaining']:
            parts.append(f"Subscription active ({subscription_validity['days_remaining']} days remaining)")
        else:
            parts.append("Subscription active")
    else:
        parts.append(f"Subscription {subscription_validity['reason']}")
    
    # Layer access
    summary = access_categorization['summary']
    parts.append(f"{summary['accessible']}/{summary['total']} layers accessible")
    
    # Transaction limit
    if transaction_limit['has_capacity']:
        parts.append(f"{transaction_limit['remaining']} transactions remaining")
    else:
        parts.append("Transaction limit reached")
    
    return " | ".join(parts)