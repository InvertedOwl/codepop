"""Node signing keys (LLD node.publicKey, "Trust between stores", ADR 002). Owned by Accounts (Dev B).

Contract used by the sync engine (Dev A) to sign and check sync batches, and by login tokens:

    sign(payload: bytes) -> str                         this node's signature for `payload`
    verify(node_id, payload: bytes, signature) -> bool  False for a bad signature or a revoked key

Every node has its own Ed25519 key pair. Public keys are sent and stored as PEM text (SubjectPublicKeyInfo)
in Node.publicKey; the private key never leaves the node:

    normalize_public_key(text) -> str      the key in standard PEM form, or InvalidInput
    public_key_pem() -> str                this node's public key, for its Node row
    public_key_for(node_id) -> key | None  the key to check `node_id`'s signatures with (None: revoked or unknown)

The private key lives in settings.NODE_PRIVATE_KEY_FILE, or by default codepop_backend/.node_keys/<NODE_ID>.pem.
The file is created on first use, in a folder whose .gitignore keeps it out of git.

Development and tests: seeded and test nodes start with a placeholder publicKey ("dev-placeholder-key",
"test-key"). Until `manage.py reset_db --seed` writes the real one, THIS node's own row with a placeholder is
checked against this node's key file. A placeholder never counts for any other node.
"""

import base64
import binascii
import os
import threading
from pathlib import Path

from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from django.conf import settings
from django.core.exceptions import ValidationError

from .models import Node

_lock = threading.Lock()
_cache = {}  # key file path -> Ed25519PrivateKey


def normalize_public_key(text) -> str:
    """Check that `text` is an Ed25519 public key in PEM form, and return it in one standard form,
    so the same key always reads the same (LLD RegisterStore: "a valid public key")."""
    # Imported here: DRF loads users.authentication (and so this module) while common.errors is loading.
    from common.errors import InvalidInput

    key = _load_public_key(text)
    if key is None:
        raise InvalidInput(
            "That is not a valid node public key. Paste the Ed25519 key (PEM) the node created.",
            code="public_key_invalid",
        )
    return _pem(key)


def sign(payload: bytes) -> str:
    """Sign `payload` as this node (settings.NODE_ID). Returns URL-safe base64 text."""
    return base64.urlsafe_b64encode(private_key().sign(payload)).decode()


def verify(node_id, payload: bytes, signature: str) -> bool:
    """True if `signature` is `node_id`'s signature of `payload` and that node's key is not revoked."""
    key = public_key_for(node_id)
    if key is None or not signature:
        return False
    try:
        key.verify(base64.urlsafe_b64decode(str(signature).encode()), payload)
    except (InvalidSignature, binascii.Error, ValueError):
        return False
    return True


def public_key_for(node_id):
    """The Ed25519PublicKey to check `node_id`'s signatures and login tokens with, or None when the node is
    unknown, its key is revoked, or its row holds no usable key."""
    try:
        node = Node.objects.filter(id=node_id).only("id", "public_key", "key_revoked_at").first()
    except (ValidationError, ValueError):
        return None
    if node is None or node.key_revoked_at is not None:
        return None
    key = _load_public_key(node.public_key)
    if key is None and str(node.id) == str(settings.NODE_ID):
        return private_key().public_key()  # this node, before its real key is written (see module docstring)
    return key


def public_key_pem() -> str:
    """This node's public key, in the form RegisterStore / RegisterSupplyHub expect."""
    return _pem(private_key().public_key())


def private_key() -> Ed25519PrivateKey:
    """This node's private key, read from its key file (created on first use)."""
    path = _key_path()
    with _lock:
        key = _cache.get(path)
        if key is None:
            key = _cache[path] = _read_or_create(path)
    return key


def forget_cached_key():
    """Drop the cached private key, so the next use reads the key file again (tests, key rotation)."""
    with _lock:
        _cache.clear()


def _key_path() -> Path:
    configured = getattr(settings, "NODE_PRIVATE_KEY_FILE", None)
    if configured:
        return Path(configured)
    return Path(settings.BASE_DIR) / ".node_keys" / f"{settings.NODE_ID}.pem"


def _read_or_create(path: Path) -> Ed25519PrivateKey:
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        ignore = path.parent / ".gitignore"
        if not ignore.exists():
            ignore.write_text("*\n")
        key = Ed25519PrivateKey.generate()
        pem = key.private_bytes(
            serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()
        )
        try:
            # Readable by this account only (LLD: "a file only CodePop can read"). Fails if another
            # process created the file first, and then that file is used instead.
            fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
        except FileExistsError:
            pass
        else:
            with os.fdopen(fd, "wb") as file:
                file.write(pem)
            return key
    key = serialization.load_pem_private_key(path.read_bytes(), password=None)
    if not isinstance(key, Ed25519PrivateKey):
        raise ValueError(f"{path} does not hold an Ed25519 private key.")
    return key


def _load_public_key(text):
    try:
        key = serialization.load_pem_public_key(str(text or "").strip().encode())
    except (ValueError, TypeError):
        return None
    return key if isinstance(key, Ed25519PublicKey) else None


def _pem(key: Ed25519PublicKey) -> str:
    return key.public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo).decode()
