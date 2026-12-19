from rest_framework.routers import DefaultRouter

from .views import CategoryViewSet, EventViewSet

router = DefaultRouter()
router.register("events", EventViewSet, basename="event")
router.register("categories", CategoryViewSet, basename="category")

urlpatterns = router.urls
