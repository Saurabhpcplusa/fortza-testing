from typing import Dict, Any, Tuple
from sqlalchemy import text
import json
import asyncio
import threading
from db import Session
from env import SCHEMA_NAME
from services.field_analyzer import (
    analyze_field_availability,
    categorize_layers_by_field_availability,
    generate_field_summary,
    validate_critical_fields
)
from services.access_control import (
    categorize_layer_access,
    check_subscription_validity,
    check_transaction_limit,
    combine_access_and_field_restrictions,
    generate_access_summary_message
)
from services.async_layer_executor import (
    execute_layers_with_validation_async,
    calculate_weighted_score,
    generate_confidence_score
)
from services.user_service import save_to_db
from layers.ai_layer import aiSummaryV2
import sentry_sdk
from services.sentry_instrumentation import trace_operation, add_transaction_tags, trace_db_query


async def getBuildDataByToken(session, api_token: str) -> Dict[str, Any]:
    with trace_db_query("get_build_data", api_token_prefix=api_token[:8] if api_token else "unknown") as span:
        sql_to_get_build_data = text(f'''
        WITH layer_data AS (
            SELECT 
                b.id AS build_id,
                b.build_name, 
                b.app_user_id AS user_id, 
                b.attached_json_string AS attached_json, 
                b.token, 
                json_agg(
                    json_build_object(
                        'layer_id', bl.layer_id,
                        'weight', bl.weight,
                        'is_fatal_active', bl.is_fatal_active,
                        'layer_value', CONCAT(fl.layer_value, '_controller'),
                        'layer_name', fl.layer_name
                    )
                ) AS layers
            FROM {SCHEMA_NAME}.builds b
            INNER JOIN {SCHEMA_NAME}.build_layers bl ON b.id = bl.build_id
            INNER JOIN {SCHEMA_NAME}.fortza_layers fl ON fl.id = bl.layer_id 
            WHERE b.token = :token
            GROUP BY b.id, b.build_name, b.app_user_id, b.attached_json_string, b.token
        ),
        transaction_count AS (
            SELECT 
                COUNT(ap.id) AS transaction_count
            FROM layer_data ld
            JOIN {SCHEMA_NAME}.api_tracking ap ON ap.app_user_id = ld.user_id
            WHERE ap.generated_at >= date_trunc('month', current_timestamp)
                AND ap.generated_at < date_trunc('month', current_timestamp) + interval '1 month'
        )
        SELECT 
            ld.build_id,
            ld.build_name,
            ld.user_id,
            ld.token,
            ld.layers,
            p.allowedtransactions,
            usv.layer_metadata,
            usv.enddate,
            usv.isactive,
            COALESCE(tc.transaction_count, 0) AS transaction_count
        FROM layer_data ld
        LEFT JOIN {SCHEMA_NAME}.user_subscription_view usv ON usv.user_id = ld.user_id
        LEFT JOIN {SCHEMA_NAME}.plans p ON p.planid = usv.planid
        LEFT JOIN transaction_count tc ON true
    ''')
    
        result = await asyncio.to_thread(
            lambda: session.execute(sql_to_get_build_data, {'token': api_token}).first()
        )

        if not result:
            if span:
                span.set_tag("found", False)
            return None

        column_names = ["build_id", "build_name", "user_id", "token", "layers",
                        "allowedtransactions", "layer_metadata", "enddate", "isactive", "transaction_count"]
        result_dict = dict(zip(column_names, result))

        if span:
            span.set_tag("found", True)
            span.set_tag("build_id", result_dict["build_id"])
            span.set_tag("user_id", result_dict["user_id"])
            span.set_tag("layer_count", len(result_dict["layers"]))

        return result_dict


async def executeBuildFlexible(api_token: str, data: Dict[str, Any], mode: str = "flexible") -> Tuple[Any, int]:

    session = Session()

    try:
        input_string = data.get("input_string", {})

        # Add transaction metadata
        add_transaction_tags({
            "api_token_prefix": api_token[:8] if api_token else "unknown",
            "mode": mode
        })

        # Step 1: Analyze field availability
        with trace_operation("service.field_analysis.analyze", "function") as span:
            field_analysis = analyze_field_availability(input_string)
            field_summary = generate_field_summary(field_analysis)

            if span:
                span.set_tag("available_fields_count", len(field_analysis.get('available_fields', [])))
                span.set_tag("missing_fields_count", len(field_analysis.get('missing_fields', [])))
                span.set_tag("empty_fields_count", len(field_analysis.get('empty_fields', [])))

        with trace_operation("service.field_analysis.validate_critical", "function") as span:
            critical_check = validate_critical_fields(field_analysis)

            if span:
                span.set_tag("has_critical_fields", critical_check['has_critical_fields'])

            if not critical_check['has_critical_fields']:
                add_transaction_tags({"error_type": "missing_critical_fields"})
                return {
                    "error": "Missing critical fields",
                    "message": critical_check['message'],
                    "missing_fields": critical_check['missing_critical'],
                    "field_analysis": field_analysis
                }, 400
        
        # Step 2: Get build data and validate token (already instrumented in getBuildDataByToken)
        build_data = await getBuildDataByToken(session, api_token)

        if not build_data:
            add_transaction_tags({"error_type": "invalid_token"})
            return {"error": "Invalid API token"}, 401

        # Add build metadata to transaction
        add_transaction_tags({
            "build_id": build_data["build_id"],
            "user_id": build_data["user_id"]
        })

        # Step 3: Check subscription validity
        with trace_operation("service.access_control.check_subscription", "function") as span:
            subscription_data = {
                "isactive": build_data["isactive"],
                "enddate": build_data["enddate"]
            }
            subscription_validity = check_subscription_validity(subscription_data)

            if span:
                span.set_tag("is_valid", subscription_validity['is_valid'])
                span.set_tag("is_active", build_data["isactive"])

            if not subscription_validity['is_valid']:
                add_transaction_tags({"error_type": "subscription_inactive"})
                return {
                    "error": "Subscription not active",
                    "message": subscription_validity['message'],
                    "reason": subscription_validity['reason'],
                    "end_date": subscription_validity['end_date']
                }, 403
        
        # Step 4: Check plan exists and transaction limit
        with trace_operation("service.access_control.check_transaction_limit", "function") as span:
            if not build_data["allowedtransactions"]:
                add_transaction_tags({"error_type": "plan_not_found"})
                return {"error": "Plan not found"}, 400

            transaction_count = build_data.get("transaction_count", 0)
            transaction_limit = check_transaction_limit(transaction_count, build_data["allowedtransactions"])

            if span:
                span.set_tag("current_count", transaction_count)
                span.set_tag("allowed_limit", build_data["allowedtransactions"])
                span.set_tag("has_capacity", transaction_limit['has_capacity'])

            if not transaction_limit['has_capacity']:
                add_transaction_tags({"error_type": "transaction_limit_reached"})
                return {
                    "error": "Transaction limit reached",
                    "message": transaction_limit['message'],
                    "current": transaction_limit['current'],
                    "allowed": transaction_limit['allowed']
                }, 403

        # Step 5-7: Layer categorization
        with trace_operation("service.access_control.categorize_layers", "function") as span:
            # Step 5: Categorize layers by access
            access_categorization = categorize_layer_access(
                build_data["layers"],
                build_data["layer_metadata"]
            )

            # Step 6: Categorize accessible layers by field availability
            field_categorization = categorize_layers_by_field_availability(
                access_categorization['accessible'],
                field_analysis
            )

            # Step 7: Combine restrictions to get final executable layers
            final_categorization = combine_access_and_field_restrictions(
                access_categorization,
                field_categorization
            )

            executable_layers = final_categorization['executable']
            blocked_layers = final_categorization['blocked']

            if span:
                span.set_tag("total_layers", len(build_data["layers"]))
                span.set_tag("executable_layers", len(executable_layers))
                span.set_tag("blocked_layers", len(blocked_layers))

        # Add layer metrics to transaction
        add_transaction_tags({
            "total_layers": len(build_data["layers"]),
            "executable_layers": len(executable_layers),
            "blocked_layers": len(blocked_layers)
        })
        
        # Step 8: Execute layers (proceed even if all layers are blocked)
        # Note: Layer execution is instrumented in async_layer_executor.py
        execution_result = await execute_layers_with_validation_async(
            executable_layers,
            blocked_layers,
            input_string
        )

        successful_layers = execution_result['successful_layers']
        updated_layers = execution_result['updated_layers']

        # Step 9: Calculate scores
        with trace_operation("service.layer_execution.calculate_score", "function") as span:
            total_score, reasons, summaries = calculate_weighted_score(updated_layers)

            if span:
                span.set_tag("total_score", total_score)
                span.set_data("reasons", str(reasons)[:200])  # Truncate for performance

        # Step 10: Generate AI analysis (from all layers - successful + blocked)
        # Note: AI summary generation is instrumented in ai_layer.py
        all_layers_for_summary = execution_result['all_layers']
        ai_result = aiSummaryV2(all_layers_for_summary, total_score)

        # Step 11: Generate confidence score
        with trace_operation("service.layer_execution.generate_confidence", "function") as span:
            confidence = generate_confidence_score(execution_result['summary'])

            if span:
                span.set_tag("confidence_level", confidence.get('confidence_level', 'unknown'))
                span.set_tag("confidence_percentage", confidence.get('confidence_percentage', 0))

        # Add final metrics to transaction
        risk_level = "high" if total_score > 0.75 else "medium" if total_score >= 0.25 else "low"
        add_transaction_tags({
            "total_score": total_score,
            "risk_level": risk_level
        })
        
        # Step 13: Prepare special layer handling (maintain compatibility)
        if 'Zip Code Proximity' in successful_layers:
            successful_layers['Zip Code Proximity']['layer'] = 'Zip Code Proximity'
        
        if 'Name Recognition' in successful_layers:
            successful_layers['Name Recognition']['layer'] = 'Name Recognition'
        
        if 'Email Recognition' in successful_layers:
            successful_layers['Email Recognition']['layer'] = 'Email Recognition'
        
        # Step 14: Build response
        failed_count = execution_result['summary']['failed']
        response_status = "complete_success" if failed_count == 0 else "partial_success"
        
        response = {
            "status": response_status,
            "total_score": total_score,
            "result": ai_result,
            "confidence": confidence,
            "summary": {
                "total_layers": execution_result['summary']['total_layers'],
                "successful": execution_result['summary']['successful'],
                "blocked": execution_result['summary']['blocked'],
                "failed": execution_result['summary']['failed'],
                "errors": execution_result['summary']['errors']
            },
            "results": successful_layers,
            "field_analysis": {
                "summary": field_summary,
                "available_fields": field_analysis['available_fields'],
                "missing_fields": field_analysis['missing_fields'],
                "empty_fields": field_analysis['empty_fields'],
                "invalid_fields": field_analysis['invalid_fields']
            },
            "access_summary": generate_access_summary_message(
                access_categorization,
                subscription_validity,
                transaction_limit
            )
        }
        # Step 12: Save to database (async)
        with trace_operation("db.async.save_start", "db.query") as span:
            attached_json_string = json.dumps(input_string, separators=(',', ':'))  # Compact JSON
            result_generated_string = json.dumps(response, separators=(',', ':'))  # Compact JSON

            save_thread = threading.Thread(
                target=save_to_db,
                args=(
                    int(build_data["build_id"]),
                    int(build_data["user_id"]),
                    attached_json_string,
                    result_generated_string,
                    total_score,
                    input_string.get('devicename', 'unknown')
                )
            )
            save_thread.start()

            if span:
                span.set_tag("save_mode", "async")
                span.set_tag("device", input_string.get('devicename', 'unknown'))

        return response, 200
    except Exception:
        raise
    finally:
        session.close()