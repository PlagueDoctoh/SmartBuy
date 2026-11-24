import random
from decimal import Decimal
from django.core.management.base import BaseCommand
from django.contrib.auth.models import User
from core.models import (
    Category, Brand, Product, OrderStatus, PaymentStatus,
    CustomerProfile, Order, OrderItem, UserInteraction
)


class Command(BaseCommand):
    help = "Заполнение БД начальными словарями и тестовой выборкой (~8000 записей)"

    def handle(self, *args, **kwargs):
        self.stdout.write(self.style.NOTICE("Заполнение справочников и тестовых данных SmartBuy..."))

        # 1. Категории
        categories_data = [
            ("Смартфоны и гаджеты", "Мобильные устройства, умные часы и аксессуары"),
            ("Ноутбуки и ПК", "Портативные и стационарные компьютеры, комплектующие"),
            ("Электроника для дома", "Бытовые приборы, умный дом и климатическая техника"),
        ]
        categories = [
            Category.objects.get_or_create(name=name, defaults={"description": desc})[0]
            for name, desc in categories_data
        ]

        # 2. Бренды
        brands_data = [
            ("Samsung", "Южная Корея"),
            ("Apple", "США"),
            ("Xiaomi", "Китай"),
        ]
        brands = [
            Brand.objects.get_or_create(name=name, defaults={"country": country})[0]
            for name, country in brands_data
        ]

        # 3. Статусы заказа и оплаты
        order_statuses = [
            OrderStatus.objects.get_or_create(name=s)[0]
            for s in ["Формируется", "Оплачен", "Доставлен", "Отменён"]
        ]
        payment_statuses = [
            PaymentStatus.objects.get_or_create(name=s)[0]
            for s in ["Не оплачен", "Оплачен", "Отменён"]
        ]

        # 4. Товары
        products_data = [
            ("Samsung Galaxy S24", categories[0], brands[0], Decimal("79990.00"), 40),
            ("Apple iPhone 15", categories[0], brands[1], Decimal("89990.00"), 35),
            ("Xiaomi 14", categories[0], brands[2], Decimal("64990.00"), 50),
            ("Apple MacBook Air M3", categories[1], brands[1], Decimal("124990.00"), 20),
            ("Samsung Galaxy Book4", categories[1], brands[0], Decimal("94990.00"), 25),
            ("Xiaomi Robot Vacuum X20", categories[2], brands[2], Decimal("34990.00"), 60),
        ]
        products = [
            Product.objects.get_or_create(
                name=name,
                defaults={"category": cat, "brand": br, "price": price, "stock": stock}
            )[0]
            for name, cat, br, price, stock in products_data
        ]

        # 5. Пользователи (до 120 человек по проекту)
        users = list(User.objects.all())
        if len(users) < 120:
            new_users = [
                User(username=f"buyer_{i:03d}", email=f"buyer_{i:03d}@smartbuy.local")
                for i in range(len(users) + 1, 121)
            ]
            User.objects.bulk_create(new_users, ignore_conflicts=True)
            users = list(User.objects.all())

            # Профили предпочтений
            existing_profile_ids = set(CustomerProfile.objects.values_list("user_id", flat=True))
            profiles = [
                CustomerProfile(
                    user=u,
                    phone=f"+7900{u.id:07d}",
                    favorite_category=random.choice(categories),
                    default_address=f"г. Нижний Новгород, ул. Примерная, д. {u.id}",
                )
                for u in users if u.id not in existing_profile_ids
            ]
            CustomerProfile.objects.bulk_create(profiles)

        # 6. Генерация ~2000 заказов (orders) и ~6000 взаимодействий (user_interactions) = 8000 записей
        if Order.objects.count() < 2000:
            orders_to_create = []
            for i in range(2000 - Order.objects.count()):
                prod = random.choice(products)
                orders_to_create.append(
                    Order(
                        user=random.choice(users),
                        status=random.choice(order_statuses),
                        payment_status=random.choice(payment_statuses),
                        total_price=prod.price,
                        delivery_address=f"г. Нижний Новгород, ул. Тестовая, д. {random.randint(1, 150)}",
                    )
                )
            created_orders = Order.objects.bulk_create(orders_to_create)

            order_items = [
                OrderItem(
                    order=o,
                    product=random.choice(products),
                    quantity=1,
                    price_at_purchase=o.total_price,
                )
                for o in created_orders
            ]
            OrderItem.objects.bulk_create(order_items)

        if UserInteraction.objects.count() < 6000:
            types = ["view", "cart", "favorite", "rating"]
            interactions_to_create = []
            for _ in range(6000 - UserInteraction.objects.count()):
                itype = random.choice(types)
                interactions_to_create.append(
                    UserInteraction(
                        user=random.choice(users),
                        product=random.choice(products),
                        interaction_type=itype,
                        rating=random.randint(3, 5) if itype == "rating" else None,
                    )
                )
            UserInteraction.objects.bulk_create(interactions_to_create)

        self.stdout.write(self.style.SUCCESS(
            f"Готово! Пользователей: {User.objects.count()}, "
            f"Заказов (orders): {Order.objects.count()}, "
            f"Взаимодействий (user_interactions): {UserInteraction.objects.count()}."
        ))