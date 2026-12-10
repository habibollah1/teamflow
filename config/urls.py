from django.contrib import admin
from django.urls import path, include
from django.conf import settings
from django.conf.urls.static import static

from drf_spectacular.views import (
    SpectacularAPIView,
    SpectacularSwaggerView,
    SpectacularRedocView,
)

from accounts.jwt_views import (
    TeamFlowTokenObtainPairView,
    TeamFlowTokenRefreshView,
    TeamFlowTokenVerifyView,
)


urlpatterns = [
    path('admin/', admin.site.urls),

    # Authentication
    path('auth/', include('accounts.urls')),
    path(
        'auth/jwt/create/',
        TeamFlowTokenObtainPairView.as_view(),
        name='jwt-create',
    ),
    path(
        'auth/jwt/refresh/',
        TeamFlowTokenRefreshView.as_view(),
        name='jwt-refresh',
    ),
    path(
        'auth/jwt/verify/',
        TeamFlowTokenVerifyView.as_view(),
        name='jwt-verify',
    ),

    # API
    path('api/workspaces/', include('workspaces.urls')),
    path('api/', include('projects.urls')),
    path('api/', include('tasks.urls')),
    path('api/notifications/', include('notifications.urls')),
    path('api/', include('attachments.urls')),

    # API Documentation
    path('api/schema/', SpectacularAPIView.as_view(), name='schema'),
    path(
        'api/docs/',
        SpectacularSwaggerView.as_view(url_name='schema'),
        name='swagger-ui',
    ),
    path(
        'api/redoc/',
        SpectacularRedocView.as_view(url_name='schema'),
        name='redoc',
    ),
]

if settings.DEBUG:
    urlpatterns += static(
        settings.MEDIA_URL,
        document_root=settings.MEDIA_ROOT,
    )

if settings.DEBUG:
    from debug_toolbar.toolbar import debug_toolbar_urls

    urlpatterns += debug_toolbar_urls()
