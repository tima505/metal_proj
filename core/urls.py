"""
URLs для приложения core.
"""
from django.urls import path
from . import views

urlpatterns = [
    # Авторизация
    path('login/', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    path('', views.dashboard_redirect, name='dashboard_redirect'),
    
    # Дашборды
    path('manager/', views.manager_dashboard, name='manager_dashboard'),
    path('worker/', views.worker_dashboard, name='worker_dashboard'),
    
    # Заказы
    path('manager/create-order/', views.create_order, name='create_order'),
    
    # Работа
    path('worker/add-work/<int:order_stage_id>/', views.add_work, name='add_work'),
    
    # Склад
    path('manager/warehouse/', views.warehouse, name='warehouse'),
    path('manager/warehouse/<int:warehouse_item_id>/mark-sold/', views.mark_sold, name='mark_sold'),
    
    # Касса
    path('manager/close-shift/', views.close_shift, name='close_shift'),
    path('manager/cash-history/', views.cash_history, name='cash_history'),
    
    # Выплаты
    path('manager/create-payout/', views.create_payout, name='create_payout'),
    path('worker/accept-payout/<int:payout_id>/', views.accept_payout, name='accept_payout'),
    
    # Управление товарами
    path('manager/products/', views.manage_products, name='manage_products'),
    path('manager/products/create/', views.create_product, name='create_product'),
    path('manager/stages/create/', views.create_stage, name='create_stage'),
    path('manager/categories/create/', views.create_category, name='create_category'),
    
    # API
    path('api/product/<int:product_id>/', views.get_product_info, name='get_product_info'),
    path('api/worker/<int:worker_id>/balance/', views.get_worker_balance, name='get_worker_balance'),
]
