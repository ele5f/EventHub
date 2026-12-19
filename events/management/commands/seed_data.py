"""python manage.py seed_data  -> demo categories, users, events and registrations."""
from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from events.models import Category, Event, Registration

User = get_user_model()
DEMO_PASSWORD = "EventHub@2026"  # demo-only credential, documented in README


class Command(BaseCommand):
    help = "Populate the database with demo EventHub data."

    @transaction.atomic
    def handle(self, *args, **options):
        if not User.objects.filter(email="admin@eventhub.com").exists():
            User.objects.create_superuser("admin@eventhub.com", DEMO_PASSWORD, first_name="Admin")

        organizer, _ = User.objects.get_or_create(
            email="organizer@eventhub.com",
            defaults={"first_name": "Olivia", "last_name": "Organizer", "is_organizer": True},
        )
        organizer.set_password(DEMO_PASSWORD)
        organizer.save()

        attendees = []
        for i in range(1, 7):
            u, created = User.objects.get_or_create(
                email=f"attendee{i}@eventhub.com", defaults={"first_name": f"Attendee{i}"}
            )
            if created:
                u.set_password(DEMO_PASSWORD)
                u.save()
            attendees.append(u)

        cats = {}
        for name, slug in [("Web Development", "web-dev"), ("Artificial Intelligence", "ai"),
                           ("Cloud & DevOps", "cloud-devops"), ("Mobile", "mobile")]:
            cats[slug], _ = Category.objects.get_or_create(slug=slug, defaults={"name": name})

        now = timezone.now()
        specs = [
            # title, category, price, capacity, n_registered, online
            ("Django Deep Dive 2027", "web-dev", "120.00", 100, 4, False),
            ("React Summit Online", "web-dev", "0.00", 500, 3, True),
            ("AI for Backend Engineers", "ai", "35.00", 50, 2, True),
            ("LLM Ops Conference", "ai", "299.00", 3, 5, False),       # over capacity
            ("Kubernetes Bootcamp", "cloud-devops", "75.00", 2, 3, False),  # over capacity
            ("Flutter Meetup", "mobile", "15.00", 40, 1, False),
        ]
        for idx, (title, cat, price, cap, n_reg, online) in enumerate(specs):
            start = now + timedelta(days=14 * (idx + 1))
            event, _ = Event.objects.update_or_create(
                title=title,
                defaults=dict(
                    description=f"{title} - hands-on sessions and talks.",
                    category=cats[cat], organizer=organizer, price=Decimal(price),
                    max_capacity=cap, is_online=online,
                    venue="" if online else "EventHub Convention Centre",
                    start_date=start, end_date=start + timedelta(hours=8),
                    event_type=Event.EventType.WEBINAR if online else Event.EventType.CONFERENCE,
                ),
            )
            # Seed data deliberately bypasses the API capacity check so that the
            # over-capacity query has rows to find (e.g. capacity was cut later).
            for user in attendees[:n_reg]:
                Registration.objects.get_or_create(event=event, user=user)

        self.stdout.write(self.style.SUCCESS(
            f"Seeded {Category.objects.count()} categories, {Event.objects.count()} events, "
            f"{User.objects.count()} users. Demo password: {DEMO_PASSWORD}"
        ))
