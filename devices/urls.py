from django.urls import path
from . import views

urlpatterns = [
    path('', views.DeviceListView.as_view(), name='device_list'),
    path('topology/', views.TopologyView.as_view(), name='topology'),
    path('map/', views.GeoMapView.as_view(), name='geo_map'),
    path('create/', views.DeviceCreateView.as_view(), name='device_create'),
    path('bulk-delete/', views.DeviceBulkDeleteView.as_view(), name='device_bulk_delete'),
    path('<int:pk>/', views.DeviceDetailView.as_view(), name='device_detail'),
    path('<int:pk>/edit/', views.DeviceUpdateView.as_view(), name='device_edit'),
    path('<int:pk>/clone/', views.DeviceCloneView.as_view(), name='device_clone'),
    path('<int:pk>/delete/', views.DeviceDeleteView.as_view(), name='device_delete'),
    path('groups/create/', views.DeviceGroupCreateView.as_view(), name='device_group_create'),
    path('groups/<int:pk>/edit/', views.DeviceGroupUpdateView.as_view(), name='device_group_edit'),
    path('groups/<int:pk>/delete/', views.DeviceGroupDeleteView.as_view(), name='device_group_delete'),
]
