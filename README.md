# EventHub Backend Service

A Django 5.2 + Django REST Framework backend for EventHub, a platform for tech conferences and webinars. It serves lightweight JSON APIs to the iOS/Android apps and React frontends.

| Task | What was built | Where |
|---|---|---|
| 1. Setup & Git | Virtual env, `requirements.txt`, two apps (`accounts`, `events`), `.gitignore`, history committed in stages | repo root |
| 2. Custom user & models | Email-based `User` (`AbstractBaseUser`, `USERNAME_FIELD = "email"`, no username), plus `Category`, `Event` and `Registration` (an M2M through table) | `accounts/models.py`, `events/models.py` |
| 3. ORM tuning | Custom `EventManager` / `EventQuerySet`: the N+1 fix (`select_related` + `prefetch_related` + `annotate`), a **Q** query (price < $50 OR slug `web-dev`) and an **F** query (attendees > `max_capacity`) | `events/managers.py` |
| 4. DRF API | ViewSets with filtering, search, ordering, pagination and token auth, plus permissions so only an event's organizer can edit it | `events/views.py`, `events/serializers.py`, `events/filters.py`, `*/urls.py` |
| 5. Postman | 29 requests with test scripts covering 200/201/204/400/401/404 | `EventHub_API_Tests.postman_collection.json` |

## Quick start

```powershell
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_data        # demo users, categories, events
python manage.py runserver
```

Demo accounts (all use the password `EventHub@2026`, for local demo only):
- `admin@eventhub.com` is the superuser (`/admin/`)
- `organizer@eventhub.com` is the organizer used by the Postman collection
- `attendee1@eventhub.com` to `attendee6@eventhub.com`

## Task 3: the ORM queries

```python
# N+1 fix: 2 SQL queries in total instead of 1 + 3N
Event.objects.active_with_details()
#   = filter(is_active=True)
#     .select_related("category", "organizer")      # JOIN
#     .prefetch_related("attendees")                # 1 extra query
#     .annotate(attendee_count=Count("attendees"))  # counted in SQL

# Q objects: price < $50.00 OR category slug = 'web-dev'
Event.objects.filter(Q(price__lt=Decimal("50.00")) | Q(category__slug="web-dev"))

# F expressions: registered attendees exceed max_capacity
Event.objects.annotate(registered=Count("attendees")).filter(registered__gt=F("max_capacity"))
```

Run `python manage.py demo_queries` to print the SQL and query counts. On the seed data the naive loop costs **19 queries** and the optimised one costs **2**.

## API endpoints

Base URL: `http://127.0.0.1:8000`. Send `Authorization: Token <token>` on any write request.

| Method | Endpoint | Description | Codes |
|---|---|---|---|
| POST | `/api/auth/register/` | Register with email and password, returns a token | 201, 400 |
| POST | `/api/auth/login/` | Log in with **email** and password, returns a token | 200, 400 |
| GET | `/api/auth/me/` | Current user | 200, 401 |
| GET | `/api/events/` | List active events (paginated) | 200 |
| POST | `/api/events/` | Create an event (organizer = you) | 201, 400, 401 |
| GET | `/api/events/{slug}/` | Event detail | 200, 404 |
| PUT/PATCH | `/api/events/{slug}/` | Update (organizer only) | 200, 400, 403, 404 |
| DELETE | `/api/events/{slug}/` | Delete (organizer only) | 204, 403, 404 |
| POST/DELETE | `/api/events/{slug}/register/` | Register for an event or cancel | 201, 400 / 204, 404 |
| GET | `/api/events/{slug}/attendees/` | Attendee list | 200 |
| GET | `/api/events/affordable/` | Q query: < $50 OR web-dev | 200 |
| GET | `/api/events/over-capacity/` | F query: attendees > capacity | 200 |
| GET/POST/PUT/PATCH/DELETE | `/api/categories/` and `/api/categories/{slug}/` | Category CRUD (writes need staff) | 200, 201, 204, 400, 403, 404 |

Filters: `?category=web-dev`, `?min_price=10&max_price=100`, `?event_type=webinar`, `?is_online=true`, `?start_after=2027-01-01`, `?organizer=organizer@eventhub.com`, `?search=django`, `?ordering=-price`, `?page=2`.

## Tests

```powershell
python manage.py test
```

The suite has 17 tests. They cover email auth, the N+1 query count (asserted to be exactly 2), the Q and F queries, and every CRUD status code.

## Postman

1. Run `python manage.py seed_data`, then start the server.
2. Import `EventHub_API_Tests.postman_collection.json` into Postman.
3. Run the whole collection with the Collection Runner. The login request saves `{{token}}` and the create request saves `{{eventSlug}}`, so the requests must run in order.

## Project structure

```
eventhub/          settings, root urls
accounts/          email-based User, register/login/me API
events/
  models.py        Category, Event, Registration
  managers.py      EventQuerySet / EventManager (Task 3)
  serializers.py   list / detail / registration serializers
  views.py         EventViewSet, CategoryViewSet
  filters.py       django-filter FilterSet
  permissions.py   IsOrganizerOrReadOnly, IsStaffOrReadOnly
  management/commands/  seed_data, demo_queries
```
