# urls.py (main project urls)
from django.contrib import admin
from django.urls import path, include  # include is important
from django.http import HttpResponse
from django.views.decorators.cache import cache_control



@cache_control(max_age=86400)
def favicon(request):
    return HttpResponse(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">'
        '<text y=".9em" font-size="90">🌐</text></svg>',
        content_type="image/svg+xml"
    )

    

urlpatterns = [
    path('admin/', admin.site.urls),
    path('stock/', include('stock.urls')),  # <--- add this
    path('work_order/', include('work_order.urls')),  # <--- add this
    path('switch_monitor/', include('switch_monitoring.urls')),  # <--- add this
    path('fiber_survey/', include('fiber_survey.urls')),  # <--- add this
    path('', include('home.urls')),  # <--- add this
    path('favicon.ico', favicon),
    path('home/', include('home.urls')),  # <--- add this
    
]