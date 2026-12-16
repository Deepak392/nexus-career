import logging
from urllib.parse import urlencode

from django.conf import settings
from django.contrib.auth import get_user_model, password_validation
from django.contrib.auth.tokens import PasswordResetTokenGenerator, default_token_generator
from django.db import transaction
from django.core.exceptions import ValidationError as DjangoValidationError
from django.core.mail import send_mail
from django.utils.encoding import force_bytes, force_str
from django.utils.http import urlsafe_base64_decode, urlsafe_base64_encode
from drf_spectacular.utils import OpenApiResponse, extend_schema, inline_serializer
from rest_framework import serializers, status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from rest_framework.views import APIView

from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.token_blacklist.models import (
    BlacklistedToken,
    OutstandingToken,
)
from rest_framework_simplejwt.tokens import RefreshToken

from .serializers import (
    LogoutSerializer,
    PasswordResetConfirmSerializer,
    PasswordResetRequestSerializer,
    RegisterSerializer,
    UserProfileSerializer,
    student_email_domain,
)


logger = logging.getLogger(__name__)
User = get_user_model()
PASSWORD_RESET_MESSAGE = (
    "If an account with this email address exists, "
    "password reset instructions have been sent."
)
INVALID_RESET_MESSAGE = (
    "This password reset link is invalid or has expired. "
    "Please request a new password reset link."
)


class StudentEmailTokenGenerator(PasswordResetTokenGenerator):
    key_salt = "nexus_career.student_email_verification"

    def _make_hash_value(self, user, timestamp):
        return f"{user.pk}|{user.email}|{user.password}|{user.is_verified}|{timestamp}"


student_email_tokens = StudentEmailTokenGenerator()


def send_student_verification_email(user):
    query = urlencode({
        "uid": urlsafe_base64_encode(force_bytes(user.pk)),
        "token": student_email_tokens.make_token(user),
    })
    url = f"{settings.FRONTEND_BASE_URL}/verify-email?{query}"
    send_mail(
        subject="Verify your Nexus Career university email",
        message=f"Confirm your university email address by opening this link:\n\n{url}",
        from_email=settings.DEFAULT_FROM_EMAIL,
        recipient_list=[user.email],
    )


class RegisterView(APIView):
    permission_classes = [AllowAny]

    @extend_schema(
        request=RegisterSerializer,
        responses={201: UserProfileSerializer},
    )
    def post(self, request):
        serializer = RegisterSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        user = serializer.save()
        if user.role == User.Role.STUDENT:
            try:
                send_student_verification_email(user)
            except Exception:
                logger.exception("Unable to send student verification email for user id %s", user.pk)

        return Response(
            UserProfileSerializer(user).data,
            status=status.HTTP_201_CREATED,
        )


class StudentEmailResendView(APIView):
    permission_classes = [IsAuthenticated]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "student_email_resend"

    @extend_schema(
        request=None,
        responses=inline_serializer(name="StudentEmailResendResult", fields={"detail": serializers.CharField()}),
    )
    def post(self, request):
        user = request.user
        if user.role != User.Role.STUDENT:
            return Response({"detail": "Student accounts only."}, status=status.HTTP_403_FORBIDDEN)
        if user.is_verified:
            return Response({"detail": "Your university email is already verified."})
        if user.email.lower().rpartition("@")[2] != student_email_domain():
            return Response({"detail": "Contact the placement office to update your university email."}, status=400)
        try:
            send_student_verification_email(user)
        except Exception:
            logger.exception("Unable to resend verification email for user id %s", user.pk)
            return Response({"detail": "Email delivery is unavailable. Try again later."}, status=503)
        return Response({"detail": "Verification email sent."})


class StudentEmailConfirmationSerializer(serializers.Serializer):
    uid = serializers.CharField(max_length=64)
    token = serializers.CharField(max_length=128)


class StudentEmailConfirmView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "student_email_confirm"

    @extend_schema(request=StudentEmailConfirmationSerializer, responses={204: None})
    @transaction.atomic
    def post(self, request):
        serializer = StudentEmailConfirmationSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            user_id = int(force_str(urlsafe_base64_decode(serializer.validated_data["uid"])))
            user = User.objects.select_for_update().get(pk=user_id, is_active=True, role=User.Role.STUDENT)
        except (ValueError, OverflowError, User.DoesNotExist):
            user = None
        if (
            not user or user.email.lower().rpartition("@")[2] != student_email_domain()
            or not student_email_tokens.check_token(user, serializer.validated_data["token"])
        ):
            return Response({"detail": "This verification link is invalid, expired, or already used."}, status=400)
        user.is_verified = True
        user.save(update_fields=["is_verified", "updated_at"])
        return Response(status=status.HTTP_204_NO_CONTENT)


class PasswordResetRequestView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "password_reset"

    @extend_schema(
        request=PasswordResetRequestSerializer,
        responses={
            200: OpenApiResponse(
                description=(
                    "A generic response is returned whether or not the "
                    "email address belongs to an active account."
                )
            ),
            400: OpenApiResponse(description="Invalid email address."),
            429: OpenApiResponse(description="Too many reset requests."),
        },
    )
    def post(self, request):
        serializer = PasswordResetRequestSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        email = serializer.validated_data["email"]

        user = User.objects.filter(
            email__iexact=email,
            is_active=True,
        ).first()

        if user and user.has_usable_password():
            uid = urlsafe_base64_encode(force_bytes(user.pk))
            token = default_token_generator.make_token(user)
            query = urlencode({"uid": uid, "token": token})
            reset_url = (
                f"{settings.FRONTEND_BASE_URL.rstrip('/')}"
                f"/reset-password?{query}"
            )
            expiry_minutes = settings.PASSWORD_RESET_TIMEOUT // 60
            message = (
                f"Hello {user.username},\n\n"
                "We received a request to reset your Nexus Career password. "
                "Use the secure link below to choose a new password:\n\n"
                f"{reset_url}\n\n"
                f"This link expires in {expiry_minutes} minutes and can only "
                "be used once. If you did not request a password reset, "
                "you can ignore this email.\n\n"
                "Nexus Career Support"
            )

            try:
                send_mail(
                    subject="Reset your Nexus Career password",
                    message=message,
                    from_email=settings.DEFAULT_FROM_EMAIL,
                    recipient_list=[user.email],
                    fail_silently=False,
                )
            except Exception:
                # Never reveal account existence or mail-delivery details to
                # the requester. The configured mail backend is logged for ops.
                logger.exception(
                    "Unable to send password reset email for user id %s",
                    user.pk,
                )

        return Response(
            {"detail": PASSWORD_RESET_MESSAGE},
            status=status.HTTP_200_OK,
        )


class PasswordResetConfirmView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [ScopedRateThrottle]
    throttle_scope = "password_reset_confirm"

    @extend_schema(
        request=PasswordResetConfirmSerializer,
        responses={
            200: OpenApiResponse(description="Password updated successfully."),
            400: OpenApiResponse(
                description="Invalid, expired, or already-used reset link."
            ),
            429: OpenApiResponse(description="Too many password reset attempts."),
        },
    )
    def post(self, request):
        serializer = PasswordResetConfirmSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        uidb64 = serializer.validated_data["uid"]
        token = serializer.validated_data["token"]

        try:
            user_id = force_str(urlsafe_base64_decode(uidb64))
            user = User.objects.get(pk=user_id, is_active=True)
        except (
            TypeError,
            ValueError,
            OverflowError,
            UnicodeDecodeError,
            User.DoesNotExist,
        ):
            return Response(
                {"detail": INVALID_RESET_MESSAGE},
                status=status.HTTP_400_BAD_REQUEST,
            )

        if not default_token_generator.check_token(user, token):
            return Response(
                {"detail": INVALID_RESET_MESSAGE},
                status=status.HTTP_400_BAD_REQUEST,
            )

        new_password = serializer.validated_data["new_password"]
        try:
            password_validation.validate_password(new_password, user=user)
        except DjangoValidationError as exc:
            raise serializers.ValidationError(
                {"new_password": exc.messages}
            ) from exc

        user.set_password(new_password)
        user.save(update_fields=["password", "updated_at"])

        # A password reset should end existing refresh-token sessions.
        for outstanding_token in OutstandingToken.objects.filter(user=user):
            BlacklistedToken.objects.get_or_create(token=outstanding_token)

        return Response(
            {"detail": "Your password has been reset. You can now sign in."},
            status=status.HTTP_200_OK,
        )


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(responses=UserProfileSerializer)
    def get(self, request):
        serializer = UserProfileSerializer(request.user)

        return Response(
            serializer.data,
            status=status.HTTP_200_OK,
        )


class LogoutView(APIView):
    permission_classes = [IsAuthenticated]

    @extend_schema(
        request=LogoutSerializer,
        responses={
            205: OpenApiResponse(description="Logout successful."),
            400: OpenApiResponse(description="Missing, invalid, or expired token."),
            403: OpenApiResponse(description="Token belongs to another user."),
        },
    )
    def post(self, request):
        serializer = LogoutSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        raw_refresh_token = serializer.validated_data["refresh"]

        try:
            token = RefreshToken(raw_refresh_token)
            token_user_id = token.payload.get("user_id")

            if str(token_user_id) != str(request.user.pk):
                return Response(
                    {
                        "detail": (
                            "Refresh token does not belong to "
                            "the authenticated user."
                        )
                    },
                    status=status.HTTP_403_FORBIDDEN,
                )

            token.blacklist()

        except TokenError:
            return Response(
                {"detail": "Invalid or expired refresh token."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        return Response(
            {"detail": "Logout successful."},
            status=status.HTTP_205_RESET_CONTENT,
        )
