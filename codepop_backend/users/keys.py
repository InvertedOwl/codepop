"""Node signing keys (LLD node.publicKey, ADR 002). Owned by Accounts (Dev B).

Contract used by the sync engine (Dev A) to sign and check sync batches, and by login tokens:

    sign(payload: bytes) -> str                         this node's signature for `payload`
    verify(node_id, payload: bytes, signature) -> bool  False for a bad signature or a revoked key

Phase 0 stub: an HMAC with SECRET_KEY, so every node in a local test setup must share the
secret. Sprint 2 replaces it with each node's own keypair without changing these signatures.
"""

import base64
import hashlib
import hmac

from django.conf import settings

from .models import Node


def _mac(payload: bytes) -> str:
    digest = hmac.new(settings.SECRET_KEY.encode(), payload, hashlib.sha256).digest()
    return base64.urlsafe_b64encode(digest).decode()


def sign(payload: bytes) -> str:
    """Sign `payload` as this node (settings.NODE_ID)."""
    # TODO(Sprint 2, Dev B): sign with this node's private key.
    return _mac(payload)


def verify(node_id, payload: bytes, signature: str) -> bool:
    """True if `signature` is `node_id`'s signature of `payload` and that node's key is not revoked."""
    if Node.objects.filter(id=node_id, key_revoked_at__isnull=False).exists():
        return False
    # TODO(Sprint 2, Dev B): verify with node.public_key.
    return hmac.compare_digest(_mac(payload), signature or "")
