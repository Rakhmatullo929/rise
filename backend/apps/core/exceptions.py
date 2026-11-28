"""Единый формат ошибок API: {"error": {"code", "message", "fields"?}}."""

from rest_framework import exceptions
from rest_framework.views import exception_handler


def api_exception_handler(exc, context):
    response = exception_handler(exc, context)
    if response is None:
        return None

    if isinstance(exc, exceptions.ValidationError):
        data = response.data
        fields = data if isinstance(data, dict) else {"non_field_errors": data}
        body = {
            "code": "validation_error",
            "message": "Проверьте введённые данные.",
            "fields": fields,
        }
    else:
        detail = response.data.get("detail") if isinstance(response.data, dict) else response.data
        codes = exc.get_codes() if isinstance(exc, exceptions.APIException) else None
        code = codes if isinstance(codes, str) else getattr(exc, "default_code", "error")
        body = {"code": code, "message": str(detail)}

    response.data = {"error": body}
    wait = getattr(exc, "wait_seconds", None)
    if wait:
        response["Retry-After"] = str(wait)
    return response
