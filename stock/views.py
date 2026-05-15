from datetime import date

from django.db.models import Sum, Q
from django.shortcuts import render, redirect, get_object_or_404

from .forms import (
    StockItemForm,
    TerminalForm,
    StockReceiveForm,
    StockIssueForm,
)
from .models import StockItem, Terminal, StockMovement


def home(request):
    return render(request, 'stock/home.html')


# ---------- Master: Materials ----------

def add_stock_item(request):
    if request.method == 'POST':
        form = StockItemForm(request.POST)
        if form.is_valid():
            form.save()
            # URL name is 'material_list' (see urls.py below)
            return redirect('material_list')
    else:
        form = StockItemForm()

    return render(request, 'stock/add_stock_item.html', {'form': form})


def stock_list(request):
    items = StockItem.objects.all().order_by('material_name')
    return render(request, 'stock/stock_list.html', {'items': items})


# ---------- Master: Terminals ----------

def add_terminal(request):
    if request.method == 'POST':
        form = TerminalForm(request.POST)
        if form.is_valid():
            form.save()
            return redirect('terminal_list')
    else:
        form = TerminalForm()

    return render(request, 'stock/add_terminal.html', {'form': form})


def terminal_list(request):
    terminals = Terminal.objects.all().order_by('id')
    return render(request, 'stock/terminal_list.html', {'terminals': terminals})


# ---------- Transactions: Receive / Issue ----------

def receive_stock(request):
    """
    Create an IN (received) movement.
    """
    if request.method == 'POST':
        form = StockReceiveForm(request.POST)
        if form.is_valid():
            movement = form.save(commit=False)
            movement.movement_type = 'IN'
            movement.save()
            return redirect('movement_list')
    else:
        form = StockReceiveForm(initial={'date': date.today()})

    return render(request, 'stock/receive_stock.html', {'form': form})


def issue_stock(request):
    """
    Create an OUT (issued) movement.
    """
    if request.method == 'POST':
        form = StockIssueForm(request.POST)
        if form.is_valid():
            movement = form.save(commit=False)
            movement.movement_type = 'OUT'
            movement.save()
            return redirect('movement_list')
    else:
        form = StockIssueForm(initial={'date': date.today()})

    return render(request, 'stock/issue_stock.html', {'form': form})


def movement_list(request):
    """
    List all stock movements (received + issued), newest first.
    """
    movements = (
        StockMovement.objects
        .select_related('terminal', 'item')
        .order_by('-date', '-id')
    )
    return render(request, 'stock/movement_list.html', {'movements': movements})


# ---------- Per-terminal stock summary ----------

def terminal_stock_summary(request, terminal_id):
    """
    For one terminal:
      - total received per item
      - total issued per item
      - balance = received - issued (computed in template)
    """
    terminal = get_object_or_404(Terminal, pk=terminal_id)

    summary = (
        StockMovement.objects
        .filter(terminal=terminal)
        .values(
            'item__id',
            'item__material_name',
            'item__material_code',
            'unit',
        )
        .annotate(
            received_qty=Sum(
                'quantity',
                filter=Q(movement_type='IN')
            ),
            issued_qty=Sum(
                'quantity',
                filter=Q(movement_type='OUT')
            ),
        )
        .order_by('item__material_name')
    )

    return render(request, 'stock/terminal_stock_summary.html', {
        'terminal': terminal,
        'summary': summary,
    })