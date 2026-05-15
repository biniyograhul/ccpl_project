from django.urls import path
from . import views

urlpatterns = [
    # Home / dashboard for this app
    path('', views.home, name='home'),

    # Master: Materials
    path('materials/', views.stock_list, name='material_list'),
    path('materials/add/', views.add_stock_item, name='add_stock_item'),

    # Master: Terminals
    path('terminals/', views.terminal_list, name='terminal_list'),
    path('terminals/add/', views.add_terminal, name='add_terminal'),

    # Transactions
    path('movements/', views.movement_list, name='movement_list'),
    path('movements/receive/', views.receive_stock, name='receive_stock'),
    path('movements/issue/', views.issue_stock, name='issue_stock'),

    # Per-terminal stock summary
    path(
        'terminals/<int:terminal_id>/stock/',
        views.terminal_stock_summary,
        name='terminal_stock_summary',
    ),
]