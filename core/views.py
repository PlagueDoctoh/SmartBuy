from decimal import Decimal

from django.shortcuts import render, redirect, get_object_or_404
from django.db import transaction, connection
from django.db.models import Count, Avg, Sum
from django.contrib.auth.models import User
from django.contrib import messages

from rest_framework import viewsets
from rest_framework.views import APIView
from rest_framework.response import Response

from .models import (
    Category, Brand, Product, OrderStatus, PaymentStatus,
    Order, OrderItem, UserInteraction, Cart, CartItem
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

class UserInteractionViewSet(viewsets.ModelViewSet):
    queryset = UserInteraction.objects.select_related("user", "product").all().order_by("-created_at")
    serializer_class = UserInteractionSerializer

class OrderViewSet(viewsets.ModelViewSet):
    queryset = Order.objects.select_related(
        "user", "status", "payment_status"
    ).all().order_by("-created_at")

    serializer_class = OrderSerializer

    @transaction.atomic
    def perform_create(self, serializer):
        serializer.save()

    @transaction.atomic
    def perform_update(self, serializer):
        # Построчная блокировка заказа
        locked_order = Order.objects.select_for_update().get(
            pk=serializer.instance.pk
        )

        serializer.instance = locked_order
        serializer.save()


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
    # Определяем активного пользователя (выбранного в селекторе или первого доступного для демо-режима)
    selected_user_id = request.GET.get("user_id") or request.POST.get("user_id")
    users = User.objects.all().order_by("id")
    active_user = users.filter(id=selected_user_id).first() if selected_user_id else users.first()

    cart = None
    if active_user:
        cart, _ = Cart.objects.get_or_create(user=active_user)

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
            messages.success(request, "Товар успешно добавлен в каталог.")
            return redirect(f"/?user_id={active_user.id}" if active_user else "dashboard")


        elif action == "user_action" and active_user:
            product = get_object_or_404(
                Product, id=request.POST.get("product_id")
            )

            interaction_type = request.POST.get("interaction_type")
            rating_val = request.POST.get("rating")
            rating = None

            # Проверка типа взаимодействия
            if interaction_type not in dict(
                UserInteraction.INTERACTION_TYPES
            ):
                messages.error(request, "Недопустимый тип действия.")
                return redirect(f"/?user_id={active_user.id}")

            # Проверка корректности оценки
            if interaction_type == "rating":
                try:
                    rating = int(rating_val)

                    if not 1 <= rating <= 5:
                        raise ValueError

                except (ValueError, TypeError):
                    messages.error(
                        request, "Оценка должна быть от 1 до 5."
                    )
                    return redirect(f"/?user_id={active_user.id}")

            with transaction.atomic():

                if interaction_type == "cart" and cart:

                    Cart.objects.select_for_update().get(pk=cart.pk)

                    locked_product = (
                        Product.objects.select_for_update()
                        .get(pk=product.pk)
                    )

                    item = CartItem.objects.filter(
                        cart=cart,
                        product=locked_product
                    ).first()

                    current_quantity = item.quantity if item else 0

                    if current_quantity >= locked_product.stock:
                        messages.warning(
                            request,
                            "Недостаточно товара на складе."
                        )
                        return redirect(f"/?user_id={active_user.id}")

                    if item:
                        item.quantity += 1
                        item.save(update_fields=["quantity"])
                    else:
                        CartItem.objects.create(
                            cart=cart,
                            product=locked_product,
                            quantity=1
                        )

                UserInteraction.objects.create(
                    user=active_user,
                    product=product,
                    interaction_type=interaction_type,
                    rating=rating
                )

            action_name = dict(
                UserInteraction.INTERACTION_TYPES
            ).get(interaction_type)

            messages.success(
                request,
                f"Действие «{action_name}» сохранено для {product.name}."
            )

            return redirect(f"/?user_id={active_user.id}")


        elif action == "checkout_cart" and active_user and cart:

            default_order_status = OrderStatus.objects.filter(
                name="Формируется"
            ).first()

            default_payment_status = PaymentStatus.objects.filter(
                name="Не оплачен"
            ).first()

            if not default_order_status or not default_payment_status:
                messages.error(
                    request,
                    "Необходимо заполнить справочники статусов."
                )
                return redirect(f"/?user_id={active_user.id}")

            delivery_address = (
                request.POST.get("delivery_address") or ""
            ).strip()

            if not delivery_address:
                delivery_address = f"Адрес покупателя {active_user.username}"

            with transaction.atomic():

                # Блокируем корзину покупателя
                Cart.objects.select_for_update().get(pk=cart.pk)

                cart_items = list(
                    cart.items.all().order_by("product_id")
                )

                if not cart_items:
                    messages.warning(request, "Корзина пуста.")
                    return redirect(f"/?user_id={active_user.id}")

                # Суммируем количество каждого товара
                quantities = {}

                for item in cart_items:
                    quantities[item.product_id] = (
                        quantities.get(item.product_id, 0)
                        + item.quantity
                    )

                # Построчная блокировка товаров
                locked_products = {
                    product.pk: product
                    for product in Product.objects.select_for_update()
                    .filter(pk__in=quantities)
                    .order_by("pk")
                }

                total_sum = Decimal("0.00")

                # Проверяем наличие всех товаров
                for product_id, quantity in quantities.items():

                    product = locked_products.get(product_id)

                    if product is None or quantity <= 0:
                        messages.error(
                            request,
                            "Обнаружена некорректная позиция корзины."
                        )
                        return redirect(f"/?user_id={active_user.id}")

                    if product.stock < quantity:
                        messages.error(
                            request,
                            f"Недостаточно товара «{product.name}». "
                            f"Доступно: {product.stock} шт."
                        )
                        return redirect(f"/?user_id={active_user.id}")

                    total_sum += product.price * quantity

                # Создаём заказ
                order = Order.objects.create(
                    user=active_user,
                    status=default_order_status,
                    payment_status=default_payment_status,
                    total_price=total_sum,
                    delivery_address=delivery_address
                )

                # Создаём позиции заказа и списываем остатки
                for product_id, quantity in quantities.items():

                    product = locked_products[product_id]

                    OrderItem.objects.create(
                        order=order,
                        product=product,
                        quantity=quantity,
                        price_at_purchase=product.price
                    )

                    product.stock -= quantity
                    product.save(update_fields=["stock"])

                # Очищаем корзину после успешного оформления
                cart.items.all().delete()

            messages.success(
                request,
                f"Заказ №{order.id} успешно оформлен "
                f"на сумму {total_sum} ₽!"
            )

            return redirect(f"/?user_id={active_user.id}")

    # Фильтрация каталога по категории и бренду
    selected_category = request.GET.get("category", "")
    selected_brand = request.GET.get("brand", "")

    products_qs = Product.objects.select_related("category", "brand").order_by("id")
    if selected_category:
        products_qs = products_qs.filter(category_id=selected_category)
    if selected_brand:
        products_qs = products_qs.filter(brand_id=selected_brand)

    context = {
        "products": products_qs,
        "orders": Order.objects.select_related("user", "status", "payment_status").all().order_by("-created_at"),
        "interactions": UserInteraction.objects.select_related("user", "product").all().order_by("-created_at")[:15],
        "cart_items": cart.items.select_related("product", "product__category").all() if cart else [],
        "categories": Category.objects.all(),
        "brands": Brand.objects.all(),
        "users": users,
        "active_user": active_user,
        "selected_category": selected_category,
        "selected_brand": selected_brand,
    }
    return render(request, "core/index.html", context)