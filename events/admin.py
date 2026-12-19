from django.contrib import admin

from .models import Category, Event, Registration


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ["name", "slug"]
    prepopulated_fields = {"slug": ("name",)}
    search_fields = ["name"]


class RegistrationInline(admin.TabularInline):
    model = Registration
    extra = 0
    autocomplete_fields = ["user"]


@admin.register(Event)
class EventAdmin(admin.ModelAdmin):
    list_display = ["title", "category", "organizer", "start_date", "price", "max_capacity", "is_active"]
    list_filter = ["is_active", "event_type", "category"]
    search_fields = ["title", "description"]
    prepopulated_fields = {"slug": ("title",)}
    list_select_related = ["category", "organizer"]  # avoid N+1 in the admin list too
    inlines = [RegistrationInline]


@admin.register(Registration)
class RegistrationAdmin(admin.ModelAdmin):
    list_display = ["event", "user", "registered_at"]
    list_select_related = ["event", "user"]
