from datetime import timedelta

from django.conf import settings
from django.db import transaction
from django.db.models import F
from django.utils import timezone
from django.utils.crypto import salted_hmac
from rest_framework.exceptions import Throttled
from rest_framework.throttling import BaseThrottle
from rest_framework_simplejwt.views import TokenObtainPairView

from apps.accounts.models import RequestBudget


def reserve(scope, identity, limit):
    """Count before parsing uploads or checking passwords, including concurrent requests."""
    key = salted_hmac(scope, str(identity), algorithm="sha256").hexdigest()
    now = timezone.now()
    with transaction.atomic():
        budget, created = RequestBudget.objects.select_for_update().get_or_create(
            key=key, defaults={"expires_at": now + timedelta(minutes=1)}
        )
        if budget.expires_at <= now:
            budget.attempts = 0
            budget.expires_at = now + timedelta(minutes=1)
        if budget.attempts >= limit:
            raise Throttled(wait=(budget.expires_at - now).total_seconds())
        budget.attempts += 1
        budget.save(update_fields=["attempts", "expires_at"])
    if created:
        # Bound storage even when clients never return.
        RequestBudget.objects.filter(expires_at__lte=now).delete()
    return budget


class LoginView(TokenObtainPairView):
    def post(self, request, *args, **kwargs):
        address = request.META.get("REMOTE_ADDR", "")
        if settings.ON_VERCEL:
            address = request.headers.get("x-vercel-forwarded-for") or address
        budget = reserve("login", address, settings.LOGIN_FAILURES_PER_MINUTE)
        response = super().post(request, *args, **kwargs)
        # SimpleJWT raises for invalid credentials. Refund successful logins
        # without erasing other requests or decrementing a newer window.
        if response.status_code == 200:
            RequestBudget.objects.filter(
                pk=budget.pk, expires_at=budget.expires_at, attempts__gt=0
            ).update(attempts=F("attempts") - 1)
        return response


class UploadThrottle(BaseThrottle):
    def allow_request(self, request, view):
        if request.method in {"POST", "PUT", "PATCH"} and (
            request.content_type or ""
        ).lower().startswith("multipart/form-data"):
            reserve("upload", request.user.pk, settings.UPLOADS_PER_MINUTE)
        return True
