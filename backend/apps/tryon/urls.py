from django.urls import path

from . import views

urlpatterns = [
    path("tryon/photos", views.PhotosView.as_view(), name="tryon-photos"),
    path("tryon/photos/<uuid:pk>", views.PhotoView.as_view(), name="tryon-photo"),
    path("tryon/jobs", views.JobsView.as_view(), name="tryon-jobs"),
    path("tryon/jobs/<uuid:pk>", views.JobView.as_view(), name="tryon-job"),
    path("tryon/looks", views.LooksView.as_view(), name="tryon-looks"),
    path("tryon/looks/<uuid:pk>", views.LookView.as_view(), name="tryon-look"),
    path("tryon/quota", views.QuotaView.as_view(), name="tryon-quota"),
    path("tryon/files/<str:token>", views.FileView.as_view(), name="tryon-file"),
]
