from django.core.management.base import BaseCommand
from core.models import Category, Brand, OrderStatus, PaymentStatus

class Command(BaseCommand):
    help = "Автоматическое заполнение базы данных начальными словарями для SmartBuy"

    def handle(self, *args, **kwargs):
        self.stdout.write(self.style.NOTICE("Начало заполнения базы данных..."))

        # 1. Категории товаров
        categories = [
            {"name": "Смартфоны и гаджеты", "description": "Мобильные устройства, умные часы и аксессуары"},
            {"name": "Ноутбуки и ПК", "description": "Портативные и стационарные компьютеры, комплектующие"},
            {"name": "Электроника для дома", "description": "Бытовые приборы, умный дом и климатическая техника"},
        ]
        for cat_data in categories:
            obj, created = Category.objects.get_or_create(
                name=cat_data["name"],
                defaults={"description": cat_data["description"]}
            )
            if created:
                self.stdout.write(self.style.SUCCESS(f"Создана категория: {obj.name}"))
            else:
                self.stdout.write(f"Категория уже существует: {obj.name}")

        # 2. Бренды
        brands = [
            {"name": "Samsung", "country": "Южная Корея"},
            {"name": "Apple", "country": "США"},
            {"name": "Xiaomi", "country": "Китай"},
        ]
        for brand_data in brands:
            obj, created = Brand.objects.get_or_create(
                name=brand_data["name"],
                defaults={"country": brand_data["country"]}
            )
            if created:
                self.stdout.write(self.style.SUCCESS(f"Создан бренд: {obj.name}"))
            else:
                self.stdout.write(f"Бренд уже существует: {obj.name}")

        # 3. Статусы заказа
        order_statuses = [
            "Формируется",
            "Оплачен",
            "Доставлен",
        ]
        for status_name in order_statuses:
            obj, created = OrderStatus.objects.get_or_create(name=status_name)
            if created:
                self.stdout.write(self.style.SUCCESS(f"Создан статус заказа: {obj.name}"))
            else:
                self.stdout.write(f"Статус заказа уже существует: {obj.name}")

        # 4. Статусы оплаты
        payment_statuses = [
            "Не оплачен",
            "Оплачен",
            "Отменён",
        ]
        for p_status_name in payment_statuses:
            obj, created = PaymentStatus.objects.get_or_create(name=p_status_name)
            if created:
                self.stdout.write(self.style.SUCCESS(f"Создан статус оплаты: {obj.name}"))
            else:
                self.stdout.write(f"Статус оплаты уже существует: {obj.name}")

        self.stdout.write(self.style.SUCCESS("База данных успешно заполнена начальными словарями!"))