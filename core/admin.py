"""
Админ-панель Django.
"""
from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from .models import (
    User, Category, Stage, Product, Order, OrderStage,
    WorkLog, WarehouseItem, PayoutLog, DailyCashReport
)


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    """Админка для пользователей."""
    list_display = ['username', 'email', 'role', 'created_by', 'is_staff', 'is_active']
    list_filter = ['role', 'is_staff', 'is_active']
    fieldsets = BaseUserAdmin.fieldsets + (
        ('Дополнительная информация', {'fields': ('role', 'created_by')}),
    )
    add_fieldsets = BaseUserAdmin.add_fieldsets + (
        ('Дополнительная информация', {'fields': ('role', 'created_by')}),
    )


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    """Админка для категорий."""
    list_display = ['name']
    search_fields = ['name']


@admin.register(Stage)
class StageAdmin(admin.ModelAdmin):
    """Админка для этапов производства."""
    list_display = ['name', 'wage_per_unit']
    search_fields = ['name']
    list_filter = ['wage_per_unit']


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    """Админка для товаров."""
    list_display = ['name', 'category', 'material_cost', 'retail_price', 'wholesale_price', 'kaspi_price']
    list_filter = ['category', 'created_at']
    search_fields = ['name']
    filter_horizontal = ['stages']


@admin.register(Order)
class OrderAdmin(admin.ModelAdmin):
    """Админка для заказов."""
    list_display = ['name', 'product', 'quantity', 'status', 'assigned_worker', 'created_by', 'created_at']
    list_filter = ['status', 'created_at', 'deadline']
    search_fields = ['name', 'product__name']
    readonly_fields = ['created_at', 'completed_at']


@admin.register(OrderStage)
class OrderStageAdmin(admin.ModelAdmin):
    """Админка для этапов заказов."""
    list_display = ['order', 'stage', 'quantity_completed']
    list_filter = ['stage', 'order__status']
    search_fields = ['order__name', 'stage__name']


@admin.register(WorkLog)
class WorkLogAdmin(admin.ModelAdmin):
    """Админка для логов работы."""
    list_display = ['worker', 'order_stage', 'quantity_added', 'earned_amount', 'created_at']
    list_filter = ['created_at', 'worker']
    search_fields = ['worker__username', 'order_stage__order__name']
    readonly_fields = ['created_at']


@admin.register(WarehouseItem)
class WarehouseItemAdmin(admin.ModelAdmin):
    """Админка для товаров на складе."""
    list_display = ['order', 'sold', 'sold_at']
    list_filter = ['sold', 'sold_at']
    search_fields = ['order__name']


@admin.register(PayoutLog)
class PayoutLogAdmin(admin.ModelAdmin):
    """Админка для выплат."""
    list_display = ['worker', 'amount', 'accepted', 'paid_at', 'created_by', 'created_at']
    list_filter = ['accepted', 'paid_at', 'created_at']
    search_fields = ['worker__username']
    readonly_fields = ['created_at']


@admin.register(DailyCashReport)
class DailyCashReportAdmin(admin.ModelAdmin):
    """Админка для отчётов по кассе."""
    list_display = ['date', 'revenue', 'payouts_total', 'material_expense', 'other_expense', 'net_profit', 'remaining_cash']
    list_filter = ['date']
    readonly_fields = ['created_at']
    date_hierarchy = 'date'
