"""Файлы удаляются вместе с записями: при удалении фото — и все его образы."""

from django.db.models.signals import post_delete
from django.dispatch import receiver

from .models import TryOnJob, TryOnPhoto


@receiver(post_delete, sender=TryOnPhoto)
def delete_photo_file(sender, instance, **kwargs):
    if instance.image:
        instance.image.delete(save=False)


@receiver(post_delete, sender=TryOnJob)
def delete_result_file(sender, instance, **kwargs):
    if instance.result:
        instance.result.delete(save=False)
