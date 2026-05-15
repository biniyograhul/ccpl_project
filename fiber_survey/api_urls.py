from django.urls import path
from .api_views import (
    FiberSurveyListCreateAPIView,
    FiberSurveyRetrieveUpdateAPIView,
)

urlpatterns = [
    path("fiber-surveys/", FiberSurveyListCreateAPIView.as_view(), name="fiber_survey_list_create"),
    path("fiber-surveys/<int:pk>/", FiberSurveyRetrieveUpdateAPIView.as_view(), name="fiber_survey_detail"),
]