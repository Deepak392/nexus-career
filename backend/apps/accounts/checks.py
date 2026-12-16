from email.utils import parseaddr

from django.conf import settings
from django.core.checks import Tags, Warning, register


@register(Tags.security, deploy=True)
def check_hosted_email(app_configs, **kwargs):
    """Check deployment configuration without connecting or logging secret values."""
    if settings.DEBUG:
        return []
    problems = []
    if settings.EMAIL_BACKEND != "django.core.mail.backends.smtp.EmailBackend":
        problems.append("EMAIL_BACKEND")
    for name in ("EMAIL_HOST", "EMAIL_HOST_USER", "EMAIL_HOST_PASSWORD"):
        if not getattr(settings, name, "").strip():
            problems.append(name)
    if not 1 <= settings.EMAIL_PORT <= 65535:
        problems.append("EMAIL_PORT")
    if not settings.EMAIL_USE_TLS:
        problems.append("EMAIL_USE_TLS")
    sender = parseaddr(settings.DEFAULT_FROM_EMAIL)[1]
    if "@" not in sender or sender.lower().endswith((".local", ".example")):
        problems.append("DEFAULT_FROM_EMAIL")
    if not problems:
        return []
    return [
        Warning(
            "Hosted SMTP configuration is incomplete.",
            hint="Check these settings before testing delivery: " + ", ".join(problems),
            id="accounts.W001",
        )
    ]
