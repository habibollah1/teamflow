from django.db import transaction
from djoser.views import UserViewSet as DjoserUserViewSet
from rest_framework import serializers, status
from rest_framework.decorators import action
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from rest_framework_simplejwt.settings import api_settings as jwt_settings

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

    def post(self, request, *args, **kwargs):
        serializer = LogoutSerializer(data=request.data)
        try:
            serializer.is_valid(raise_exception=True)
        except TokenError as exc:
            raise InvalidToken(exc.args[0]) from exc
        return Response(status=status.HTTP_204_NO_CONTENT)


class UserViewSet(DjoserUserViewSet):
    @action(['post'], detail=False)
    def set_password(self, request, *args, **kwargs):
        with transaction.atomic():
            response = super().set_password(request, *args, **kwargs)
            blacklist_active_refresh_tokens(request.user)
            return response

    @action(['post'], detail=False)
    def reset_password_confirm(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.user
        with transaction.atomic():
            response = super().reset_password_confirm(request, *args, **kwargs)
            blacklist_active_refresh_tokens(user)
            return response
