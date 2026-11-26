from django.urls import path

from .views import MarkAllNotificationsAsReadView, NotificationListView, NotificationUpdateView


urlpatterns = [
    path('', NotificationListView.as_view(), name='notification-list'),
    path('<int:pk>/', NotificationUpdateView.as_view(), name='notification-update',),
    path('mark-all-as-read/', MarkAllNotificationsAsReadView.as_view(), name='notification-mark-all-as-read',),
]