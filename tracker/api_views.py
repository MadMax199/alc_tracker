from rest_framework import generics, permissions, viewsets

from .models import AlcoholReference, ConsumptionEntry
from .serializers import AlcoholReferenceSerializer, ConsumptionEntrySerializer


class AlcoholReferenceViewSet(viewsets.ReadOnlyModelViewSet):
    queryset = AlcoholReference.objects.all()
    serializer_class = AlcoholReferenceSerializer
    permission_classes = [permissions.IsAuthenticated]


class ConsumptionEntryListCreateView(generics.ListCreateAPIView):
    serializer_class = ConsumptionEntrySerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return ConsumptionEntry.objects.filter(user=self.request.user).select_related(
            "beverage"
        )

    def perform_create(self, serializer):
        serializer.save(user=self.request.user)


class ConsumptionEntryDetailView(generics.RetrieveUpdateDestroyAPIView):
    serializer_class = ConsumptionEntrySerializer
    permission_classes = [permissions.IsAuthenticated]

    def get_queryset(self):
        return ConsumptionEntry.objects.filter(user=self.request.user).select_related(
            "beverage"
        )
