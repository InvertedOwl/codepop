"""Node-to-node endpoints of the sync engine. Not for the app: every request must be signed by a
known node (common/sync_transport.py), so they use no user login."""

import json

from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from . import sync_engine
from .sync import QUERY_PATH, fan_out_query_named
from .sync_transport import verify_request


def _signed_json(request, path):
    node_id = verify_request(path, request.headers, request.body)
    if node_id is None:
        return (
            None,
            None,
            JsonResponse({"code": "node_not_trusted", "message": "Unknown node or bad signature."}, status=403),
        )
    try:
        data = json.loads(request.body or b"{}")
    except ValueError:
        return None, None, JsonResponse({"code": "invalid_json", "message": "The body is not JSON."}, status=400)
    if not isinstance(data, dict):
        return None, None, JsonResponse({"code": "invalid_json", "message": "The body must be an object."}, status=400)
    return node_id, data, None


@csrf_exempt
@require_POST
def sync_batch(request):
    """A peer's batch of changes (LLD Store-to-store sync). Answers with what was done with them; any
    2xx answer lets the peer move past the batch."""
    node_id, data, error = _signed_json(request, sync_engine.BATCH_PATH)
    if error:
        return error
    changes = data.get("changes")
    if not isinstance(changes, list) or not all(isinstance(c, dict) for c in changes):
        return JsonResponse({"code": "invalid_batch", "message": "changes must be a list of objects."}, status=400)
    try:
        result = sync_engine.receive_batch(node_id, changes)
    except sync_engine.ReceiverBusy:
        return JsonResponse(
            {"code": "busy", "message": "Still applying your previous batch. Try again shortly."}, status=503
        )
    return JsonResponse(result.as_dict())


@csrf_exempt
@require_POST
def sync_query(request):
    """Run a registered fan-out query for another node (common.sync.known_store_fan_out)."""
    from users.models import User

    _node_id, data, error = _signed_json(request, QUERY_PATH)
    if error:
        return error
    fetch = fan_out_query_named(str(data.get("query", "")))
    params = data.get("params") or {}
    if fetch is None or not isinstance(params, dict):
        return JsonResponse({"code": "unknown_query", "message": "No such fan-out query."}, status=400)
    user = User.objects.filter(id=data["userId"]).first() if data.get("userId") else None
    items = list(fetch(data.get("storeId"), user, **params))
    return JsonResponse({"items": items})
