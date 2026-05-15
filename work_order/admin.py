from decimal import Decimal

from django.contrib import admin
from django.shortcuts import get_object_or_404
from django.template.response import TemplateResponse
from django.urls import path

from .models import WorkOrder, Vendor, WorkOrderMaterial


class WorkOrderMaterialInline(admin.TabularInline):
    model = WorkOrderMaterial
    extra = 1
    readonly_fields = ('amount',)
    fields = (
        'description',
        'quantity_issued',   # label: "Quantity (Issued/Returned)"
        'unit',
        'rate',
        'amount',
    )


@admin.register(WorkOrder)
class WorkOrderAdmin(admin.ModelAdmin):
    list_display = ('id', 'workorder_number', 'date', 'vendor', 'type_of_work', 'sector_of_work')
    list_filter = ('sector_of_work', 'type_of_work', 'vendor')
    search_fields = ('workorder_number', 'lco_name', 'lco_code', 'vendor__name')
    inlines = [WorkOrderMaterialInline]

    # use custom change form template to add "Print / PDF" button
    change_form_template = "admin/work_order/workorder/change_form.html"

    # add extra admin URL: /admin/work_order/workorder/<id>/print/
    def get_urls(self):
        urls = super().get_urls()
        custom_urls = [
            path(
                "<path:object_id>/print/",
                self.admin_site.admin_view(self.print_work_order),
                name="work_order_workorder_print",
            ),
        ]
        return custom_urls + urls

    def print_work_order(self, request, object_id, *args, **kwargs):
        """
        Admin view that renders a single work order in printable layout.
        """
        work_order = get_object_or_404(self.model, pk=object_id)

        materials = list(work_order.materials.all())

        total_issued = sum(
            (m.quantity_issued or Decimal("0")) for m in materials
        )
        total_amount = sum(
            (m.amount or Decimal("0")) for m in materials
        )

        context = {
            **self.admin_site.each_context(request),
            "work_order": work_order,
            "materials": materials,
            "total_issued": total_issued,
            "total_amount": total_amount,
        }
        return TemplateResponse(
            request,
            "work_order/workorder_print.html",
            context,
        )


@admin.register(Vendor)
class VendorAdmin(admin.ModelAdmin):
    list_display = ('name', 'is_active')
    search_fields = ('name',)