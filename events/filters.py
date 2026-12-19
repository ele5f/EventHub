import django_filters

from .models import Event


class EventFilter(django_filters.FilterSet):
    """
    Query-string filters for mobile/React clients, e.g.

        /api/events/?category=web-dev&min_price=10&max_price=100
        /api/events/?start_after=2027-01-01&event_type=webinar&is_online=true
    """

    category = django_filters.CharFilter(field_name="category__slug", lookup_expr="iexact")
    organizer = django_filters.CharFilter(field_name="organizer__email", lookup_expr="iexact")
    min_price = django_filters.NumberFilter(field_name="price", lookup_expr="gte")
    max_price = django_filters.NumberFilter(field_name="price", lookup_expr="lte")
    start_after = django_filters.DateFilter(field_name="start_date", lookup_expr="date__gte")
    start_before = django_filters.DateFilter(field_name="start_date", lookup_expr="date__lte")
    title = django_filters.CharFilter(field_name="title", lookup_expr="icontains")

    class Meta:
        model = Event
        fields = ["category", "organizer", "event_type", "is_online", "is_active",
                  "min_price", "max_price", "start_after", "start_before", "title"]
