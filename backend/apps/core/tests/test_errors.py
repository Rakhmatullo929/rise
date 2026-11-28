from rest_framework import exceptions, serializers
from rest_framework.permissions import AllowAny
from rest_framework.test import APIRequestFactory
from rest_framework.views import APIView


class _PhoneSerializer(serializers.Serializer):
    phone = serializers.CharField()


class _ValidationView(APIView):
    permission_classes = [AllowAny]
    authentication_classes: list = []

    def post(self, request):
        _PhoneSerializer(data=request.data).is_valid(raise_exception=True)


class _NotFoundView(APIView):
    permission_classes = [AllowAny]
    authentication_classes: list = []

    def get(self, request):
        raise exceptions.NotFound("Товар не найден.")


def test_validation_errors_use_common_shape():
    request = APIRequestFactory().post("/x", {}, format="json")
    response = _ValidationView.as_view()(request)

    assert response.status_code == 400
    assert response.data["error"]["code"] == "validation_error"
    assert "phone" in response.data["error"]["fields"]


def test_other_errors_use_common_shape():
    response = _NotFoundView.as_view()(APIRequestFactory().get("/x"))

    assert response.status_code == 404
    assert response.data == {"error": {"code": "not_found", "message": "Товар не найден."}}
