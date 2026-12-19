"""
Task 4 - RESTful API Engineering with DRF.

Endpoints (all JSON):

    GET    /api/events/                 list active events (filter/search/order/paginate)
    POST   /api/events/                 create an event           -> 201 / 400
    GET    /api/events/{slug}/          retrieve one event        -> 200 / 404
    PUT    /api/events/{slug}/          full update               -> 200 / 400 / 404
    PATCH  /api/events/{slug}/          partial update            -> 200 / 400 / 404
    DELETE /api/events/{slug}/          delete                    -> 204 / 404
    POST   /api/events/{slug}/register/ register current user     -> 201 / 400
    DELETE /api/events/{slug}/register/ cancel registration       -> 204 / 404
    GET    /api/events/{slug}/attendees/   attendee list
    GET    /api/events/affordable/      price < $50 OR category 'web-dev'   (Q objects)
    GET    /api/events/over-capacity/   attendees > max_capacity            (F expressions)

    /api/categories/                    CRUD for categories (writes: staff only)
"""
from django.db import IntegrityError
from django.shortcuts import get_object_or_404
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import IsAuthenticated, IsAuthenticatedOrReadOnly
from rest_framework.response import Response

from .filters import EventFilter
from .models import Category, Event, Registration
from .permissions import IsOrganizerOrReadOnly, IsStaffOrReadOnly
from .serializers import (
    CategorySerializer,
    EventDetailSerializer,
    EventListSerializer,
    OrganizerSerializer,
    RegistrationSerializer,
)


class CategoryViewSet(viewsets.ModelViewSet):
    queryset = Category.objects.all()
    serializer_class = CategorySerializer
    permission_classes = [IsStaffOrReadOnly]
    lookup_field = "slug"
    search_fields = ["name", "description"]
    ordering_fields = ["name"]


class EventViewSet(viewsets.ModelViewSet):
    permission_classes = [IsAuthenticatedOrReadOnly, IsOrganizerOrReadOnly]
    lookup_field = "slug"
    filterset_class = EventFilter
    search_fields = ["title", "description", "venue", "category__name"]
    ordering_fields = ["start_date", "price", "title", "max_capacity", "attendee_count"]
    ordering = ["start_date"]

    def get_queryset(self):
        # N+1 fix: category + organizer JOINed, attendees prefetched, count annotated.
        qs = Event.objects.with_related()
        # Public listing only shows active events; the organizer can still reach
        # their own inactive events through the detail endpoints.
        if self.action == "list":
            qs = qs.active()
        return qs

    def get_serializer_class(self):
        if self.action in ("list", "affordable", "over_capacity"):
            return EventListSerializer
        return EventDetailSerializer

    def perform_create(self, serializer):
        serializer.save(organizer=self.request.user)

    def _refreshed(self, instance):
        """Re-fetch with annotations so the response carries attendee_count."""
        return self.get_queryset().get(pk=instance.pk)

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform_create(serializer)
        data = self.get_serializer(self._refreshed(serializer.instance)).data
        return Response(data, status=status.HTTP_201_CREATED)

    def update(self, request, *args, **kwargs):
        partial = kwargs.pop("partial", False)
        instance = self.get_object()
        serializer = self.get_serializer(instance, data=request.data, partial=partial)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(self.get_serializer(self._refreshed(instance)).data)

    # ---- Task 3 queries exposed as endpoints --------------------------------
    @action(detail=False, methods=["get"])
    def affordable(self, request):
        """Events priced under $50.00 OR in the 'web-dev' category (Q objects)."""
        qs = self.filter_queryset(
            Event.objects.active().affordable_or_web_dev().with_related()
        )
        page = self.paginate_queryset(qs)
        return self.get_paginated_response(self.get_serializer(page, many=True).data)

    @action(detail=False, methods=["get"], url_path="over-capacity")
    def over_capacity(self, request):
        """Events whose registered attendees exceed max_capacity (F expressions)."""
        qs = self.filter_queryset(Event.objects.over_capacity().with_related())
        page = self.paginate_queryset(qs)
        return self.get_paginated_response(self.get_serializer(page, many=True).data)

    # ---- Registration -------------------------------------------------------
    @action(detail=True, methods=["post", "delete"], permission_classes=[IsAuthenticated])
    def register(self, request, slug=None):
        event = get_object_or_404(Event.objects.with_related(), slug=slug)

        if request.method == "DELETE":
            deleted, _ = Registration.objects.filter(event=event, user=request.user).delete()
            if not deleted:
                return Response({"detail": "You are not registered for this event."},
                                status=status.HTTP_404_NOT_FOUND)
            return Response(status=status.HTTP_204_NO_CONTENT)

        if not event.is_active:
            return Response({"detail": "This event is not open for registration."},
                            status=status.HTTP_400_BAD_REQUEST)
        if event.attendee_count >= event.max_capacity:
            return Response({"detail": "This event is fully booked."},
                            status=status.HTTP_400_BAD_REQUEST)
        try:
            registration = Registration.objects.create(event=event, user=request.user)
        except IntegrityError:
            return Response({"detail": "You are already registered for this event."},
                            status=status.HTTP_400_BAD_REQUEST)
        return Response(RegistrationSerializer(registration).data, status=status.HTTP_201_CREATED)

    @action(detail=True, methods=["get"])
    def attendees(self, request, slug=None):
        event = self.get_object()  # attendees already prefetched by get_queryset()
        return Response(OrganizerSerializer(event.attendees.all(), many=True).data)
