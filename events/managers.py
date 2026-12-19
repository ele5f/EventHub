"""
Task 3 - ORM Performance Tuning & Complex Queries.

All optimised / business-logic queries for events live here, in a custom
QuerySet exposed through a custom Manager (`Event.objects`), so views,
serializers and the shell all share the same tuned queries.
"""
from decimal import Decimal

from django.db import models
from django.db.models import Count, F, Q


class EventQuerySet(models.QuerySet):

    # ------------------------------------------------------------------
    # N+1 fix
    # ------------------------------------------------------------------
    def with_related(self):
        """
        Resolve the N+1 bottleneck.

        Without this, serialising N events runs 1 query for the events plus
        N queries for `event.category` plus N queries for `event.organizer`
        (and N more for attendees) -> 1 + 3N queries.

        * select_related()  -> SQL JOIN for the forward FKs (category,
          organizer) so they arrive in the SAME query as the events.
        * prefetch_related() -> ONE extra query for the many-to-many
          attendee list, joined in Python.
        * annotate(Count)   -> attendee count computed in SQL instead of a
          COUNT(*) per row.

        Result: a constant 2 queries regardless of how many events exist.
        """
        return (
            self.select_related("category", "organizer")
            .prefetch_related("attendees")
            .annotate(attendee_count=Count("attendees", distinct=True))
        )

    def active(self):
        return self.filter(is_active=True)

    def active_with_details(self):
        """All active events with category + organizer details (2 queries total)."""
        return self.active().with_related()

    # ------------------------------------------------------------------
    # Advanced lookups with Q objects and F expressions
    # ------------------------------------------------------------------
    def affordable_or_web_dev(self, max_price=Decimal("50.00"), slug="web-dev"):
        """
        Q objects: events where price < $50.00 OR the category slug is 'web-dev'.

        SQL:  WHERE (price < 50.00 OR category.slug = 'web-dev')
        """
        return self.filter(Q(price__lt=max_price) | Q(category__slug=slug))

    def over_capacity(self):
        """
        F expressions: events whose registered attendees exceed max_capacity.

        The attendee count is aggregated in the database, then compared with
        the *same row's* max_capacity column via F() - no Python loop.

        SQL:  ... GROUP BY event.id HAVING COUNT(attendees) > event.max_capacity
        """
        return (
            self.annotate(registered=Count("attendees", distinct=True))
            .filter(registered__gt=F("max_capacity"))
        )

    def with_seats_left(self):
        """Annotate remaining seats with an F expression (max_capacity - registered)."""
        return self.annotate(
            registered=Count("attendees", distinct=True)
        ).annotate(seats_left=F("max_capacity") - F("registered"))


class EventManager(models.Manager.from_queryset(EventQuerySet)):
    """Custom manager: Event.objects.active_with_details(), .over_capacity(), ..."""
    pass
