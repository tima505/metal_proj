"""
Формы для системы управления производством.
"""
from django import forms
from django.contrib.auth.forms import AuthenticationForm
from crispy_forms.helper import FormHelper
from crispy_forms.layout import Layout, Row, Column, Submit, HTML
from crispy_tailwind.layout import Button
from .models import (
    User, Category, Stage, Product, Order, 
    PayoutLog, DailyCashReport
)
from decimal import Decimal


class LoginForm(AuthenticationForm):
    """Форма входа в систему."""
    username = forms.CharField(
        label='Имя пользователя',
        widget=forms.TextInput(attrs={
            'class': 'w-full px-4 py-2 bg-gray-800 border border-gray-700 rounded-lg text-gray-200 focus:outline-none focus:ring-2 focus:ring-red-500',
            'placeholder': 'Введите имя пользователя'
        })
    )
    password = forms.CharField(
        label='Пароль',
        widget=forms.PasswordInput(attrs={
            'class': 'w-full px-4 py-2 bg-gray-800 border border-gray-700 rounded-lg text-gray-200 focus:outline-none focus:ring-2 focus:ring-red-500',
            'placeholder': 'Введите пароль'
        })
    )
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.helper = FormHelper()
        self.helper.form_method = 'post'
        self.helper.form_class = 'space-y-4'
        self.helper.layout = Layout(
            'username',
            'password',
            Submit('submit', 'Войти', css_class='w-full bg-red-600 hover:bg-red-700 text-white font-bold py-2 px-4 rounded-lg')
        )


class CategoryForm(forms.ModelForm):
    """Форма создания/редактирования категории."""
    class Meta:
        model = Category
        fields = ['name']
        widgets = {
            'name': forms.TextInput(attrs={
                'class': 'w-full px-4 py-2 bg-gray-800 border border-gray-700 rounded-lg text-gray-200 focus:outline-none focus:ring-2 focus:ring-red-500'
            })
        }


class StageForm(forms.ModelForm):
    """Форма создания/редактирования этапа производства."""
    class Meta:
        model = Stage
        fields = ['name', 'wage_per_unit']
        widgets = {
            'name': forms.TextInput(attrs={
                'class': 'w-full px-4 py-2 bg-gray-800 border border-gray-700 rounded-lg text-gray-200 focus:outline-none focus:ring-2 focus:ring-red-500'
            }),
            'wage_per_unit': forms.NumberInput(attrs={
                'class': 'w-full px-4 py-2 bg-gray-800 border border-gray-700 rounded-lg text-gray-200 focus:outline-none focus:ring-2 focus:ring-red-500',
                'step': '1',
                'min': '0'
            })
        }


class ProductForm(forms.ModelForm):
    """Форма создания/редактирования товара."""
    class Meta:
        model = Product
        fields = [
            'name', 'category', 'material_cost',
            'retail_price', 'wholesale_price', 'kaspi_price', 'stages'
        ]
        widgets = {
            'name': forms.TextInput(attrs={
                'class': 'w-full px-4 py-2 bg-gray-800 border border-gray-700 rounded-lg text-gray-200 focus:outline-none focus:ring-2 focus:ring-red-500'
            }),
            'category': forms.Select(attrs={
                'class': 'w-full px-4 py-2 bg-gray-800 border border-gray-700 rounded-lg text-gray-200 focus:outline-none focus:ring-2 focus:ring-red-500'
            }),
            'material_cost': forms.NumberInput(attrs={
                'class': 'w-full px-4 py-2 bg-gray-800 border border-gray-700 rounded-lg text-gray-200 focus:outline-none focus:ring-2 focus:ring-red-500',
                'step': '0.01',
                'min': '0'
            }),
            'retail_price': forms.NumberInput(attrs={
                'class': 'w-full px-4 py-2 bg-gray-800 border border-gray-700 rounded-lg text-gray-200 focus:outline-none focus:ring-2 focus:ring-red-500',
                'step': '0.01',
                'min': '0'
            }),
            'wholesale_price': forms.NumberInput(attrs={
                'class': 'w-full px-4 py-2 bg-gray-800 border border-gray-700 rounded-lg text-gray-200 focus:outline-none focus:ring-2 focus:ring-red-500',
                'step': '0.01',
                'min': '0'
            }),
            'kaspi_price': forms.NumberInput(attrs={
                'class': 'w-full px-4 py-2 bg-gray-800 border border-gray-700 rounded-lg text-gray-200 focus:outline-none focus:ring-2 focus:ring-red-500',
                'step': '0.01',
                'min': '0'
            }),
            # Отображаем этапы как список чекбоксов,
            # чтобы можно было удобно выбрать несколько,
            # не зажимая Ctrl.
            'stages': forms.CheckboxSelectMultiple(attrs={
                'class': 'space-y-2 text-gray-200'
            }),
        }


class OrderCreateForm(forms.ModelForm):
    """Форма создания заказа."""
    class Meta:
        model = Order
        fields = ['name', 'product', 'quantity', 'deadline']
        widgets = {
            'name': forms.TextInput(attrs={
                'class': 'w-full px-4 py-2 bg-gray-800 border border-gray-700 rounded-lg text-gray-200 focus:outline-none focus:ring-2 focus:ring-red-500',
                'placeholder': 'Название заказа'
            }),
            'product': forms.Select(attrs={
                'class': 'w-full px-4 py-2 bg-gray-800 border border-gray-700 rounded-lg text-gray-200 focus:outline-none focus:ring-2 focus:ring-red-500',
                'id': 'id_product'
            }),
            'quantity': forms.NumberInput(attrs={
                'class': 'w-full px-4 py-2 bg-gray-800 border border-gray-700 rounded-lg text-gray-200 focus:outline-none focus:ring-2 focus:ring-red-500',
                'min': '1',
                'value': '1'
            }),
            'deadline': forms.DateInput(attrs={
                'class': 'w-full px-4 py-2 bg-gray-800 border border-gray-700 rounded-lg text-gray-200 focus:outline-none focus:ring-2 focus:ring-red-500',
                'type': 'date'
            })
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['deadline'].required = False


class PayoutForm(forms.ModelForm):
    """Форма создания выплаты рабочему."""
    class Meta:
        model = PayoutLog
        fields = ['worker', 'amount']
        widgets = {
            'worker': forms.Select(attrs={
                'class': 'w-full px-4 py-2 bg-gray-800 border border-gray-700 rounded-lg text-gray-200 focus:outline-none focus:ring-2 focus:ring-red-500'
            }),
            'amount': forms.NumberInput(attrs={
                'class': 'w-full px-4 py-2 bg-gray-800 border border-gray-700 rounded-lg text-gray-200 focus:outline-none focus:ring-2 focus:ring-red-500',
                'step': '0.01',
                'min': '0'
            })
        }
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields['worker'].queryset = User.objects.filter(role='worker')


class DailyCashReportForm(forms.ModelForm):
    """Форма закрытия смены (создания отчёта по кассе)."""
    class Meta:
        model = DailyCashReport
        fields = ['date', 'other_expense']
        widgets = {
            'date': forms.DateInput(attrs={
                'class': 'w-full px-4 py-2 bg-gray-800 border border-gray-700 rounded-lg text-gray-200 focus:outline-none focus:ring-2 focus:ring-red-500',
                'type': 'date'
            }),
            'other_expense': forms.NumberInput(attrs={
                'class': 'w-full px-4 py-2 bg-gray-800 border border-gray-700 rounded-lg text-gray-200 focus:outline-none focus:ring-2 focus:ring-red-500',
                'step': '0.01',
                'min': '0',
                'value': '0'
            })
        }
