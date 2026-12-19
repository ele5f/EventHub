from django.contrib.auth import get_user_model
from rest_framework import serializers

from .models import Category, Event, Registration

User = get_user_model()


class OrganizerSerializer(serializers.ModelSerializer):
    full_name = serializers.CharField(source="get_full_name", read_only=True)

    class Meta:
        model = User
        fields = ["id", "email", "full_name"]


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ["id", "name", "slug", "description"]
        read_only_fields = ["id"]
        extra_kwargs = {"slug": {"required": False}}


class EventListSerializer(serializers.ModelSerializer):
    """Compact representation for list endpoints (mobile-friendly payload)."""

    category = CategorySerializer(read_only=True)
    organizer = OrganizerSerializer(read_only=True)
    attendee_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Event
        fields = [
            "id", "title", "slug", "event_type", "category", "organizer",
            "start_date", "end_date", "venue", "is_online", "price",
            "max_capacity", "attendee_count", "is_active",
        ]


class EventDetailSerializer(serializers.ModelSerializer):
    """
    Full representation used for retrieve / create / update.

    Reads return nested category + organizer objects; writes accept a
    `category_id`. The organizer is always the authenticated user.
    """

    category = CategorySerializer(read_only=True)
    category_id = serializers.PrimaryKeyRelatedField(
        queryset=Category.objects.all(), source="category", write_only=True
    )
    organizer = OrganizerSerializer(read_only=True)
    attendees = OrganizerSerializer(many=True, read_only=True)
    attendee_count = serializers.IntegerField(read_only=True)
    seats_left = serializers.SerializerMethodField()

    class Meta:
        model = Event
        fields = [
            "id", "title", "slug", "description", "event_type",
            "category", "category_id", "organizer",
            "venue", "is_online", "start_date", "end_date",
            "price", "max_capacity", "attendee_count", "seats_left", "attendees",
            "is_active", "created_at", "updated_at",
        ]
        read_only_fields = ["id", "slug", "created_at", "updated_at"]

    def get_seats_left(self, obj):
        count = getattr(obj, "attendee_count", None)
        if count is None:
            count = obj.attendees.count()
        return max(obj.max_capacity - count, 0)

    def validate_title(self, value):
        if len(value.strip()) < 3:
            raise serializers.ValidationError("Title must be at least 3 characters long.")
        return value.strip()

    def validate(self, attrs):
        start = attrs.get("start_date", getattr(self.instance, "start_date", None))
        end = attrs.get("end_date", getattr(self.instance, "end_date", None))
        if start and end and end < start:
            raise serializers.ValidationError({"end_date": "End date must be after the start date."})

        is_online = attrs.get("is_online", getattr(self.instance, "is_online", False))
        venue = attrs.get("venue", getattr(self.instance, "venue", ""))
        if not is_online and not venue:
            raise serializers.ValidationError({"venue": "A venue is required for in-person events."})

        if self.instance and "max_capacity" in attrs:
            registered = self.instance.attendees.count()
            if attrs["max_capacity"] < registered:
                raise serializers.ValidationError({
                    "max_capacity": f"Cannot be lower than the {registered} people already registered."
                })
        return attrs


class RegistrationSerializer(serializers.ModelSerializer):
    user = OrganizerSerializer(read_only=True)
    event = serializers.SlugRelatedField(slug_field="slug", read_only=True)

    class Meta:
        model = Registration
        fields = ["id", "event", "user", "registered_at"]
