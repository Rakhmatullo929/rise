import uuid

from django.db import IntegrityError, transaction

from .models import WishlistItem


def owner_filter(request, guest_token: uuid.UUID | None) -> dict:
    if request.user.is_authenticated:
        return {"user": request.user}
    return {"guest_token": guest_token}


@transaction.atomic
def merge_guest_wishlist(guest_token: uuid.UUID | None, user) -> None:
    if not guest_token:
        return
    for item in WishlistItem.objects.filter(guest_token=guest_token):
        try:
            with transaction.atomic():
                item.guest_token = None
                item.user = user
                item.save(update_fields=["guest_token", "user"])
        except IntegrityError:
            item.delete()
