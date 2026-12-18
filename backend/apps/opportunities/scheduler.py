"""Accept only the public repository's main-branch Radar workflow."""
import jwt
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_POST

from . import radar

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
    # No client-supplied feed, job data, publication or outbound alerts.
    try:
        count = radar.sync()
    except Exception:
        return JsonResponse({"detail": "Feed synchronization failed."}, status=502)
    return JsonResponse({"imported": count, "pending": radar.RadarListing.objects.filter(status="PENDING").count()})
