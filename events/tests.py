from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.db import connection
from django.test.utils import CaptureQueriesContext
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APITestCase

from .models import Category, Event, Registration

User = get_user_model()


class BaseEventTest(APITestCase):
    @classmethod
    def setUpTestData(cls):
        cls.organizer = User.objects.create_user("org@eventhub.com", "Str0ng!pass", is_organizer=True)
        cls.other = User.objects.create_user("other@eventhub.com", "Str0ng!pass")
        cls.web = Category.objects.create(name="Web Development", slug="web-dev")
        cls.ai = Category.objects.create(name="AI", slug="ai")
        start = timezone.now() + timedelta(days=10)
        cls.start, cls.end = start, start + timedelta(hours=6)

    def make_event(self, title, category, price, capacity=10, **kw):
        return Event.objects.create(
            title=title, category=category, organizer=self.organizer, price=Decimal(price),
            max_capacity=capacity, venue="Hall A", start_date=self.start, end_date=self.end, **kw
        )

    def payload(self, **overrides):
        data = {
            "title": "PyCon Mini", "description": "Talks", "category_id": self.web.id,
            "venue": "Hall B", "start_date": self.start.isoformat(),
            "end_date": self.end.isoformat(), "price": "49.99", "max_capacity": 100,
        }
        data.update(overrides)
        return data


class ORMQueryTests(BaseEventTest):
    def test_n_plus_one_resolved(self):
        for i in range(10):
            e = self.make_event(f"Event {i}", self.ai, "100")
            Registration.objects.create(event=e, user=self.other)
        with CaptureQueriesContext(connection) as ctx:
            for e in Event.objects.active_with_details():
                _ = (e.category.slug, e.organizer.email, e.attendee_count, list(e.attendees.all()))
        self.assertEqual(len(ctx), 2)

    def test_q_price_under_50_or_web_dev(self):
        cheap = self.make_event("Cheap AI", self.ai, "20.00")
        webdev = self.make_event("Pricey Web", self.web, "500.00")
        self.make_event("Pricey AI", self.ai, "50.00")  # exactly 50 -> excluded
        self.assertEqual(set(Event.objects.affordable_or_web_dev()), {cheap, webdev})

    def test_f_over_capacity(self):
        full = self.make_event("Overbooked", self.ai, "10", capacity=1)
        ok = self.make_event("Roomy", self.ai, "10", capacity=5)
        u3 = User.objects.create_user("u3@eventhub.com", "x")
        for u in (self.organizer, self.other, u3):
            Registration.objects.create(event=full, user=u)
        Registration.objects.create(event=ok, user=self.other)
        self.assertEqual(list(Event.objects.over_capacity()), [full])


class EventAPITests(BaseEventTest):
    def setUp(self):
        self.event = self.make_event("Django Day", self.web, "120.00")

    def test_list_200_and_filter(self):
        self.make_event("Hidden", self.web, "1", is_active=False)
        self.make_event("AI Day", self.ai, "10.00")
        r = self.client.get("/api/events/")
        self.assertEqual(r.status_code, status.HTTP_200_OK)
        self.assertEqual(r.data["count"], 2)  # inactive excluded
        r = self.client.get("/api/events/?category=ai")
        self.assertEqual([e["title"] for e in r.data["results"]], ["AI Day"])
        r = self.client.get("/api/events/?max_price=50")
        self.assertEqual(r.data["count"], 1)

    def test_list_query_count_is_constant(self):
        for i in range(8):
            self.make_event(f"Bulk {i}", self.ai, "10")
        with CaptureQueriesContext(connection) as ctx:
            self.client.get("/api/events/")
        self.assertLessEqual(len(ctx), 3)  # count + events + attendees prefetch

    def test_retrieve_200_and_404(self):
        r = self.client.get(f"/api/events/{self.event.slug}/")
        self.assertEqual(r.status_code, status.HTTP_200_OK)
        self.assertEqual(r.data["category"]["slug"], "web-dev")
        self.assertEqual(r.data["organizer"]["email"], "org@eventhub.com")
        r = self.client.get("/api/events/does-not-exist/")
        self.assertEqual(r.status_code, status.HTTP_404_NOT_FOUND)

    def test_create_201_400_401(self):
        r = self.client.post("/api/events/", self.payload(), format="json")
        self.assertEqual(r.status_code, status.HTTP_401_UNAUTHORIZED)
        self.client.force_authenticate(self.organizer)
        r = self.client.post("/api/events/", self.payload(), format="json")
        self.assertEqual(r.status_code, status.HTTP_201_CREATED)
        self.assertEqual(r.data["slug"], "pycon-mini")
        self.assertEqual(r.data["organizer"]["email"], "org@eventhub.com")
        bad = self.payload(price="-5", end_date=(self.start - timedelta(days=1)).isoformat())
        r = self.client.post("/api/events/", bad, format="json")
        self.assertEqual(r.status_code, status.HTTP_400_BAD_REQUEST)
        r = self.client.post("/api/events/", {"title": "x"}, format="json")
        self.assertEqual(r.status_code, status.HTTP_400_BAD_REQUEST)

    def test_update_put_patch(self):
        self.client.force_authenticate(self.organizer)
        url = f"/api/events/{self.event.slug}/"
        r = self.client.put(url, self.payload(title="Django Day v2"), format="json")
        self.assertEqual(r.status_code, status.HTTP_200_OK)
        self.assertEqual(r.data["title"], "Django Day v2")
        r = self.client.patch(url, {"price": "25.00"}, format="json")
        self.assertEqual(r.status_code, status.HTTP_200_OK)
        self.assertEqual(r.data["price"], "25.00")
        r = self.client.patch(url, {"max_capacity": 0}, format="json")
        self.assertEqual(r.status_code, status.HTTP_400_BAD_REQUEST)
        r = self.client.patch("/api/events/missing/", {"price": "1"}, format="json")
        self.assertEqual(r.status_code, status.HTTP_404_NOT_FOUND)

    def test_only_organizer_can_modify(self):
        self.client.force_authenticate(self.other)
        r = self.client.patch(f"/api/events/{self.event.slug}/", {"price": "1"}, format="json")
        self.assertEqual(r.status_code, status.HTTP_403_FORBIDDEN)

    def test_delete_204_then_404(self):
        self.client.force_authenticate(self.organizer)
        url = f"/api/events/{self.event.slug}/"
        self.assertEqual(self.client.delete(url).status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(self.client.delete(url).status_code, status.HTTP_404_NOT_FOUND)

    def test_register_flow(self):
        self.event.max_capacity = 1
        self.event.save()
        url = f"/api/events/{self.event.slug}/register/"
        self.client.force_authenticate(self.other)
        self.assertEqual(self.client.post(url).status_code, status.HTTP_201_CREATED)
        self.assertEqual(self.client.post(url).status_code, status.HTTP_400_BAD_REQUEST)  # full/dup
        r = self.client.get(f"/api/events/{self.event.slug}/attendees/")
        self.assertEqual(r.data[0]["email"], "other@eventhub.com")
        self.assertEqual(self.client.delete(url).status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(self.client.delete(url).status_code, status.HTTP_404_NOT_FOUND)

    def test_affordable_and_over_capacity_endpoints(self):
        self.make_event("Cheap AI", self.ai, "5.00")
        self.make_event("Pricey AI", self.ai, "500.00")
        r = self.client.get("/api/events/affordable/")
        self.assertEqual({e["title"] for e in r.data["results"]}, {"Django Day", "Cheap AI"})
        r = self.client.get("/api/events/over-capacity/")
        self.assertEqual(r.status_code, status.HTTP_200_OK)
        self.assertEqual(r.data["count"], 0)


class CategoryAPITests(BaseEventTest):
    def test_category_permissions(self):
        self.assertEqual(self.client.get("/api/categories/").status_code, 200)
        self.client.force_authenticate(self.other)
        r = self.client.post("/api/categories/", {"name": "Security"}, format="json")
        self.assertEqual(r.status_code, status.HTTP_403_FORBIDDEN)
        admin = User.objects.create_superuser("admin@x.com", "Str0ng!pass")
        self.client.force_authenticate(admin)
        r = self.client.post("/api/categories/", {"name": "Security"}, format="json")
        self.assertEqual(r.status_code, status.HTTP_201_CREATED)
        self.assertEqual(r.data["slug"], "security")
