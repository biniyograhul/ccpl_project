from django.urls import path
from . import views

urlpatterns = [
    path("create/", views.survey_create, name="survey_create"),
    path("pdf/<int:pk>/", views.survey_pdf, name="survey_pdf"),
]
