from rest_framework_simplejwt.views import (
    TokenObtainPairView,
    TokenRefreshView,
    TokenVerifyView,
)
from drf_spectacular.utils import extend_schema, extend_schema_view


@extend_schema_view(
    post=extend_schema(
        summary='Obtain JWT tokens',
        description=(
            'Authenticates a user using username and password '
            'and returns an access token and a refresh token.'
        ),
        tags=['Authentication'],
        auth=[],
    )
)
class TeamFlowTokenObtainPairView(TokenObtainPairView):
    pass


@extend_schema_view(
    post=extend_schema(
        summary='Refresh access token',
        description=(
            'Accepts a valid refresh token and returns a new access token. '
            'If refresh token rotation is enabled, a new refresh token '
            'may also be returned.'
        ),
        tags=['Authentication'],
        auth=[],
    )
)
class TeamFlowTokenRefreshView(TokenRefreshView):
    pass


@extend_schema_view(
    post=extend_schema(
        summary='Verify JWT token',
        description=(
            'Checks whether the submitted JWT token is valid '
            'and has not expired.'
        ),
        tags=['Authentication'],
        auth=[],
    )
)
class TeamFlowTokenVerifyView(TokenVerifyView):
    pass
