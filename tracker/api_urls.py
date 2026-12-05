from django.urls import include, path
from rest_framework.routers import DefaultRouter

from .api_views import (
    AlcoholReferenceViewSet,
    ConsumptionEntryDetailView,
    ConsumptionEntryListCreateView,
)

router = DefaultRouter()
router.register("beverages", AlcoholReferenceViewSet, basename="beverage")

urlpatterns = [
    path("", include(router.urls)),
    path("consumptions/", ConsumptionEntryListCreateView.as_view(), name="consumption-list"),
    path(
        "consumptions/<int:pk>/",
        ConsumptionEntryDetailView.as_view(),
        name="consumption-detail",
    ),
]
