import mimetypes

from django.core.cache import cache
from django.http import FileResponse, Http404
from django.shortcuts import get_object_or_404
from drf_spectacular.utils import extend_schema
from rest_framework import permissions, status
from rest_framework.parsers import MultiPartParser
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.catalog.models import Variant
from apps.core.guest import remember_guest_token

from . import photos, services
from .models import TryOnJob, TryOnPhoto
from .serializers import JobCreateSerializer, JobSerializer, PhotoSerializer, PhotoUploadSerializer, QuotaSerializer

TAGS = ["tryon"]
UPLOADS_PER_HOUR = 30
JOBS = TryOnJob.objects.select_related("variant__product", "variant__color__color", "variant__size")


def respond(owner, data, http_status=200) -> Response:
    response = Response(data, status=http_status)
    if owner.new_token:
        remember_guest_token(response, owner.guest_token)
    return response


def quota_data(owner) -> dict:
    quota = services.quota_for(owner)
    return {**quota.__dict__, "left": quota.left}


class Base(APIView):
    permission_classes = [permissions.AllowAny]


class PhotosView(Base):
    parser_classes = [MultiPartParser]

    @extend_schema(operation_id="tryon_photos", responses=PhotoSerializer(many=True), tags=TAGS)
    def get(self, request):
        owner = services.owner_of(request)
        return Response(PhotoSerializer(TryOnPhoto.objects.filter(owner.filter)[:10], many=True).data)

    @extend_schema(
        operation_id="tryon_photo_upload", request=PhotoUploadSerializer, responses={201: PhotoSerializer}, tags=TAGS
    )
    def post(self, request):
        data = PhotoUploadSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        if not data.validated_data["consent"]:
            raise services.TryOnError("consent_required", "Подтвердите согласие на обработку фото.")
        owner = services.owner_of(request, create=True)
        key = f"tryon-uploads:{owner.user.pk if owner.user else owner.guest_token}"
        cache.add(key, 0, timeout=3600)
        if cache.incr(key) > UPLOADS_PER_HOUR:
            raise services.TryOnError("rate_limited", "Слишком много фото за час. Попробуйте позже.", 429)
        try:
            prepared = photos.prepare(data.validated_data["image"].read())
        except photos.PhotoRejected as rejected:
            raise services.TryOnError(rejected.code, rejected.message) from rejected
        photo = services.save_photo(owner, prepared)
        return respond(owner, PhotoSerializer(photo).data, status.HTTP_201_CREATED)


class PhotoView(Base):
    def get_photo(self, request, pk) -> TryOnPhoto:
        return get_object_or_404(TryOnPhoto.objects.filter(services.owner_of(request).filter), pk=pk)

    @extend_schema(operation_id="tryon_photo", responses=PhotoSerializer, tags=TAGS)
    def get(self, request, pk):
        return Response(PhotoSerializer(self.get_photo(request, pk)).data)

    @extend_schema(operation_id="tryon_photo_delete", responses={204: None}, tags=TAGS)
    def delete(self, request, pk):
        """Удаляет фото и все образы, сделанные из него."""
        self.get_photo(request, pk).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class JobsView(Base):
    @extend_schema(
        operation_id="tryon_job_create",
        request=JobCreateSerializer,
        responses={202: JobSerializer, 200: JobSerializer},
        tags=TAGS,
    )
    def post(self, request):
        data = JobCreateSerializer(data=request.data)
        data.is_valid(raise_exception=True)
        owner = services.owner_of(request)
        photo = get_object_or_404(TryOnPhoto.objects.filter(owner.filter), pk=data.validated_data["photo_id"])
        variant = get_object_or_404(
            Variant.objects.select_related("product", "color__color", "size").filter(product__is_published=True),
            pk=data.validated_data["variant_id"],
        )
        job = services.start_job(owner, photo, variant)
        job = JOBS.get(pk=job.pk)
        return Response(JobSerializer(job).data, status=200 if job.status == TryOnJob.Status.DONE else 202)


class JobView(Base):
    def get_job(self, request, pk) -> TryOnJob:
        return get_object_or_404(JOBS.filter(services.owner_of(request).filter), pk=pk)

    @extend_schema(operation_id="tryon_job", responses=JobSerializer, tags=TAGS)
    def get(self, request, pk):
        return Response(JobSerializer(self.get_job(request, pk)).data)

    @extend_schema(operation_id="tryon_job_delete", responses={204: None}, tags=TAGS)
    def delete(self, request, pk):
        """Отменяет примерку, если она ещё идёт, или удаляет готовую."""
        services.cancel_or_delete(self.get_job(request, pk))
        return Response(status=status.HTTP_204_NO_CONTENT)


class LooksView(Base):
    @extend_schema(operation_id="tryon_looks", responses=JobSerializer(many=True), tags=TAGS)
    def get(self, request):
        owner = services.owner_of(request)
        looks = JOBS.filter(owner.filter, status=TryOnJob.Status.DONE)[:60]
        return Response(JobSerializer(looks, many=True).data)


class LookView(JobView):
    @extend_schema(operation_id="tryon_look", responses=JobSerializer, tags=TAGS)
    def get(self, request, pk):
        return super().get(request, pk)

    @extend_schema(operation_id="tryon_look_delete", responses={204: None}, tags=TAGS)
    def delete(self, request, pk):
        self.get_job(request, pk).delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class QuotaView(Base):
    @extend_schema(operation_id="tryon_quota", responses=QuotaSerializer, tags=TAGS)
    def get(self, request):
        return Response(quota_data(services.owner_of(request)))


class FileView(Base):
    """Фото или образ по подписанной ссылке. Ссылка живёт 10 минут."""

    authentication_classes: list = []

    @extend_schema(operation_id="tryon_file", responses={(200, "image/*"): bytes}, tags=TAGS)
    def get(self, request, token: str):
        field = services.resolve_file(token)
        if not field:
            raise Http404
        content_type = mimetypes.guess_type(field.name)[0] or "image/jpeg"
        response = FileResponse(field.open("rb"), content_type=content_type)
        response["Cache-Control"] = "private, max-age=600"
        return response
