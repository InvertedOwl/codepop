"""Signed node-to-node HTTP requests (LLD Security: stores prove to each other that the data they send is
really theirs).

Every request carries three headers, and the body is JSON:

    X-CodePop-Node        the sending node's id
    X-CodePop-Timestamp   seconds since the epoch when it was sent
    X-CodePop-Signature   the sender's signature (users.keys.sign) over  "<path>\\n<timestamp>\\n<body>"

The receiver checks the signature with the sender's public key from its `node` row (users.keys.verify),
and refuses requests older than settings.SYNC_REQUEST_MAX_AGE_SECONDS so a captured request can't be
replayed later. Individual changes inside a sync batch are also signed by the node that made them
(syncOutbox.signature), so a relay can pass them on without being able to alter them.

The standard library's urllib is used, so the sync engine adds no package to requirements.
"""

import json
import time
import urllib.error
import urllib.request

from django.conf import settings
from django.core.serializers.json import DjangoJSONEncoder
from django.utils.module_loading import import_string


class PeerUnreachable(Exception):
    """The peer did not answer, timed out, or refused the request."""


class PeerBusy(PeerUnreachable):
    """The peer answered 503: it is still applying an earlier batch from this node."""


def signing_bytes(path: str, timestamp: str, body: bytes) -> bytes:
    return f"{path}\n{timestamp}\n".encode() + body


def signed_headers(path: str, body: bytes) -> dict:
    from users import keys

    timestamp = str(int(time.time()))
    return {
        "Content-Type": "application/json",
        "X-CodePop-Node": str(settings.NODE_ID),
        "X-CodePop-Timestamp": timestamp,
        "X-CodePop-Signature": keys.sign(signing_bytes(path, timestamp, body)),
    }


def encode(data) -> bytes:
    return json.dumps(data, cls=DjangoJSONEncoder, separators=(",", ":")).encode()


def http_post(base_url: str, path: str, body: bytes, headers: dict, timeout: float) -> dict:
    """POST `body` to `base_url + path`. Returns the decoded JSON answer, or raises PeerUnreachable."""
    request = urllib.request.Request(base_url + path, data=body, headers=headers, method="POST")
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return json.loads(response.read() or b"{}")
    except urllib.error.HTTPError as exc:
        detail = exc.read()[:300].decode(errors="replace")
        if exc.code == 503:
            raise PeerBusy(f"{base_url} is busy: {detail}") from exc
        raise PeerUnreachable(f"{base_url} answered {exc.code}: {detail}") from exc
    except (urllib.error.URLError, TimeoutError, OSError, ValueError) as exc:
        raise PeerUnreachable(f"{base_url} could not be reached: {exc}") from exc


def post(base_url: str, path: str, data, *, timeout=None) -> dict:
    """Send `data` to another node as a signed request, through settings.SYNC_TRANSPORT.
    `timeout` defaults to settings.SYNC_TIMEOUT_SECONDS (fan-out reads); pushes pass a longer one."""
    body = encode(data)
    transport = import_string(settings.SYNC_TRANSPORT)
    return transport(base_url, path, body, signed_headers(path, body), timeout or settings.SYNC_TIMEOUT_SECONDS)


def verify_request(path: str, headers, body: bytes):
    """The sending node's id if the request is signed by a known node with a current key, else None."""
    from users import keys

    node_id = headers.get("X-CodePop-Node", "")
    timestamp = headers.get("X-CodePop-Timestamp", "")
    signature = headers.get("X-CodePop-Signature", "")
    try:
        age = abs(time.time() - int(timestamp))
    except ValueError:
        return None
    if age > settings.SYNC_REQUEST_MAX_AGE_SECONDS:
        return None
    if not keys.verify(node_id, signing_bytes(path, timestamp, body), signature):
        return None
    return node_id
