"""
Модели для системы управления производством металлических изделий.
"""
from django.db import models
from django.contrib.auth.models import AbstractUser
from django.core.validators import MinValueValidator
from decimal import Decimal


class User(AbstractUser):
    """Кастомная модель пользователя с ролями."""
    ROLE_CHOICES = [
        ('admin', 'Администратор'),
        ('manager', 'Менеджер'),
        ('worker', 'Рабочий'),
    ]
    
    role = models.CharField(
        max_length=20,
        choices=ROLE_CHOICES,
        default='worker',
        verbose_name='Роль'
    )
    created_by = models.ForeignKey(
        'self',
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='created_users',
        verbose_name='Создан пользователем'
    )
    
    class Meta:
        verbose_name = 'Пользователь'
        verbose_name_plural = 'Пользователи'
    
    def __str__(self):
        return f"{self.username} ({self.get_role_display()})"
    
    def is_manager_or_admin(self):
        """Проверка, является ли пользователь менеджером или администратором."""
        return self.role in ['manager', 'admin']


class Category(models.Model):
    """Категория товаров."""
    name = models.CharField(max_length=200, unique=True, verbose_name='Название')
    
    class Meta:
        verbose_name = 'Категория'
        verbose_name_plural = 'Категории'
        ordering = ['name']
    
    def __str__(self):
        return self.name


class Stage(models.Model):
    """Этап производства (например, резка, сварка, покраска)."""
    name = models.CharField(max_length=200, unique=True, verbose_name='Название этапа')
    wage_per_unit = models.DecimalField(
        max_digits=10,
        decimal_places=0,
        validators=[MinValueValidator(Decimal('0'))],
        verbose_name='Зарплата за единицу (₸)'
    )
    
    class Meta:
        verbose_name = 'Этап производства'
        verbose_name_plural = 'Этапы производства'
        ordering = ['name']
    
    def __str__(self):
        return f"{self.name} ({self.wage_per_unit} ₸/шт)"


class Product(models.Model):
    """Товар (изделие)."""
    name = models.CharField(max_length=200, verbose_name='Название товара')
    category = models.ForeignKey(
        Category,
        on_delete=models.CASCADE,
        related_name='products',
        verbose_name='Категория'
    )
    material_cost = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0'))],
        verbose_name='Себестоимость материалов (₸)'
    )
    retail_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0'))],
        verbose_name='Розничная цена (₸)'
    )
    wholesale_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0'))],
        verbose_name='Оптовая цена (₸)'
    )
    kaspi_price = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0'))],
        verbose_name='Цена Kaspi (₸)'
    )
    stages = models.ManyToManyField(
        Stage,
        related_name='products',
        verbose_name='Этапы производства'
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Создан')
    updated_at = models.DateTimeField(auto_now=True, verbose_name='Обновлён')
    
    class Meta:
        verbose_name = 'Товар'
        verbose_name_plural = 'Товары'
        ordering = ['name']
    
    def __str__(self):
        return self.name
    
    def get_total_wage_cost(self):
        """Рассчитать общую стоимость зарплат за этапы."""
        return sum(stage.wage_per_unit for stage in self.stages.all())


class Order(models.Model):
    """Заказ на производство."""
    STATUS_CHOICES = [
        ('new', 'Новый'),
        ('in_progress', 'В работе'),
        ('completed', 'Завершён'),
        ('cancelled', 'Отменён'),
    ]
    
    name = models.CharField(max_length=200, verbose_name='Название заказа')
    product = models.ForeignKey(
        Product,
        on_delete=models.CASCADE,
        related_name='orders',
        verbose_name='Товар'
    )
    quantity = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
        verbose_name='Количество'
    )
    deadline = models.DateField(null=True, blank=True, verbose_name='Срок выполнения')
    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        related_name='created_orders',
        limit_choices_to={'role__in': ['manager', 'admin']},
        verbose_name='Создан менеджером'
    )
    assigned_worker = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name='assigned_orders',
        limit_choices_to={'role': 'worker'},
        verbose_name='Назначенный рабочий'
    )
    status = models.CharField(
        max_length=20,
        choices=STATUS_CHOICES,
        default='new',
        verbose_name='Статус'
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Создан')
    completed_at = models.DateTimeField(null=True, blank=True, verbose_name='Завершён')
    
    class Meta:
        verbose_name = 'Заказ'
        verbose_name_plural = 'Заказы'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.name} ({self.product.name} x{self.quantity})"
    
    def get_progress_percentage(self):
        """Получить процент выполнения заказа."""
        order_stages = self.order_stages.all()
        if not order_stages.exists():
            return 0
        
        total_stages = order_stages.count()
        completed_stages = sum(
            1 for os in order_stages 
            if os.quantity_completed >= self.quantity
        )
        
        return int((completed_stages / total_stages) * 100) if total_stages > 0 else 0
    
    def check_completion(self):
        """Проверить и обновить статус заказа при завершении всех этапов."""
        order_stages = self.order_stages.all()
        if order_stages.exists():
            all_completed = all(
                os.quantity_completed >= self.quantity 
                for os in order_stages
            )
            if all_completed and self.status != 'completed':
                from django.utils import timezone
                self.status = 'completed'
                self.completed_at = timezone.now()
                self.save()
                
                # Создать запись на складе
                WarehouseItem.objects.get_or_create(
                    order=self,
                    defaults={'sold': False}
                )


class OrderStage(models.Model):
    """Этап заказа с прогрессом выполнения."""
    order = models.ForeignKey(
        Order,
        on_delete=models.CASCADE,
        related_name='order_stages',
        verbose_name='Заказ'
    )
    stage = models.ForeignKey(
        Stage,
        on_delete=models.CASCADE,
        related_name='order_stages',
        verbose_name='Этап'
    )
    quantity_completed = models.PositiveIntegerField(
        default=0,
        verbose_name='Выполнено (шт)'
    )
    sequence_number = models.PositiveIntegerField(
        default=0,
        verbose_name='Порядковый номер этапа'
    )
    
    class Meta:
        verbose_name = 'Этап заказа'
        verbose_name_plural = 'Этапы заказов'
        unique_together = ['order', 'stage']
        ordering = ['order', 'sequence_number']
    
    def __str__(self):
        return f"{self.order.name} - {self.stage.name} ({self.quantity_completed}/{self.order.quantity})"
    
    def can_start(self):
        """Проверка, можно ли начать этот этап (все предыдущие завершены)."""
        # Если sequence_number = 0 (старые записи), разрешаем работу (обратная совместимость)
        if self.sequence_number == 0:
            return True
        
        # Первый этап всегда можно начать
        if self.sequence_number == 1:
            return True
        
        # Проверить, что все предыдущие этапы завершены
        previous_stages = OrderStage.objects.filter(
            order=self.order,
            sequence_number__gt=0,  # Только с установленным порядком
            sequence_number__lt=self.sequence_number
        ).order_by('sequence_number')
        
        for prev_stage in previous_stages:
            if prev_stage.quantity_completed < self.order.quantity:
                return False
        
        return True
    
    def is_completed(self):
        """Проверка, завершён ли этап."""
        return self.quantity_completed >= self.order.quantity


class WorkLog(models.Model):
    """Лог выполненной работы рабочим."""
    worker = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='work_logs',
        limit_choices_to={'role': 'worker'},
        verbose_name='Рабочий'
    )
    order_stage = models.ForeignKey(
        OrderStage,
        on_delete=models.CASCADE,
        related_name='work_logs',
        verbose_name='Этап заказа'
    )
    quantity_added = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
        verbose_name='Добавлено (шт)'
    )
    earned_amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        verbose_name='Заработано (₸)'
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Создан')
    
    class Meta:
        verbose_name = 'Лог работы'
        verbose_name_plural = 'Логи работы'
        ordering = ['-created_at']
    
    def __str__(self):
        return f"{self.worker.username} - {self.order_stage} (+{self.quantity_added})"


class WarehouseItem(models.Model):
    """Товар на складе (готовый заказ)."""
    order = models.OneToOneField(
        Order,
        on_delete=models.CASCADE,
        related_name='warehouse_item',
        limit_choices_to={'status': 'completed'},
        verbose_name='Заказ'
    )
    sold = models.BooleanField(default=False, verbose_name='Продано')
    sold_at = models.DateTimeField(null=True, blank=True, verbose_name='Дата продажи')
    
    class Meta:
        verbose_name = 'Товар на складе'
        verbose_name_plural = 'Товары на складе'
        ordering = ['-order__completed_at']
    
    def __str__(self):
        status = "Продано" if self.sold else "На складе"
        return f"{self.order.name} - {status}"


class PayoutLog(models.Model):
    """Лог выплаты заработной платы рабочему."""
    worker = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='payouts',
        limit_choices_to={'role': 'worker'},
        verbose_name='Рабочий'
    )
    amount = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        validators=[MinValueValidator(Decimal('0'))],
        verbose_name='Сумма (₸)'
    )
    paid_at = models.DateTimeField(null=True, blank=True, verbose_name='Дата выплаты')
    created_by = models.ForeignKey(
        User,
        on_delete=models.SET_NULL,
        null=True,
        related_name='created_payouts',
        limit_choices_to={'role__in': ['manager', 'admin']},
        verbose_name='Создан менеджером'
    )
    accepted = models.BooleanField(default=False, verbose_name='Принято рабочим')
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Создан')
    
    class Meta:
        verbose_name = 'Выплата'
        verbose_name_plural = 'Выплаты'
        ordering = ['-created_at']
    
    def __str__(self):
        status = "Принято" if self.accepted else "Ожидает"
        return f"{self.worker.username} - {self.amount} ₸ ({status})"


class DailyCashReport(models.Model):
    """Ежедневный отчёт по кассе."""
    date = models.DateField(unique=True, verbose_name='Дата')
    completed_orders_count = models.PositiveIntegerField(
        default=0,
        verbose_name='Завершено заказов'
    )
    revenue = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal('0'),
        verbose_name='Выручка (₸)'
    )
    payouts_total = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal('0'),
        verbose_name='Выплаты рабочим (₸)'
    )
    material_expense = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal('0'),
        verbose_name='Расходы на материалы (₸)'
    )
    other_expense = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal('0'),
        verbose_name='Прочие расходы (₸)'
    )
    net_profit = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal('0'),
        verbose_name='Чистая прибыль (₸)'
    )
    remaining_cash = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=Decimal('0'),
        verbose_name='Остаток в кассе (₸)'
    )
    created_at = models.DateTimeField(auto_now_add=True, verbose_name='Создан')
    
    class Meta:
        verbose_name = 'Отчёт по кассе'
        verbose_name_plural = 'Отчёты по кассе'
        ordering = ['-date']
    
    def __str__(self):
        return f"Отчёт за {self.date.strftime('%d.%m.%Y')} - {self.net_profit} ₸"
    
    def calculate(self):
        """Пересчитать прибыль и остаток в кассе."""
        from django.db.models import Sum
        
        # Выручка от проданных товаров за день
        sold_items = WarehouseItem.objects.filter(
            sold=True,
            sold_at__date=self.date
        ).select_related('order', 'order__product')
        
        revenue_total = Decimal('0')
        for item in sold_items:
            revenue_total += item.order.product.retail_price * Decimal(str(item.order.quantity))
        self.revenue = revenue_total
        
        # Количество завершённых заказов за день
        self.completed_orders_count = Order.objects.filter(
            status='completed',
            completed_at__date=self.date
        ).count()
        
        # Выплаты рабочим за день
        self.payouts_total = PayoutLog.objects.filter(
            paid_at__date=self.date
        ).aggregate(total=Sum('amount'))['total'] or Decimal('0')
        
        # Расходы на материалы (себестоимость завершённых заказов)
        completed_orders = Order.objects.filter(
            status='completed',
            completed_at__date=self.date
        ).select_related('product')
        
        material_total = Decimal('0')
        for order in completed_orders:
            material_total += order.product.material_cost * Decimal(str(order.quantity))
        self.material_expense = material_total
        
        # Чистая прибыль = выручка - выплаты - расходы на материалы - прочие расходы
        self.net_profit = (
            self.revenue - 
            self.payouts_total - 
            self.material_expense - 
            self.other_expense
        )
        
        # Остаток в кассе (предыдущий остаток + выручка - выплаты - расходы)
        previous_report = DailyCashReport.objects.filter(
            date__lt=self.date
        ).order_by('-date').first()
        
        if previous_report:
            # Остаток = предыдущий остаток + выручка - выплаты - расходы на материалы - прочие расходы
            self.remaining_cash = (
                previous_report.remaining_cash + 
                self.revenue - 
                self.payouts_total - 
                self.material_expense - 
                self.other_expense
            )
        else:
            # Первый отчёт: остаток = выручка - выплаты - расходы
            self.remaining_cash = (
                self.revenue - 
                self.payouts_total - 
                self.material_expense - 
                self.other_expense
            )
        
        self.save()
