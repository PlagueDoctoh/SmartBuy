from rest_framework import serializers
from django.contrib.auth.models import User
from .models import (
    Category, Brand, Product, OrderStatus, PaymentStatus,
    Order, UserInteraction
)


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ["id", "name", "description"]


class BrandSerializer(serializers.ModelSerializer):
    class Meta:
        model = Brand
        fields = ["id", "name", "country"]


class ProductSerializer(serializers.ModelSerializer):
    category = serializers.SlugRelatedField(
        queryset=Category.objects.all(), slug_field="name", label="Категория"
    )
    brand = serializers.SlugRelatedField(
        queryset=Brand.objects.all(), slug_field="name", label="Бренд"
    )

    class Meta:
        model = Product
        fields = ["id", "name", "category", "brand", "price", "stock", "description"]


class OrderSerializer(serializers.ModelSerializer):
    user = serializers.SlugRelatedField(
        queryset=User.objects.all(), slug_field="username", label="Покупатель"
    )
    status = serializers.SlugRelatedField(
        queryset=OrderStatus.objects.all(), slug_field="name", label="Статус заказа"
    )
    payment_status = serializers.SlugRelatedField(
        queryset=PaymentStatus.objects.all(), slug_field="name", label="Статус оплаты"
    )

    class Meta:
        model = Order
        fields = [
            "id", "user", "status", "payment_status",
            "total_price", "delivery_address", "created_at", "updated_at"
        ]


class UserInteractionSerializer(serializers.ModelSerializer):
    user = serializers.SlugRelatedField(
        queryset=User.objects.all(), slug_field="username", label="Покупатель"
    )
    product = serializers.SlugRelatedField(
        queryset=Product.objects.all(), slug_field="name", label="Товар"
    )
    interaction_display = serializers.CharField(
        source="get_interaction_type_display", read_only=True, label="Действие (текст)"
    )

    class Meta:
        model = UserInteraction
        fields = ["id", "user", "product", "interaction_type", "interaction_display", "rating", "created_at"]