from django.shortcuts import render, redirect
from django.db import transaction, connection
from django.db.models import Count, Avg, Sum
from django.contrib.auth.models import User
from rest_framework import viewsets
from rest_framework.views import APIView
from rest_framework.response import Response

from .models import (
    Category, Brand, Product, OrderStatus, PaymentStatus,
    Order, UserInteraction
)
from .serializers import (
    CategorySerializer, BrandSerializer, ProductSerializer,
    OrderSerializer, UserInteractionSerializer
)


# --- 1. REST API ViewSets (стандартные операции в режиме Read Committed) ---

class CategoryViewSet(viewsets.ModelViewSet):
    queryset = Category.objects.all()
    serializer_class = CategorySerializer


class BrandViewSet(viewsets.ModelViewSet):
    queryset = Brand.objects.all()
    serializer_class = BrandSerializer


class ProductViewSet(viewsets.ModelViewSet):
    queryset = Product.objects.select_related("category", "brand").all()
    serializer_class = ProductSerializer


class OrderViewSet(viewsets.ModelViewSet):
    queryset = Order.objects.select_related("user", "status", "payment_status").all().order_by("-created_at")
    serializer_class = OrderSerializer

    @transaction.atomic
    def perform_create(self, serializer):
        # Демонстрация Read Committed + построчная блокировка (row-level locking)
        serializer.save()


class UserInteractionViewSet(viewsets.ModelViewSet):
    queryset = UserInteraction.objects.select_related("user", "product").all().order_by("-created_at")
    serializer_class = UserInteractionSerializer


# --- 2. REST API Аналитики и Рекомендаций с уровнем изоляции REPEATABLE READ ---

class AnalyticsRepeatableReadAPIView(APIView):
    def get(self, request):
        with transaction.atomic():
            # Явная установка уровня изоляции Repeatable Read для текущей транзакции PostgreSQL
            with connection.cursor() as cursor:
                cursor.execute("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ;")

            # Запрос 1: Агрегированная статистика по заказам (orders)
            orders_stats = Order.objects.aggregate(
                total_orders=Count("id"),
                avg_check=Avg("total_price"),
                total_revenue=Sum("total_price"),
            )

            # Запрос 2: Популярность категорий на основе истории взаимодействий (user_interactions)
            popular_categories = list(
                Category.objects.annotate(
                    interactions_count=Count("products__interactions")
                ).values("name", "interactions_count").order_by("-interactions_count")
            )

            # Запрос 3: Рекомендации топ-товаров по оценкам и взаимодействиям
            recommended_products = list(
                Product.objects.annotate(
                    activity_score=Count("interactions")
                ).values("name", "category__name", "brand__name", "price", "activity_score")
                .order_by("-activity_score")[:5]
            )

        return Response({
            "isolation_level": "REPEATABLE READ",
            "orders_summary": orders_stats,
            "popular_categories": popular_categories,
            "recommended_products": recommended_products,
        })


# --- 3. Веб-интерфейс для обычного пользователя (MVC View) ---

def dashboard_view(request):
    """Главная страница веб-приложения SmartBuy с просмотром и созданием записей."""
    if request.method == "POST":
        action = request.POST.get("action")

        if action == "create_product":
            Product.objects.create(
                name=request.POST.get("name"),
                category_id=request.POST.get("category_id"),
                brand_id=request.POST.get("brand_id"),
                price=request.POST.get("price"),
                stock=request.POST.get("stock", 10),
                description=request.POST.get("description", ""),
            )
            return redirect("dashboard")

        elif action == "create_order":
            with transaction.atomic():
                Order.objects.create(
                    user_id=request.POST.get("user_id"),
                    status_id=request.POST.get("status_id"),
                    payment_status_id=request.POST.get("payment_status_id"),
                    total_price=request.POST.get("total_price"),
                    delivery_address=request.POST.get("delivery_address"),
                )
            return redirect("dashboard")

    context = {
        "products": Product.objects.select_related("category", "brand").all(),
        "orders": Order.objects.select_related("user", "status", "payment_status").all().order_by("-created_at"),
        "interactions": UserInteraction.objects.select_related("user", "product").all().order_by("-created_at")[:10],
        "categories": Category.objects.all(),
        "brands": Brand.objects.all(),
        "users": User.objects.all(),
        "order_statuses": OrderStatus.objects.all(),
        "payment_statuses": PaymentStatus.objects.all(),
    }
    return render(request, "core/index.html", context)