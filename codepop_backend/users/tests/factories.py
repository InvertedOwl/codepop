"""Test data for the users app's own tables. Shared factories (make_world, make_user, ...)
stay in common/testing.py, which is frozen."""

import uuid

from users.models import Rating


def make_rating(user, drink, stars=4, *, order_id=None, comment=None):
    """A saved Rating. `order_id` defaults to a random id, since rating.orderId has no
    database foreign key (the order lives on its store's node)."""
    rating = Rating(user=user, drink=drink, order_id=order_id or uuid.uuid4(), rating=stars, comment=comment)
    rating.save()
    return rating
