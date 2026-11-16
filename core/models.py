from django.db import models
from django.contrib.auth.models import User


# 1. Словарь категорий товаров
class Category(models.Model):
    name = models.CharField("Название категории", max_length=100, unique=True)
    description = models.TextField("Описание", blank=True)

    class Meta:
        db_table = "categories"
        verbose_name = "Категория"
        verbose_name_plural = "1. Категории"

    def __str__(self):
        return self.name


# 2. Словарь брендов
class Brand(models.Model):
    name = models.CharField("Бренд", max_length=100, unique=True)
    country = models.CharField("Страна бренда", max_length=100)

    class Meta:
        db_table = "brands"
        verbose_name = "Бренд"
        verbose_name_plural = "2. Бренды"

    def __str__(self):
        return f"{self.name} ({self.country})"


# 3. Каталог товаров
class Product(models.Model):
    name = models.CharField("Наименование товара", max_length=200)
    category = models.ForeignKey(Category, on_delete=models.CASCADE, related_name="products", verbose_name="Категория")
    brand = models.ForeignKey(Brand, on_delete=models.CASCADE, related_name="products", verbose_name="Бренд")
    price = models.DecimalField("Цена (руб.)", max_digits=10, decimal_places=2)
    stock = models.PositiveIntegerField("Остаток на складе", default=10)
    description = models.TextField("Описание товара", blank=True)

    class Meta:
        db_table = "products"
        verbose_name = "Товар"
        verbose_name_plural = "3. Товары"

    def __str__(self):
        return f"{self.name} — {self.price} ₽"


# 4. Внешний словарь статусов заказа
class OrderStatus(models.Model):
    name = models.CharField("Название статуса (формируется, оплачен, доставлен, отменён)", max_length=50, unique=True)

    class Meta:
        db_table = "order_statuses"
        verbose_name = "Статус заказа"
        verbose_name_plural = "4. Словарь статусов заказа"

    def __str__(self):
        return self.name


# 5. Внешний словарь статусов оплаты
class PaymentStatus(models.Model):
    name = models.CharField("Статус оплаты", max_length=50, unique=True)

    class Meta:
        db_table = "payment_statuses"
        verbose_name = "Статус оплаты"
        verbose_name_plural = "5. Словарь статусов оплаты"

    def __str__(self):
        return self.name


# 6. Профиль предпочтений покупателя
class CustomerProfile(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="profile", verbose_name="Пользователь")
    phone = models.CharField("Телефон", max_length=20)
    favorite_category = models.ForeignKey(
        Category, on_delete=models.SET_NULL, null=True, blank=True, verbose_name="Любимая категория"
    )
    default_address = models.CharField("Адрес доставки по умолчанию", max_length=255)

    class Meta:
        db_table = "customer_profiles"
        verbose_name = "Профиль покупателя"
        verbose_name_plural = "6. Профили покупателей"

    def __str__(self):
        return f"{self.user.username} ({self.phone})"


# 7. Корзина покупателя
class Cart(models.Model):
    user = models.OneToOneField(User, on_delete=models.CASCADE, related_name="cart", verbose_name="Покупатель")
    updated_at = models.DateTimeField("Обновлена", auto_now=True)

    class Meta:
        db_table = "carts"
        verbose_name = "Корзина"
        verbose_name_plural = "7. Корзины"

    def __str__(self):
        return f"Корзина пользователя {self.user.username}"


# 8. Позиции в корзине
class CartItem(models.Model):
    cart = models.ForeignKey(Cart, on_delete=models.CASCADE, related_name="items", verbose_name="Корзина")
    product = models.ForeignKey(Product, on_delete=models.CASCADE, verbose_name="Товар")
    quantity = models.PositiveIntegerField("Количество", default=1)

    class Meta:
        db_table = "cart_items"
        verbose_name = "Позиция корзины"
        verbose_name_plural = "8. Позиции в корзине"

    def __str__(self):
        return f"{self.product.name} x {self.quantity} (в корзине {self.cart.user.username})"


# 9. Главная оперативная таблица заказов (orders)
class Order(models.Model):
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="orders", verbose_name="Покупатель")
    status = models.ForeignKey(OrderStatus, on_delete=models.PROTECT, verbose_name="Статус заказа")
    payment_status = models.ForeignKey(PaymentStatus, on_delete=models.PROTECT, verbose_name="Статус оплаты")
    total_price = models.DecimalField("Итоговая стоимость", max_digits=12, decimal_places=2, default=0)
    delivery_address = models.CharField("Адрес доставки", max_length=255)
    created_at = models.DateTimeField("Дата оформления", auto_now_add=True)
    updated_at = models.DateTimeField("Дата изменения", auto_now=True)

    class Meta:
        db_table = "orders"
        verbose_name = "Заказ"
        verbose_name_plural = "9. Заказы (orders)"

    def __str__(self):
        return f"Заказ №{self.id} — {self.user.username} ({self.status.name})"


# 10. Позиции оформленного заказа
class OrderItem(models.Model):
    order = models.ForeignKey(Order, on_delete=models.CASCADE, related_name="items", verbose_name="Заказ")
    product = models.ForeignKey(Product, on_delete=models.PROTECT, verbose_name="Товар")
    quantity = models.PositiveIntegerField("Количество", default=1)
    price_at_purchase = models.DecimalField("Цена при покупке", max_digits=10, decimal_places=2)

    class Meta:
        db_table = "order_items"
        verbose_name = "Позиция заказа"
        verbose_name_plural = "10. Позиции заказов"

    def __str__(self):
        return f"{self.product.name} ({self.quantity} шт.) — Заказ №{self.order.id}"


# 11. История взаимодействий пользователей (user_interactions)
class UserInteraction(models.Model):
    INTERACTION_TYPES = [
        ("view", "Просмотр товара"),
        ("cart", "Добавление в корзину"),
        ("favorite", "Добавление в избранное"),
        ("rating", "Оценка товара"),
    ]
    user = models.ForeignKey(User, on_delete=models.CASCADE, related_name="interactions", verbose_name="Покупатель")
    product = models.ForeignKey(Product, on_delete=models.CASCADE, related_name="interactions", verbose_name="Товар")
    interaction_type = models.CharField("Тип действия", max_length=20, choices=INTERACTION_TYPES)
    rating = models.PositiveSmallIntegerField("Оценка (1-5)", null=True, blank=True)
    created_at = models.DateTimeField("Время события", auto_now_add=True)

    class Meta:
        db_table = "user_interactions"
        verbose_name = "Взаимодействие пользователя"
        verbose_name_plural = "11. История взаимодействий (user_interactions)"

    def __str__(self):
        return f"{self.user.username}: {self.get_interaction_type_display()} — {self.product.name}"