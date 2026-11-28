from rest_framework import status
from rest_framework.exceptions import APIException


class PhoneRequired(APIException):
    status_code = status.HTTP_403_FORBIDDEN
    default_code = "phone_required"
    default_detail = "Подтвердите номер телефона, чтобы оформить заказ."


class CartEmpty(APIException):
    status_code = status.HTTP_400_BAD_REQUEST
    default_code = "cart_empty"
    default_detail = "В корзине нет товаров, доступных к заказу."


class TotalChanged(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_code = "total_changed"
    default_detail = "Цены или наличие изменились. Проверьте заказ ещё раз."


class OutOfStock(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_code = "out_of_stock"
    default_detail = "Часть товаров закончилась, пока вы оформляли заказ. Проверьте корзину."


class StatusNotAllowed(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_code = "status_not_allowed"
    default_detail = "Это действие недоступно для заказа в текущем статусе."
