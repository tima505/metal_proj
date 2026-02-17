"""
Представления для системы управления производством.
"""
from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from django.db.models import Sum, Q, Count
from django.utils import timezone
from django.http import JsonResponse
from datetime import date, timedelta
from decimal import Decimal

from .models import (
    User, Category, Stage, Product, Order, OrderStage, 
    WorkLog, WarehouseItem, PayoutLog, DailyCashReport
)
from .forms import (
    LoginForm, ProductForm, StageForm, CategoryForm,
    OrderCreateForm, PayoutForm, DailyCashReportForm
)


def login_view(request):
    """Страница входа в систему."""
    if request.user.is_authenticated:
        return redirect('dashboard_redirect')
    
    if request.method == 'POST':
        form = LoginForm(request, data=request.POST)
        if form.is_valid():
            user = form.get_user()
            login(request, user)
            messages.success(request, f'Добро пожаловать, {user.username}!')
            return redirect('dashboard_redirect')
        else:
            messages.error(request, 'Неверное имя пользователя или пароль.')
    else:
        form = LoginForm()
    
    return render(request, 'core/login.html', {'form': form})


@login_required
def logout_view(request):
    """Выход из системы."""
    logout(request)
    messages.info(request, 'Вы вышли из системы.')
    return redirect('login')


@login_required
def dashboard_redirect(request):
    """Перенаправление на дашборд в зависимости от роли."""
    if request.user.role == 'worker':
        return redirect('worker_dashboard')
    elif request.user.role in ['manager', 'admin']:
        return redirect('manager_dashboard')
    else:
        messages.error(request, 'Неизвестная роль пользователя.')
        return redirect('login')


@login_required
def manager_dashboard(request):
    """Дашборд менеджера/администратора."""
    if request.user.role not in ['manager', 'admin']:
        messages.error(request, 'Доступ запрещён.')
        return redirect('worker_dashboard')
    
    today = timezone.now().date()
    
    # Статистика за сегодня
    today_revenue = Decimal('0')
    today_completed = Order.objects.filter(
        status='completed',
        completed_at__date=today
    ).count()
    
    sold_today = WarehouseItem.objects.filter(
        sold=True,
        sold_at__date=today
    ).select_related('order', 'order__product')
    for item in sold_today:
        today_revenue += item.order.product.retail_price * Decimal(str(item.order.quantity))
    
    # Остаток в кассе
    last_report = DailyCashReport.objects.order_by('-date').first()
    remaining_cash = last_report.remaining_cash if last_report else Decimal('0')
    
    # Чистая прибыль за сегодня
    today_payouts = PayoutLog.objects.filter(
        paid_at__date=today
    ).aggregate(total=Sum('amount'))['total'] or Decimal('0')
    
    today_material_expense = Decimal('0')
    completed_orders_today = Order.objects.filter(
        status='completed',
        completed_at__date=today
    ).select_related('product')
    for order in completed_orders_today:
        today_material_expense += order.product.material_cost * Decimal(str(order.quantity))
    
    today_profit = today_revenue - today_payouts - today_material_expense
    
    # Активные заказы
    active_orders = Order.objects.filter(
        status__in=['new', 'in_progress']
    ).order_by('-created_at')[:10]
    
    context = {
        'today_revenue': today_revenue,
        'today_completed': today_completed,
        'remaining_cash': remaining_cash,
        'today_profit': today_profit,
        'active_orders': active_orders,
    }
    
    return render(request, 'core/manager_dashboard.html', context)


@login_required
def worker_dashboard(request):
    """Дашборд рабочего."""
    if request.user.role != 'worker':
        return redirect('manager_dashboard')
    
    # Все активные заказы (доступны всем рабочим)
    worker_orders = Order.objects.filter(
        status__in=['new', 'in_progress']
    ).order_by('-created_at')
    
    # Заработок за сегодня
    today = timezone.now().date()
    today_earnings = WorkLog.objects.filter(
        worker=request.user,
        created_at__date=today
    ).aggregate(total=Sum('earned_amount'))['total'] or Decimal('0')
    
    # Выплаты
    payouts = PayoutLog.objects.filter(
        worker=request.user
    ).order_by('-created_at')[:10]
    
    context = {
        'worker_orders': worker_orders,
        'today_earnings': today_earnings,
        'payouts': payouts,
    }
    
    return render(request, 'core/worker_dashboard.html', context)


@login_required
def create_order(request):
    """Создание нового заказа."""
    if request.user.role not in ['manager', 'admin']:
        messages.error(request, 'Доступ запрещён.')
        return redirect('worker_dashboard')
    
    if request.method == 'POST':
        form = OrderCreateForm(request.POST)
        if form.is_valid():
            order = form.save(commit=False)
            order.created_by = request.user
            order.status = 'new'
            order.save()
            
            # Создать OrderStage для каждого этапа товара с порядковым номером
            product = order.product
            stages_list = list(product.stages.all())
            for index, stage in enumerate(stages_list, start=1):
                OrderStage.objects.create(
                    order=order,
                    stage=stage,
                    quantity_completed=0,
                    sequence_number=index
                )
            
            messages.success(request, f'Заказ "{order.name}" успешно создан!')
            return redirect('manager_dashboard')
    else:
        form = OrderCreateForm()
    
    return render(request, 'core/manager_create_order.html', {'form': form})


@login_required
def add_work(request, order_stage_id):
    """Добавление выполненной работы рабочим."""
    if request.user.role != 'worker':
        messages.error(request, 'Доступ запрещён.')
        return redirect('manager_dashboard')
    
    order_stage = get_object_or_404(OrderStage, id=order_stage_id)
    
    # Проверка, что заказ не завершён
    if order_stage.order.status == 'completed':
        messages.error(request, 'Заказ уже завершён.')
        return redirect('worker_dashboard')
    
    # Проверка последовательности этапов - нельзя начать этап, пока предыдущий не завершён
    if not order_stage.can_start():
        messages.error(request, f'Нельзя начать этап "{order_stage.stage.name}". Сначала завершите предыдущие этапы!')
        return redirect('worker_dashboard')
    
    # Проверка, что этап ещё не завершён полностью
    if order_stage.is_completed():
        messages.warning(request, f'Этап "{order_stage.stage.name}" уже завершён.')
        return redirect('worker_dashboard')
    
    # Добавить выполненную работу
    quantity_to_add = 1
    if order_stage.quantity_completed + quantity_to_add <= order_stage.order.quantity:
        order_stage.quantity_completed += quantity_to_add
        order_stage.save()
        
        # Обновить статус заказа
        if order_stage.order.status == 'new':
            order_stage.order.status = 'in_progress'
            order_stage.order.save()
        
        # Создать лог работы
        earned = order_stage.stage.wage_per_unit * quantity_to_add
        WorkLog.objects.create(
            worker=request.user,
            order_stage=order_stage,
            quantity_added=quantity_to_add,
            earned_amount=earned
        )
        
        # Проверить завершение заказа
        order_stage.order.check_completion()
        
        messages.success(request, f'Добавлено +{quantity_to_add} шт. на этапе "{order_stage.stage.name}"')
    else:
        messages.warning(request, 'Нельзя добавить больше, чем требуется для заказа.')
    
    return redirect('worker_dashboard')


@login_required
def mark_sold(request, warehouse_item_id):
    """Отметить товар как проданный."""
    if request.user.role not in ['manager', 'admin']:
        messages.error(request, 'Доступ запрещён.')
        return redirect('worker_dashboard')
    
    warehouse_item = get_object_or_404(WarehouseItem, id=warehouse_item_id)
    
    if not warehouse_item.sold:
        warehouse_item.sold = True
        warehouse_item.sold_at = timezone.now()
        warehouse_item.save()
        messages.success(request, f'Товар "{warehouse_item.order.name}" отмечен как проданный.')
    else:
        messages.info(request, 'Товар уже отмечен как проданный.')
    
    return redirect('warehouse')


@login_required
def warehouse(request):
    """Склад готовых товаров."""
    if request.user.role not in ['manager', 'admin']:
        messages.error(request, 'Доступ запрещён.')
        return redirect('worker_dashboard')
    
    items = WarehouseItem.objects.all().order_by('-order__completed_at')
    
    context = {
        'items': items,
    }
    
    return render(request, 'core/warehouse.html', context)


@login_required
def close_shift(request):
    """Закрытие смены (создание отчёта по кассе)."""
    if request.user.role not in ['manager', 'admin']:
        messages.error(request, 'Доступ запрещён.')
        return redirect('worker_dashboard')
    
    if request.method == 'POST':
        form = DailyCashReportForm(request.POST)
        if form.is_valid():
            report_date = form.cleaned_data['date']
            other_expense = form.cleaned_data['other_expense']
            
            # Проверить, не создан ли уже отчёт за эту дату
            if DailyCashReport.objects.filter(date=report_date).exists():
                messages.error(request, f'Отчёт за {report_date.strftime("%d.%m.%Y")} уже создан.')
                return redirect('cash_history')
            
            # Создать отчёт
            report = DailyCashReport.objects.create(
                date=report_date,
                other_expense=other_expense
            )
            
            # Пересчитать все показатели
            report.calculate()
            
            messages.success(request, f'Смена за {report_date.strftime("%d.%m.%Y")} закрыта успешно!')
            return redirect('cash_history')
    else:
        # По умолчанию сегодняшняя дата
        form = DailyCashReportForm(initial={'date': timezone.now().date()})
    
    return render(request, 'core/close_shift.html', {'form': form})


@login_required
def cash_history(request):
    """История отчётов по кассе."""
    if request.user.role not in ['manager', 'admin']:
        messages.error(request, 'Доступ запрещён.')
        return redirect('worker_dashboard')
    
    reports = DailyCashReport.objects.all().order_by('-date')
    
    context = {
        'reports': reports,
    }
    
    return render(request, 'core/cash_history.html', context)


@login_required
def create_payout(request):
    """Создание выплаты рабочему."""
    if request.user.role not in ['manager', 'admin']:
        messages.error(request, 'Доступ запрещён.')
        return redirect('worker_dashboard')
    
    if request.method == 'POST':
        form = PayoutForm(request.POST)
        if form.is_valid():
            payout = form.save(commit=False)
            payout.created_by = request.user
            payout.paid_at = timezone.now()
            payout.save()
            messages.success(request, f'Выплата {payout.amount} ₸ создана для {payout.worker.username}.')
            return redirect('manager_dashboard')
    else:
        form = PayoutForm()
    
    # Страница с формой выплаты. Сумма может быть автоматически подставлена
    # через AJAX-вызов get_worker_balance.
    return render(request, 'core/create_payout.html', {'form': form})


@login_required
def get_worker_balance(request, worker_id):
    """API: получить баланс рабочего по заработку и выплатам.

    Возвращает JSON:
    - total_earned: сколько всего заработал (WorkLog)
    - total_paid: сколько всего уже выплатили (PayoutLog)
    - balance: сколько осталось выплатить (earned - paid)
    """
    if request.user.role not in ['manager', 'admin']:
        return JsonResponse({'error': 'Доступ запрещён.'}, status=403)

    worker = get_object_or_404(User, id=worker_id, role='worker')

    total_earned = WorkLog.objects.filter(worker=worker).aggregate(
        total=Sum('earned_amount')
    )['total'] or Decimal('0')

    total_paid = PayoutLog.objects.filter(worker=worker).aggregate(
        total=Sum('amount')
    )['total'] or Decimal('0')

    balance = total_earned - total_paid

    return JsonResponse({
        'total_earned': float(total_earned),
        'total_paid': float(total_paid),
        'balance': float(balance),
    })


@login_required
def accept_payout(request, payout_id):
    """Принятие выплаты рабочим."""
    if request.user.role != 'worker':
        messages.error(request, 'Доступ запрещён.')
        return redirect('manager_dashboard')
    
    payout = get_object_or_404(PayoutLog, id=payout_id, worker=request.user)
    
    if not payout.accepted:
        payout.accepted = True
        payout.save()
        messages.success(request, f'Выплата {payout.amount} ₸ принята.')
    else:
        messages.info(request, 'Выплата уже была принята.')
    
    return redirect('worker_dashboard')


@login_required
def manage_products(request):
    """Управление товарами."""
    if request.user.role not in ['manager', 'admin']:
        messages.error(request, 'Доступ запрещён.')
        return redirect('worker_dashboard')
    
    products = Product.objects.all().order_by('name')
    categories = Category.objects.all().order_by('name')
    stages = Stage.objects.all().order_by('name')
    
    context = {
        'products': products,
        'categories': categories,
        'stages': stages,
    }
    
    return render(request, 'core/manage_products.html', context)


@login_required
def create_product(request):
    """Создание нового товара."""
    if request.user.role not in ['manager', 'admin']:
        messages.error(request, 'Доступ запрещён.')
        return redirect('worker_dashboard')
    
    if request.method == 'POST':
        form = ProductForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Товар успешно создан!')
            return redirect('manage_products')
    else:
        form = ProductForm()
    
    return render(request, 'core/create_product.html', {'form': form})


@login_required
def create_stage(request):
    """Создание нового этапа производства."""
    if request.user.role not in ['manager', 'admin']:
        messages.error(request, 'Доступ запрещён.')
        return redirect('worker_dashboard')
    
    if request.method == 'POST':
        form = StageForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Этап успешно создан!')
            return redirect('manage_products')
    else:
        form = StageForm()
    
    return render(request, 'core/create_stage.html', {'form': form})


@login_required
def create_category(request):
    """Создание новой категории."""
    if request.user.role not in ['manager', 'admin']:
        messages.error(request, 'Доступ запрещён.')
        return redirect('worker_dashboard')
    
    if request.method == 'POST':
        form = CategoryForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Категория успешно создана!')
            return redirect('manage_products')
    else:
        form = CategoryForm()
    
    return render(request, 'core/create_category.html', {'form': form})


def get_product_info(request, product_id):
    """API endpoint для получения информации о товаре (AJAX)."""
    if request.method == 'GET':
        product = get_object_or_404(Product, id=product_id)
        stages = [
            {
                'id': stage.id,
                'name': stage.name,
                'wage_per_unit': float(stage.wage_per_unit)
            }
            for stage in product.stages.all()
        ]
        
        return JsonResponse({
            'material_cost': float(product.material_cost),
            'retail_price': float(product.retail_price),
            'wholesale_price': float(product.wholesale_price),
            'kaspi_price': float(product.kaspi_price),
            'stages': stages
        })
    
    return JsonResponse({'error': 'Invalid request'}, status=400)
