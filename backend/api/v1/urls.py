from django.urls import include, path
from api.v1.health import HealthView
from apps.opportunities.radar_views import RadarView
from apps.opportunities.scheduler import scheduled_import

from rest_framework_simplejwt.views import TokenRefreshView
from api.core.throttles import LoginView

from apps.accounts.views import (
    LogoutView,
    MeView,
    PasswordResetConfirmView,
    PasswordResetRequestView,
    RegisterView,
    StudentEmailConfirmView,
    StudentEmailResendView,
)


urlpatterns = [
    path('radar/scheduled/', scheduled_import),
    path('radar/', RadarView.as_view()),
    path('radar/<int:pk>/', RadarView.as_view()),
    # Health check route (Isha F3)
    path("health/", HealthView.as_view(), name="health"),

    # Authentication routes (Deepak)
    path("auth/register/", RegisterView.as_view(), name="account-register"),
    path("auth/verify-email/", StudentEmailConfirmView.as_view(), name="student-email-confirm"),
    path("auth/verify-email/resend/", StudentEmailResendView.as_view(), name="student-email-resend"),
    path("auth/login/", LoginView.as_view(), name="token-obtain-pair"),
    path("auth/refresh/", TokenRefreshView.as_view(), name="token-refresh"),
    path(
        "auth/password-reset/",
        PasswordResetRequestView.as_view(),
        name="password-reset-request",
    ),
    path(
        "auth/password-reset/confirm/",
        PasswordResetConfirmView.as_view(),
        name="password-reset-confirm",
    ),
    path("auth/me/", MeView.as_view(), name="account-profile"),
    path("auth/logout/", LogoutView.as_view(), name="account-logout"),

    # Admin routes (Anji R1-R4)
    path("admin/", include("api.v1.admin_urls")),

    # Domain module routes
    path("students/", include("apps.students.urls")),
    path("applications/", include("apps.applications.urls")),
    path("notifications/", include("apps.notifications.urls")),
    path("alumni/", include("apps.alumni.urls")),
    path("opportunities/", include("apps.opportunities.urls")),
    path("recruiters/", include("apps.recruiters.urls")),
    path("ipc/", include("apps.recruiters.ipc_urls")),

]
