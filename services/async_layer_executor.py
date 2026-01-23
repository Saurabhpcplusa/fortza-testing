"""
Production-grade async layer executor with proper concurrency handling.
Uses asyncio.gather for true concurrent execution of async controllers.
"""
from typing import Dict, List, Any, Tuple
import json
import asyncio
import sentry_sdk
from sentry_sdk import Hub
from env import INSUFFICIENT_INPUT_RESPONSE_SCORE, LAYER_EXECUTION_TIMEOUT, ENABLE_LAYER_CACHE
from services.sentry_instrumentation import trace_operation
from services.layer_cache import layer_cache


async def execute_single_layer_async(layer: Dict[str, Any], input_data: Dict[str, Any]) -> Tuple[Dict[str, Any], Dict[str, Any]]:
    """Execute a single layer asynchronously with timeout and error handling."""
    from controllers import fortressController
    from services.user_service import getDataFromPromptLayer

    layer_name = layer.get('layer_name', 'unknown')
    layer_value = layer.get("layer_value", "unknown")

    with trace_operation(
        f"service.layer_execution.layer.{layer_name}",
        "layer.execute",
        layer_name=layer_name,
        layer_id=layer.get("layer_id"),
        layer_value=layer_value
    ) as span:
        try:
            # Check cache first (skip for AI prompt layer as it may have dynamic responses)
            if ENABLE_LAYER_CACHE and layer_value != 'ai_prompt_layer_controller':
                cached_result = layer_cache.get(layer_value, input_data)
                if cached_result is not None:
                    layer_data = cached_result
                    layer_result = list(layer_data.values())[0]
                    layer['score'] = layer_result.get('score', 0)
                    layer['reason'] = layer_result.get('reason', '')
                    layer['summary'] = layer_result.get('Summary', layer_result.get('summary', ''))
                    if span:
                        span.set_tag("cache_hit", True)
                        span.set_tag("score", layer['score'])
                        span.set_tag("execution_status", "cached")
                    return layer, layer_data

            # Handle AI prompt layer separately
            if layer_value == 'ai_prompt_layer_controller':
                # Run in thread pool since it's synchronous
                prompt_layer_data = await asyncio.to_thread(getDataFromPromptLayer, input_data)
                layer['score'] = prompt_layer_data['score']
                layer['reason'] = prompt_layer_data['reason']
                layer_data = {'Identity Signal': prompt_layer_data}
            else:
                # Call the appropriate controller
                controller = getattr(fortressController, layer_value)
                
                # Call the controller first
                layer_data = controller(input_data)
                
                # Check if result is a coroutine (handles decorated async functions)
                if asyncio.iscoroutine(layer_data):
                    # Await the coroutine with timeout
                    layer_data = await asyncio.wait_for(
                        layer_data,
                        timeout=LAYER_EXECUTION_TIMEOUT
                    )

                # Parse if string
                if isinstance(layer_data, str):
                    layer_data = json.loads(layer_data)

                # Extract result
                layer_result = list(layer_data.values())[0]
                layer['score'] = layer_result.get('score', 0)
                layer['reason'] = layer_result.get('reason', '')
                layer['summary'] = layer_result.get('Summary', layer_result.get('summary', ''))

            # Cache the result for future requests
            if ENABLE_LAYER_CACHE and layer_value != 'ai_prompt_layer_controller':
                layer_cache.set(layer_value, input_data, layer_data)

            if span:
                span.set_tag("cache_hit", False)
                span.set_tag("score", layer['score'])
                span.set_tag("execution_status", "success")
                span.set_data("reason", str(layer.get('reason', ''))[:200])

            return layer, layer_data

        except asyncio.TimeoutError:
            layer['score'] = 0
            layer['reason'] = 'Layer execution timed out'
            layer['summary'] = 'Layer execution exceeded configured timeout'
            layer_data = {
                layer_name: {
                    'score': layer['score'],
                    'reason': layer['reason'],
                    'Summary': layer['summary'],
                    'error': True
                }
            }
            if span:
                span.set_tag('execution_status', 'timeout')
                span.set_tag('error', True)
            return layer, layer_data

        except Exception as e:
            # Log the actual error for debugging
            import traceback
            print(f"[LAYER ERROR] {layer_name} ({layer_value}): {str(e)}")
            traceback.print_exc()
            
            if span:
                span.set_tag("execution_status", "failed")
                span.set_tag("error", True)
                span.set_data("error_message", str(e))

            from env import SENTRY_DSN
            if SENTRY_DSN:
                sentry_sdk.capture_exception(e)

            layer['score'] = 0
            layer['reason'] = "Internal processing error"
            layer['summary'] = "Unable to process this layer due to a technical issue"

            layer_data = {
                layer_name: {
                    'score': 0,
                    'reason': "Internal processing error",
                    'Summary': "Unable to process this layer due to a technical issue",
                    'error': True
                }
            }
            return layer, layer_data


async def execute_layers_async(layers: List[Dict[str, Any]], input_data: Dict[str, Any]) -> Tuple[List[Dict], Dict[str, Any]]:
    """Execute multiple layers concurrently using asyncio.gather."""
    with trace_operation(
        "service.layer_execution.async_execute",
        "function",
        layer_count=len(layers)
    ) as parent_span:
        if parent_span:
            parent_span.set_tag("execution_mode", "async_concurrent")

        # Execute all layers concurrently
        tasks = [execute_single_layer_async(layer, input_data) for layer in layers]
        results = await asyncio.gather(*tasks, return_exceptions=True)

        updated_layers = []
        final_results = {}

        for result in results:
            if isinstance(result, Exception):
                # Handle exceptions from gather
                from env import SENTRY_DSN
                if SENTRY_DSN:
                    sentry_sdk.capture_exception(result)
                continue

            updated_layer, layer_data = result
            updated_layers.append(updated_layer)

            # Add to final results
            key = list(layer_data.keys())[0]
            final_results[key] = layer_data[key]

        if parent_span:
            parent_span.set_tag("successful_layers", len(updated_layers))

        return updated_layers, final_results


async def execute_layers_with_validation_async(
    executable_layers: List[Dict[str, Any]],
    blocked_layers: List[Dict[str, Any]],
    input_data: Dict[str, Any]
) -> Dict[str, Any]:
    """Execute layers with validation using async concurrency."""
    successful_layers = {}
    execution_errors = []
    updated_layers = []
    blocked_updated_layers = []
    
    if executable_layers:
        updated_layers, successful_layers = await execute_layers_async(executable_layers, input_data)
        
        # Check for execution errors
        for layer_name, layer_result in successful_layers.items():
            if layer_result.get('error', False):
                execution_errors.append({
                    "layer_name": layer_name,
                    "layer_id": next((l['layer_id'] for l in updated_layers if l.get('layer_name') == layer_name), None),
                    "error": layer_result.get('reason', 'Unknown error'),
                    "message": layer_result.get('Summary', 'Layer execution failed')
                })
    
    # Format blocked layers for response AND create placeholder results
    failed_layers = []
    for blocked in blocked_layers:
        layer_info = blocked['layer']
        layer_name = layer_info.get('layer_name', 'Unknown')
        
        # Determine the reason message
        reason_type = blocked['reason']
        if reason_type == 'no_access':
            reason_message = f"User does not have access to this layer"
        elif reason_type == 'insufficient_data':
            # Check if there are invalid fields
            invalid_fields = blocked.get('invalid_fields', [])
            missing_fields = blocked.get('missing_fields', [])
            
            reason_parts = []
            
            # Handle invalid fields with detailed messages
            if invalid_fields:
                for invalid in invalid_fields:
                    field_name = invalid['field']
                    invalid_value = invalid['value']
                    # Extract allowed values from reason like "Invalid value. Allowed: new, port, upgrade"
                    if 'Allowed:' in invalid['reason']:
                        allowed = invalid['reason'].split('Allowed:')[1].strip()
                        reason_parts.append(f"Field '{field_name}' has invalid value '{invalid_value}'. Accepted values are: {allowed}")
                    else:
                        reason_parts.append(f"Field '{field_name}' has invalid value '{invalid_value}'")
            
            # Handle missing/empty fields (exclude invalid field names from this list)
            if missing_fields:
                invalid_field_names = {item['field'] for item in invalid_fields}
                actual_missing = [f for f in missing_fields if f not in invalid_field_names]
                if actual_missing:
                    reason_parts.append(f"These fields are missing or empty: {', '.join(actual_missing)}")
            
            reason_message = "; ".join(reason_parts) if reason_parts else "Insufficient data"
            
        elif reason_type == 'both':
            missing_fields = blocked.get('missing_fields', [])
            reason_message = f"User does not have access to this layer and these fields are missing or empty: {', '.join(missing_fields)}"
        else:
            reason_message = blocked['message']
        
        failed_layers.append({
            "layer_name": layer_name,
            "layer_id": layer_info.get('layer_id'),
            "reason": blocked['reason'],
            "message": blocked['message'],
            "missing_fields": blocked.get('missing_fields', []),
            "access_issue": blocked.get('access_issue'),
            "field_issue": blocked.get('field_issue')
        })
        
        # Create placeholder result for blocked layer with score INSUFFICIENT_INPUT_RESPONSE_SCORE
        successful_layers[layer_name] = {
            'score': INSUFFICIENT_INPUT_RESPONSE_SCORE,
            'reason': reason_message,
            'Summary': 'The layer did not produce an output',
            'blocked': True
        }
        
        # Add to blocked_updated_layers (separate from executed layers)
        blocked_updated_layers.append({
            'layer_id': layer_info.get('layer_id'),
            'layer_name': layer_name,
            'layer_value': layer_info.get('layer_value'),
            'weight': layer_info.get('weight', 0),
            'is_fatal_active': layer_info.get('is_fatal_active', '0'),
            'score': INSUFFICIENT_INPUT_RESPONSE_SCORE,
            'reason': reason_message,
            'summary': 'The layer did not produce an output',
            'blocked': True
        })
    
    total_layers = len(executable_layers) + len(blocked_layers)
    # Count only actually executed layers (not blocked ones) as successful
    actually_executed = len(executable_layers) - len(execution_errors)
    
    return {
        "successful_layers": successful_layers,
        "failed_layers": failed_layers,
        "execution_errors": execution_errors,
        "updated_layers": updated_layers,
        "blocked_updated_layers": blocked_updated_layers,
        "all_layers": updated_layers + blocked_updated_layers,
        "summary": {
            "total_layers": total_layers,
            "successful": actually_executed,
            "blocked": len(blocked_layers),
            "failed": len(failed_layers),
            "errors": len(execution_errors)
        }
    }


def calculate_weighted_score(updated_layers: List[Dict[str, Any]]) -> Tuple[float, str, str]:
    """Calculate weighted score from executed layers."""
    total_score = 0.00
    reasons = ''
    summaries = ''
    
    # Normalize weights of executed layers to sum to 100
    total_weight = sum(float(l.get('weight', 0)) for l in updated_layers if l.get('weight') not in (None, ''))
    
    if total_weight > 0 and total_weight != 100:
        normalization_factor = 100 / total_weight
    else:
        normalization_factor = 1.0
    
    for layer in updated_layers:
        score = float(layer.get('score', 0))
        reason = layer.get('reason', '')
        summary = layer.get('summary', '')
        weight = float(layer.get('weight', 0)) if layer.get('weight') not in (None, '') else None
        is_fatal = layer.get('is_fatal_active') == '1'
        
        # Apply normalization factor to weight
        normalized_weight = weight * normalization_factor if weight else None
        
        if is_fatal:
            # Fatal layer logic
            if score > 0.74:
                total_score = score
                reasons = reason
                summaries = summary
                break  # Fatal layer triggered, stop processing
            else:
                reasons += reason
                summaries += summary
        else:
            # Non-fatal layer
            reasons += reason
            summaries += summary
            if normalized_weight:
                contribution = normalized_weight * score / 100
                total_score += contribution
    
    return round(total_score, 2), reasons, summaries


def generate_confidence_score(summary: Dict[str, Any]) -> Dict[str, Any]:
    """Generate confidence score based on layer execution summary."""
    total = summary['total_layers']
    successful = summary['successful']
    
    if total == 0:
        coverage = 0
    else:
        coverage = successful / total
    
    confidence_percentage = coverage * 100
    
    if coverage >= 0.8:
        confidence_level = "high"
        message = f"High confidence: {successful}/{total} layers executed successfully"
    elif coverage >= 0.5:
        confidence_level = "medium"
        message = f"Medium confidence: {successful}/{total} layers executed successfully"
    else:
        confidence_level = "low"
        message = f"Low confidence: Only {successful}/{total} layers executed successfully"
    
    return {
        "confidence_level": confidence_level,
        "confidence_percentage": round(confidence_percentage, 1),
        "coverage": round(coverage, 2),
        "message": message
    }
