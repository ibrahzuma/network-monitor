from django.urls import path
from . import views

urlpatterns = [
    path('', views.AlertListView.as_view(), name='alert_list'),
    path('<int:pk>/resolve/', views.AlertResolveView.as_view(), name='alert_resolve'),
    path('settings/', views.AlertSettingsView.as_view(), name='alert_settings'),
    path('settings/<int:pk>/delete/', views.NotificationSettingDeleteView.as_view(), name='notification_delete'),
]
