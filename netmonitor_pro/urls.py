from django.contrib import admin
from django.urls import path, include
from django.contrib.auth import views as auth_views
from accounts.views import (
    DashboardView, ReportListView, ExportReportCSV,
    SystemSettingsView, NtpProbeAPIView, WallboardView, ApiTokenView,
    UserListView, UserCreateView, UserUpdateView, UserDeleteView,
)

urlpatterns = [
    path('admin/', admin.site.urls),

    # Auth
    path('login/', auth_views.LoginView.as_view(template_name='accounts/login.html'), name='login'),
    path('logout/', auth_views.LogoutView.as_view(), name='logout'),

    # Dashboard
    path('', DashboardView.as_view(), name='dashboard'),

    # Apps
    path('devices/', include('devices.urls')),
    path('sensors/', include('monitoring.urls')),
    path('alerts/', include('alerts.urls')),

    # Reports
    path('reports/', ReportListView.as_view(), name='report_list'),
    path('reports/export/', ExportReportCSV.as_view(), name='export_report_csv'),

    # System settings
    path('settings/', SystemSettingsView.as_view(), name='settings'),
    path('settings/ntp-probe/', NtpProbeAPIView.as_view(), name='ntp_probe_api'),

    # Wallboard / kiosk
    path('wallboard/', WallboardView.as_view(), name='wallboard'),

    # API token management
    path('settings/api-token/', ApiTokenView.as_view(), name='api_token'),

    # User management (admin only)
    path('users/', UserListView.as_view(), name='user_list'),
    path('users/create/', UserCreateView.as_view(), name='user_create'),
    path('users/<int:pk>/edit/', UserUpdateView.as_view(), name='user_edit'),
    path('users/<int:pk>/delete/', UserDeleteView.as_view(), name='user_delete'),

    # REST API v1
    path('api/v1/', include('api.urls')),
]
