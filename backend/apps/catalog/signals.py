"""При изменении каталога просим сайт обновить закешированные страницы."""

from django.db import transaction
from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver

from apps.content.models import Banner, Collection, CollectionItem, Page

from .models import Category, Product, ProductColor, ProductImage, Variant


def _schedule(tags: set[str]) -> None:
    from apps.core.tasks import revalidate_web

    transaction.on_commit(lambda: revalidate_web.delay(sorted(tags)))


@receiver([post_save, post_delete], sender=Product)
def product_changed(sender, instance: Product, **kwargs):
    _schedule({"catalog", f"product:{instance.slug}", "home"})


@receiver([post_save, post_delete], sender=Variant)
@receiver([post_save, post_delete], sender=ProductColor)
@receiver([post_save, post_delete], sender=ProductImage)
def product_part_changed(sender, instance, **kwargs):
    try:
        slug = instance.product.slug
    except Product.DoesNotExist:
        slug = None
    _schedule({"catalog", "home"} | ({f"product:{slug}"} if slug else set()))


@receiver([post_save, post_delete], sender=Category)
def category_changed(sender, **kwargs):
    _schedule({"catalog", "categories"})


@receiver([post_save, post_delete], sender=Banner)
@receiver([post_save, post_delete], sender=Collection)
@receiver([post_save, post_delete], sender=CollectionItem)
def home_changed(sender, **kwargs):
    _schedule({"home"})


@receiver([post_save, post_delete], sender=Page)
def page_changed(sender, instance: Page, **kwargs):
    _schedule({f"page:{instance.slug}"})
