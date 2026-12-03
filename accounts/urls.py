from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .views import LogoutView, UserViewSet

router = DefaultRouter()
router.register('users', UserViewSet)

urlpatterns = [
    path('jwt/logout/', LogoutView.as_view(), name='jwt-logout'),
    path('', include(router.urls)),
]
