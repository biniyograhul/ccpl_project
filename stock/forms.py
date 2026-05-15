from django import forms
from .models import StockItem, Terminal, StockMovement


class StockItemForm(forms.ModelForm):
    class Meta:
        model = StockItem
        fields = '__all__'


class TerminalForm(forms.ModelForm):
    class Meta:
        model = Terminal
        fields = '__all__'


class StockReceiveForm(forms.ModelForm):
    """Form for receiving material (IN)."""

    class Meta:
        model = StockMovement
        # movement_type will be set in the view
        exclude = ['movement_type']
        # or explicitly list fields:
        # fields = [
        #     'terminal', 'item', 'date', 'counterparty',
        #     'quantity', 'unit',
        #     'docket_no', 'gate_pass_no',
        #     'handled_by',
        #     'material_make', 'material_model', 'material_sl_no',
        #     'remarks',
        # ]


class StockIssueForm(forms.ModelForm):
    """Form for issuing/using material (OUT)."""

    class Meta:
        model = StockMovement
        exclude = ['movement_type']