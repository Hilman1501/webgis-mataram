from django.urls import path

from . import views

urlpatterns = [
    path('', views.index, name='index'),
    path('dashboard/', views.index, name='dashboard'),
    path('api/mataram/geojson/', views.api_mataram_geojson, name='api_mataram_geojson'),
    path('api/mataram/statistik/', views.api_mataram_statistik, name='api_mataram_statistik'),
    path('api/mataram/kecamatan/', views.api_mataram_kecamatan, name='api_mataram_kecamatan'),
    path('api/mataram/kecamatan/create/', views.api_kecamatan_create, name='api_kecamatan_create'),
    path('api/mataram/kecamatan/<int:kecamatan_id>/update/', views.api_kecamatan_update, name='api_kecamatan_update'),
    path('api/mataram/kecamatan/<int:kecamatan_id>/delete/', views.api_kecamatan_delete, name='api_kecamatan_delete'),
    path('api/mataram/export-csv/', views.api_mataram_export_csv, name='api_mataram_export_csv'),
    path('api/mataram/export-excel/', views.api_mataram_export_excel, name='api_mataram_export_excel'),
]

