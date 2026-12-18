"""Accept only the public repository's main-branch Radar workflow."""
import json

import jwt
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from . import radar, radar_verification

ISSUER = "https://token.actions.githubusercontent.com"
KEYS = jwt.PyJWKClient(ISSUER + "/.well-known/jwks", timeout=5)
WORKFLOW = "Deepak392/nexus-career/.github/workflows/radar.yml@refs/heads/main"


def authorized(token):
    if not token or len(token) > 12000:
        return False
    try:
        header = jwt.get_unverified_header(token)
        if header.get("alg") != "RS256" or not header.get("kid"):
            return False
        key = KEYS.get_signing_key_from_jwt(token).key
        claims = jwt.decode(
            token, key, algorithms=["RS256"], audience="nexus-career-radar", issuer=ISSUER,
            options={"require": ["exp", "iat", "nbf"]}, leeway=10,
        )
    except jwt.PyJWTError:
        return False
    return (
        claims.get("repository_id") == "1382863425"
        and claims.get("repository_owner_id") == "69042721"
        and claims.get("workflow_ref") == WORKFLOW
        and claims.get("ref") == "refs/heads/main"
        and claims.get("event_name") in ("schedule", "workflow_dispatch")
    )


@csrf_exempt
@require_POST
def scheduled_import(request):
    scheme, _, token = request.headers.get("Authorization", "").partition(" ")
    if scheme != "Bearer" or not authorized(token):
        return JsonResponse({"detail": "Workflow identity required."}, status=403)
    if not radar.enabled():
        return JsonResponse({"detail": "Imports are paused."}, status=409)
    action = request.GET.get("action", "sync")
    if action in ("targets", "catchup"):
        try:
            after = int(request.GET.get("after", "0"))
            if not 0 <= after < 2**63:
                raise ValueError
        except ValueError:
            return JsonResponse({"detail": "Invalid cursor."}, status=400)
        if action == "catchup":
            return JsonResponse(radar.catch_up(after))
        return JsonResponse(radar_verification.targets(after), safe=False)
    if action == "report":
        try:
            return JsonResponse({"updated": radar_verification.record(json.loads(request.body))})
        except ValueError:
            return JsonResponse({"detail": "Invalid link report."}, status=400)
    if action != "sync":
        return JsonResponse({"detail": "Unknown action."}, status=400)
    try:
        count = radar.sync()
    except Exception:
        return JsonResponse({"detail": "Feed synchronization failed."}, status=502)
    return JsonResponse({"imported": count, "pending": radar.RadarListing.objects.filter(status="PENDING").count()})
