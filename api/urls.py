from django.urls import path, include
from rest_framework.routers import DefaultRouter
from rest_framework.authtoken.views import obtain_auth_token
from . import views

router = DefaultRouter()
router.register('device-groups',      views.DeviceGroupViewSet,        basename='device-group')
router.register('devices',            views.DeviceViewSet,             basename='device')
router.register('sensor-types',       views.SensorTypeViewSet,         basename='sensor-type')
router.register('sensors',            views.SensorViewSet,             basename='sensor')
router.register('sensor-results',     views.SensorResultViewSet,       basename='sensor-result')
router.register('alerts',             views.AlertLogViewSet,           basename='alert')
router.register('maintenance',        views.MaintenanceWindowViewSet,  basename='maintenance')

urlpatterns = [
    path('', include(router.urls)),
    path('auth/token/', obtain_auth_token, name='api_obtain_token'),
    path('auth/', include('rest_framework.urls')),  # browsable API login
]
