from django.db import transaction
from djoser.views import UserViewSet as DjoserUserViewSet
from rest_framework import serializers, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from rest_framework_simplejwt.settings import api_settings as jwt_settings
from rest_framework.permissions import IsAuthenticated
from drf_spectacular.utils import extend_schema, OpenApiResponse
from rest_framework.parsers import (
    MultiPartParser,
    FormParser,
    JSONParser,
)
from drf_spectacular.utils import (
    extend_schema,
    extend_schema_view,
    OpenApiResponse,
)

from .serializers import UserProfileSerializer, UserCreateSerializer
from .tokens import LogoutRefreshToken, blacklist_active_refresh_tokens


class LogoutSerializer(serializers.Serializer):
    refresh = serializers.CharField()

    def validate(self, attrs):
        token = LogoutRefreshToken(attrs['refresh'])
        token.blacklist()
        return attrs


class LogoutView(APIView):
    authentication_classes = ()
    permission_classes = ()
    www_authenticate_realm = 'api'

    def get_authenticate_header(self, request):
        # SimpleJWT returns 401 only when the view can set a WWW-Authenticate
        # header. DRF otherwise rewrites AuthenticationFailed to 403.
        # Authentication itself stays disabled so an expired access token
        # in the Authorization header does not block logout.
        return '{} realm="{}"'.format(
            jwt_settings.AUTH_HEADER_TYPES[0],
            self.www_authenticate_realm,
        )

    @extend_schema(
        tags=['Authentication'],
        summary='Logout',
        description=(
            'Invalidates the provided refresh token by adding it to the '
            'blacklist. Authentication is not required for this endpoint; '
            'the refresh token itself is validated.'
        ),
        request=LogoutSerializer,
        responses={
            204: None,
            401: OpenApiResponse(
                description='The refresh token is invalid, expired, or already blacklisted.'
            ),
        },
    )
    def post(self, request, *args, **kwargs):
        serializer = LogoutSerializer(data=request.data)
        try:
            serializer.is_valid(raise_exception=True)
        except TokenError as exc:
            raise InvalidToken(exc.args[0]) from exc
        return Response(status=status.HTTP_204_NO_CONTENT)


@extend_schema_view(
    create=extend_schema(
        summary='Register a new user',
        description=(
            'Creates a new TeamFlow account. '
            'Username, email, and password are required. '
            'Email addresses are normalized to lowercase and must be unique '
            'regardless of letter casing. Authentication is not required.'
        ),
        request=UserCreateSerializer,
        responses={
            201: UserCreateSerializer,
            400: OpenApiResponse(
                description=(
                    'Registration failed because the input is invalid, '
                    'the email already exists, or the password is invalid.'
                )
            ),
        },
        tags=['Accounts'],
        auth=[],
    ),
)
class UserViewSet(DjoserUserViewSet):
    parser_classes = [
        MultiPartParser,
        FormParser,
        JSONParser,
    ]
    @extend_schema(
        summary='Change password',
        description=(
            'Changes the password of the currently authenticated user. '
            'All active refresh tokens are blacklisted after a successful '
            'password change.'
        ),
        responses={
            204: OpenApiResponse(
                description='Password changed successfully.'
            ),
            400: OpenApiResponse(
                description='Invalid current password or password validation failed.'
            ),
        },
    )
    @action(['post'], detail=False)
    def set_password(self, request, *args, **kwargs):
        with transaction.atomic():
            response = super().set_password(request, *args, **kwargs)
            blacklist_active_refresh_tokens(request.user)
            return response

    @extend_schema(
        summary='Confirm password reset',
        description=(
            'Sets a new password using the password-reset confirmation data. '
            'All active refresh tokens belonging to the user are blacklisted '
            'after a successful password reset.'
        ),
        responses={
            204: OpenApiResponse(
                description='Password reset successfully.'
            ),
            400: OpenApiResponse(
                description='Invalid reset data or password validation failed.'
            ),
        },
    )
    @action(['post'], detail=False)
    def reset_password_confirm(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.user
        with transaction.atomic():
            response = super().reset_password_confirm(request, *args, **kwargs)
            blacklist_active_refresh_tokens(user)
            return response

    @extend_schema(
        methods=['GET'],
        tags=['Accounts'],
        summary='Retrieve my profile',
        description='Returns the profile of the currently authenticated user.',
        responses={
            200: UserProfileSerializer,
            401: OpenApiResponse(description='Authentication credentials were not provided or are invalid.'),
        },
    )
    @extend_schema(
        methods=['PATCH'],
        tags=['Accounts'],
        summary='Update my profile',
        description=(
            'Partially updates the profile of the currently authenticated user. '
            'Supports JSON and multipart form data for avatar uploads. '
            'Username and email cannot be changed through this endpoint.'
        ),
        request=UserProfileSerializer,
        responses={
            200: UserProfileSerializer,
            400: OpenApiResponse(description='Submitted profile data is invalid.'),
            401: OpenApiResponse(description='Authentication credentials were not provided or are invalid.'),
        },
    )
    @action(
        detail=False,
        methods=['get', 'patch'],
        url_path='me/profile',
        permission_classes=[IsAuthenticated],
    )
    def profile(self, request):
        profile = request.user.profile

        if request.method == 'GET':
            serializer = UserProfileSerializer(profile)
            return Response(serializer.data)

        serializer = UserProfileSerializer(
            profile,
            data=request.data,
            partial=True,
        )
        serializer.is_valid(raise_exception=True)
        serializer.save()

        return Response(serializer.data, status=status.HTTP_200_OK)