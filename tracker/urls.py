from django.urls import path

from . import views

app_name = "tracker"

urlpatterns = [
    path("", views.home, name="home"),
    path("research/", views.research_dashboard, name="research-dashboard"),
    path(
        "research/consent/",
        views.update_research_consent,
        name="research-consent",
    ),
]
