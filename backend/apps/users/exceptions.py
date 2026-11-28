from rest_framework import status
from rest_framework.exceptions import APIException


class CodeInvalid(APIException):
    status_code = status.HTTP_400_BAD_REQUEST
    default_code = "code_invalid"
    default_detail = "Неверный код."


class CodeExpired(APIException):
    status_code = status.HTTP_400_BAD_REQUEST
    default_code = "code_expired"
    default_detail = "Код больше не действует. Запросите новый."


class TooManyAttempts(APIException):
    status_code = status.HTTP_429_TOO_MANY_REQUESTS
    default_code = "too_many_attempts"
    default_detail = "Слишком много попыток. Запросите новый код."


class RateLimited(APIException):
    status_code = status.HTTP_429_TOO_MANY_REQUESTS
    default_code = "rate_limited"

    def __init__(self, wait_seconds: int, detail: str | None = None):
        self.wait_seconds = wait_seconds
        super().__init__(detail or f"Слишком часто. Попробуйте через {wait_seconds} с.")


class PhoneTaken(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_code = "phone_taken"
    default_detail = "Этот номер уже зарегистрирован. Войдите по паролю."


class InvalidCredentials(APIException):
    status_code = status.HTTP_401_UNAUTHORIZED
    default_code = "invalid_credentials"
    default_detail = "Неверный телефон или пароль."


class ProviderNotConfigured(APIException):
    status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    default_code = "provider_not_configured"
    default_detail = "Вход через этот сервис ещё не настроен."


class SmsFailed(APIException):
    status_code = status.HTTP_502_BAD_GATEWAY
    default_code = "sms_failed"
    default_detail = "Не удалось отправить SMS. Попробуйте позже."


class ActiveOrders(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_code = "active_orders"
    default_detail = "Есть заказ в работе. Удалить аккаунт можно после его выдачи или отмены."
