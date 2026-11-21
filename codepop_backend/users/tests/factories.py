"""Test data for the users app's own tables. Shared factories (make_world, make_user, ...)
stay in common/testing.py, which is frozen."""

import base64
import uuid

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ed25519, rsa

from users.models import Node, Rating, SupplyHub


def make_key_pair():
    """(private key, public key PEM) for a pretend remote node, to sign batches or tokens as it."""
    private = ed25519.Ed25519PrivateKey.generate()
    public = (
        private.public_key()
        .public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
        .decode()
    )
    return private, public


def sign_as(private_key, payload: bytes) -> str:
    """A signature in the same text form as users.keys.sign(), made with another node's private key."""
    return base64.urlsafe_b64encode(private_key.sign(payload)).decode()


def make_public_key(kind="ed25519"):
    """A new node public key as PEM text, the way a node sends it when it is registered.
    `kind="rsa"` gives a well-formed key of the wrong type."""
    if kind == "rsa":
        private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    else:
        private = ed25519.Ed25519PrivateKey.generate()
    return (
        private.public_key()
        .public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
        .decode()
    )


def make_hub(region, name="Region C Hub", *, lat="40.760", lng="-111.891", active=True):
    """A saved SupplyHub and its node. Defaults to Salt Lake City, about 70 miles from make_store()."""
    hub = SupplyHub(
        name=name,
        region=region,
        address=f"1 Depot Rd, {name}",
        time_zone="America/Denver",
        latitude=lat,
        longitude=lng,
        is_active=active,
    )
    hub.save()
    Node(supply_hub=hub, public_key=make_public_key()).save()
    return hub


def make_rating(user, drink, stars=4, *, order_id=None, comment=None):
    """A saved Rating. `order_id` defaults to a random id, since rating.orderId has no
    database foreign key (the order lives on its store's node)."""
    rating = Rating(user=user, drink=drink, order_id=order_id or uuid.uuid4(), rating=stars, comment=comment)
    rating.save()
    return rating
