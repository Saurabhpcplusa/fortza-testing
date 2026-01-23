from functools import wraps
from contextlib import contextmanager
from typing import Dict, Any, Optional
import sentry_sdk
from utils.app_context import SENTRY_ENABLED


def instrument_route(span_name: str, operation_type: str = "http.server"):
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            # Check if Sentry is enabled
            if not SENTRY_ENABLED:
                return func(*args, **kwargs)

            # Get current transaction (started by FlaskIntegration)
            # Instead of starting a new transaction, we enrich the existing one
            scope = sentry_sdk.get_current_scope()
            transaction = scope.transaction

            if transaction:
                transaction.name = span_name
                transaction.op = operation_type
                transaction.set_tag("source", "component")
                # Note: Request context can be added by the endpoint if needed

            try:
                result = func(*args, **kwargs)

                # Extract status code from result if it's a tuple
                if isinstance(result, tuple) and len(result) >= 2:
                    status_code = result[1]
                else:
                    status_code = 200

                if transaction:
                    transaction.set_tag("http.status_code", status_code)
                return result

            except Exception as e:
                if transaction:
                    transaction.set_tag("http.status_code", 500)
                    transaction.set_tag("error", True)
                sentry_sdk.capture_exception(e)
                raise

        return wrapper
    return decorator


@contextmanager
def trace_operation(operation_name: str, op_type: str = "function", **tags):
    # Check if Sentry is enabled
    if not SENTRY_ENABLED:
        yield None
        return

    with sentry_sdk.start_span(op=op_type, description=operation_name) as span:
        # Add all provided tags
        for key, value in tags.items():
            span.set_tag(key, value)

        try:
            yield span
        except Exception as e:
            span.set_tag("error", True)
            span.set_data("error.message", str(e))
            raise


def add_transaction_tags(tags: Dict[str, Any]):
    if not SENTRY_ENABLED:
        return

    transaction = sentry_sdk.get_current_scope().transaction
    if transaction:
        for key, value in tags.items():
            transaction.set_tag(key, value)


def capture_sentry_exceptions_and_trace(layer_name: str):
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            if not SENTRY_ENABLED:
                # If Sentry is disabled, just execute the function
                return func(*args, **kwargs)

            with sentry_sdk.start_span(
                op="controller.layer",
                description=f"controller.{layer_name}"
            ) as span:
                span.set_tag("layer_name", layer_name)
                span.set_tag("controller_function", func.__name__)

                try:
                    result = func(*args, **kwargs)
                    span.set_tag("execution_status", "success")
                    return result

                except Exception as e:
                    span.set_tag("execution_status", "failed")
                    span.set_tag("error", True)
                    sentry_sdk.capture_exception(e)
                    raise

        return wrapper
    return decorator


def trace_external_api(api_name: str, **tags):
    return trace_operation(
        f"api.external.{api_name}",
        "http.client",
        api_name=api_name,
        **tags
    )


def trace_db_query(query_name: str, **tags):
    return trace_operation(
        f"db.query.{query_name}",
        "db.query",
        query_name=query_name,
        **tags
    )


def trace_ml_operation(operation_name: str, **tags):
    return trace_operation(
        f"ml.inference.{operation_name}",
        "ml.inference",
        operation=operation_name,
        **tags
    )
