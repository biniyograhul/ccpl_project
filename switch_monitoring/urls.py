
# urls.py (in your switch_monitoring app)
from django.urls import path
from . import views

urlpatterns = [
    path('topology/', views.network_topology_view, name='network_topology'),
    path('api/topology/', views.network_topology_api, name='topology_api'),  # Make sure this exists!
]