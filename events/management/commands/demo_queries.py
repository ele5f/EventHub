"""
python manage.py demo_queries

Prints the Task 3 queries and the number of SQL queries each approach costs,
so the N+1 fix can be shown side by side.
"""
from django.core.management.base import BaseCommand
from django.db import connection, reset_queries
from django.test.utils import CaptureQueriesContext

from events.models import Event


class Command(BaseCommand):
    help = "Demonstrate the N+1 fix and the Q / F expression queries."

    def handle(self, *args, **options):
        out = self.stdout.write

        out(self.style.MIGRATE_HEADING("\n1) N+1 problem - naive query"))
        with CaptureQueriesContext(connection) as naive:
            for e in Event.objects.filter(is_active=True):
                _ = (e.category.name, e.organizer.email, e.attendees.count())
        out(f"   Event.objects.filter(is_active=True) -> {len(naive)} SQL queries")

        out(self.style.MIGRATE_HEADING("\n2) Optimised - Event.objects.active_with_details()"))
        with CaptureQueriesContext(connection) as tuned:
            for e in Event.objects.active_with_details():
                _ = (e.category.name, e.organizer.email, e.attendee_count, list(e.attendees.all()))
        out(f"   select_related + prefetch_related + annotate -> {len(tuned)} SQL queries")
        for q in tuned.captured_queries:
            out(f"     SQL: {q['sql'][:160]}...")

        out(self.style.MIGRATE_HEADING("\n3) Q objects: price < $50.00 OR category slug = 'web-dev'"))
        qs = Event.objects.affordable_or_web_dev()
        out(f"   SQL: {qs.query}")
        for e in qs.select_related("category"):
            out(f"   - {e.title:<28} ${e.price:>7}  [{e.category.slug}]")

        out(self.style.MIGRATE_HEADING("\n4) F expressions: registered attendees > max_capacity"))
        qs = Event.objects.over_capacity()
        out(f"   SQL: {qs.query}")
        for e in qs:
            out(f"   - {e.title:<28} registered={e.registered} capacity={e.max_capacity}")
        out("")
