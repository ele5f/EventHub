# EventHub Backend

Backend for the EventHub practical (conference / webinar platform). Made with Django 5.2 and Django REST Framework.

## What it does

- Users log in with email instead of username (custom user model in `accounts/models.py`)
- Events, categories and registrations (`events/models.py`)
- Fixed the N+1 problem when loading events with their category and organizer using `select_related` and `prefetch_related` (`events/managers.py`)
- Query with Q objects: events cheaper than $50 or in the `web-dev` category
- Query with F expressions: events that have more attendees than `max_capacity`
- REST API to list, create, update, delete and filter events
- Postman collection to test the API

## How to run

```
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py seed_data
python manage.py runserver
```

`seed_data` adds some test data. All the test accounts use the password `EventHub@2026`:
- admin@eventhub.com (superuser)
- organizer@eventhub.com
- attendee1@eventhub.com ... attendee6@eventhub.com

To see the N+1 fix and the Q/F queries run:

```
python manage.py demo_queries
```

Without the fix it takes 19 queries, with the fix only 2.

## API

Login first with `POST /api/auth/login/` (email + password). It gives you a token. For POST/PUT/PATCH/DELETE send it in the header like this: `Authorization: Token <token>`

Auth:
- `POST /api/auth/register/`
- `POST /api/auth/login/`
- `GET /api/auth/me/`

Events:
- `GET /api/events/` list events
- `POST /api/events/` create event
- `GET /api/events/<slug>/` event details
- `PUT/PATCH /api/events/<slug>/` update event (only the organizer)
- `DELETE /api/events/<slug>/` delete event
- `POST /api/events/<slug>/register/` register for an event (DELETE to cancel)
- `GET /api/events/<slug>/attendees/`
- `GET /api/events/affordable/` the Q query
- `GET /api/events/over-capacity/` the F query

Categories: `/api/categories/` (only admin can add or edit)

Some filters you can use: `?category=web-dev`, `?max_price=100`, `?search=django`, `?ordering=-price`

## Testing

Run the tests:

```
python manage.py test
```

For Postman, import `EventHub_API_Tests.postman_collection.json` and run the whole collection in order. Run the server and `seed_data` before that. The login request saves the token automatically.
