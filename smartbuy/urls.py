from django.contrib import admin
from django.urls import path, include
from rest_framework.routers import DefaultRouter
from core.views import (
    dashboard_view,
    CategoryViewSet,
    BrandViewSet,
    ProductViewSet,
    OrderViewSet,
    UserInteractionViewSet,
    AnalyticsRepeatableReadAPIView,
)

router = DefaultRouter()
router.register(r"categories", CategoryViewSet)
router.register(r"brands", BrandViewSet)
router.register(r"products", ProductViewSet)
router.register(r"orders", OrderViewSet)
router.register(r"interactions", UserInteractionViewSet)

urlpatterns = [
    path("admin/", admin.site.urls),
    path("", dashboard_view, name="dashboard"),
    path("api/", include(router.urls)),
    path("api/analytics/", AnalyticsRepeatableReadAPIView.as_view(), name="api-analytics"),
]
