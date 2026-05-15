from django.contrib import admin
from django.utils.html import format_html

from .models import (
    StockItem,
    Vendor,
    Terminal,
    TerminalAccess,
    PurchaseOrder,
    PurchaseOrderItem,
    VendorChallan,
    VendorChallanItem,
    Requisition,
    RequisitionItem,
    InternalChallan,
    InternalChallanItem,
    StockMovement,
    StockAdjustment,
    StockAdjustmentItem,
    DocumentNumberSequence,
)


# =============================================================================
# INLINE ADMINS
# =============================================================================

class PurchaseOrderItemInline(admin.TabularInline):
    model = PurchaseOrderItem
    extra = 1
    fields = ('item', 'quantity', 'unit', 'rate', 'tax_percent', 'quantity_received', 'remarks')
    readonly_fields = ('quantity_received',)
    autocomplete_fields = ('item',)


class VendorChallanItemInline(admin.TabularInline):
    model = VendorChallanItem
    extra = 1
    fields = (
        'item', 'po_item', 'quantity', 'unit', 'condition',
        'rate', 'material_make', 'material_model', 'serial_number', 'remarks'
    )
    autocomplete_fields = ('item', 'po_item')


class RequisitionItemInline(admin.TabularInline):
    model = RequisitionItem
    extra = 1
    fields = (
        'item', 'quantity_requested', 'quantity_approved',
        'quantity_issued', 'unit', 'remarks', 'approval_remarks'
    )
    readonly_fields = ('quantity_issued',)
    autocomplete_fields = ('item',)


class InternalChallanItemInline(admin.TabularInline):
    model = InternalChallanItem
    extra = 1
    fields = (
        'item', 'requisition_item', 'quantity', 'unit', 'condition',
        'material_make', 'material_model', 'serial_number', 'return_reason', 'remarks'
    )
    autocomplete_fields = ('item', 'requisition_item')


class StockAdjustmentItemInline(admin.TabularInline):
    model = StockAdjustmentItem
    extra = 1
    fields = ('item', 'condition', 'system_quantity', 'physical_quantity', 'unit', 'remarks')
    readonly_fields = ('system_quantity',)
    autocomplete_fields = ('item',)


class TerminalAccessInline(admin.TabularInline):
    model = TerminalAccess
    extra = 1
    fields = ('user', 'access_level', 'is_active', 'granted_by')
    autocomplete_fields = ('user', 'granted_by')


# =============================================================================
# MASTER ADMINS
# =============================================================================

@admin.register(StockItem)
class StockItemAdmin(admin.ModelAdmin):
    list_display = (
        'material_code', 'material_name', 'material_type',
        'unit', 'minimum_stock', 'is_active'
    )
    list_filter = ('material_type', 'unit', 'is_active')
    search_fields = ('material_code', 'material_name', 'description', 'hsn_code')
    ordering = ('material_name',)
    
    fieldsets = (
        (None, {
            'fields': ('material_code', 'material_name', 'material_type', 'unit')
        }),
        ('Details', {
            'fields': ('description', 'hsn_code', 'minimum_stock')
        }),
        ('Status', {
            'fields': ('is_active',)
        }),
    )


@admin.register(Vendor)
class VendorAdmin(admin.ModelAdmin):
    list_display = (
        'name', 'vendor_code', 'vendor_type', 'contact_person',
        'phone', 'city', 'is_active'
    )
    list_filter = ('vendor_type', 'is_active', 'city', 'state')
    search_fields = ('name', 'vendor_code', 'contact_person', 'phone', 'email', 'gst_number')
    ordering = ('name',)
    
    fieldsets = (
        (None, {
            'fields': ('name', 'vendor_code', 'vendor_type')
        }),
        ('Contact', {
            'fields': ('contact_person', 'phone', 'alternate_phone', 'email')
        }),
        ('Address', {
            'fields': ('address', 'city', 'state', 'pincode')
        }),
        ('Tax & Bank Details', {
            'fields': ('gst_number', 'pan_number', 'bank_name', 'bank_account', 'bank_ifsc'),
            'classes': ('collapse',)
        }),
        ('Status', {
            'fields': ('is_active',)
        }),
    )


@admin.register(Terminal)
class TerminalAdmin(admin.ModelAdmin):
    list_display = (
        'location_code', 'location_name', 'category',
        'get_supervisor_name', 'city', 'is_active'
    )
    list_filter = ('category', 'is_active', 'city', 'state')
    search_fields = (
        'location_code', 'location_name', 'city',
        'supervisor__first_name', 'supervisor__last_name', 'supervisor__email'
    )
    ordering = ('location_name',)
    autocomplete_fields = ('parent', 'vendor', 'supervisor', 'alternate_supervisor')
    inlines = [TerminalAccessInline]
    
    fieldsets = (
        (None, {
            'fields': ('location_code', 'location_name', 'category', 'parent')
        }),
        ('Supervisor', {
            'fields': ('supervisor', 'alternate_supervisor', 'contact_phone', 'contact_email')
        }),
        ('Vendor Link', {
            'fields': ('vendor',),
            'classes': ('collapse',),
            'description': 'Only for Repair Vendor type terminals'
        }),
        ('Address', {
            'fields': ('address', 'city', 'state', 'pincode', 'location_lat_long')
        }),
        ('Rental Details', {
            'fields': ('rent_amount', 'next_renewal_date', 'renewal_period_months'),
            'classes': ('collapse',)
        }),
        ('Other', {
            'fields': ('description', 'is_active')
        }),
    )
    
    @admin.display(description='Supervisor')
    def get_supervisor_name(self, obj):
        if obj.supervisor:
            return obj.supervisor.get_full_name()
        return '-'


@admin.register(TerminalAccess)
class TerminalAccessAdmin(admin.ModelAdmin):
    list_display = ('user', 'terminal', 'access_level', 'is_active', 'granted_at')
    list_filter = ('access_level', 'is_active', 'terminal')
    search_fields = ('user__email', 'user__first_name', 'terminal__location_name')
    autocomplete_fields = ('user', 'terminal', 'granted_by')


# =============================================================================
# PURCHASE ORDER ADMIN
# =============================================================================

@admin.register(PurchaseOrder)
class PurchaseOrderAdmin(admin.ModelAdmin):
    list_display = (
        'po_number', 'po_date', 'vendor', 'delivery_location',
        'status', 'total_amount', 'created_by'
    )
    list_filter = ('status', 'po_date', 'vendor', 'delivery_location')
    search_fields = ('po_number', 'vendor__name', 'created_by__email')
    date_hierarchy = 'po_date'
    ordering = ('-po_date', '-id')
    autocomplete_fields = ('vendor', 'delivery_location', 'created_by', 'approved_by')
    inlines = [PurchaseOrderItemInline]
    readonly_fields = ('subtotal', 'tax_amount', 'total_amount', 'created_at', 'updated_at')
    
    fieldsets = (
        (None, {
            'fields': ('po_number', 'po_date', 'vendor', 'delivery_location', 'expected_delivery_date')
        }),
        ('Status', {
            'fields': ('status',)
        }),
        ('Amounts', {
            'fields': ('subtotal', 'tax_amount', 'discount_amount', 'total_amount'),
            'classes': ('collapse',)
        }),
        ('Terms & Remarks', {
            'fields': ('terms_and_conditions', 'remarks'),
            'classes': ('collapse',)
        }),
        ('Approval', {
            'fields': ('created_by', 'approved_by', 'approved_at'),
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )


@admin.register(PurchaseOrderItem)
class PurchaseOrderItemAdmin(admin.ModelAdmin):
    list_display = ('po', 'item', 'quantity', 'unit', 'rate', 'quantity_received')
    list_filter = ('po__status', 'unit')
    search_fields = ('po__po_number', 'item__material_code', 'item__material_name')
    autocomplete_fields = ('po', 'item')


# =============================================================================
# VENDOR CHALLAN ADMIN
# =============================================================================

@admin.register(VendorChallan)
class VendorChallanAdmin(admin.ModelAdmin):
    list_display = (
        'challan_number', 'challan_date', 'vendor', 'challan_type',
        'receiving_location', 'status', 'received_by'
    )
    list_filter = ('status', 'challan_type', 'challan_date', 'vendor', 'receiving_location')
    search_fields = (
        'challan_number', 'vendor_challan_number', 'vendor__name',
        'gate_pass_no', 'received_by__email'
    )
    date_hierarchy = 'challan_date'
    ordering = ('-challan_date', '-id')
    autocomplete_fields = ('po', 'vendor', 'receiving_location', 'received_by', 'checked_by', 'posted_by')
    inlines = [VendorChallanItemInline]
    readonly_fields = ('posted_at', 'created_at', 'updated_at')
    
    fieldsets = (
        (None, {
            'fields': (
                'challan_number', 'vendor_challan_number', 'challan_date',
                'challan_type', 'po', 'vendor', 'receiving_location'
            )
        }),
        ('Transport', {
            'fields': ('gate_pass_no', 'vehicle_number', 'driver_name', 'driver_phone'),
            'classes': ('collapse',)
        }),
        ('Status & Processing', {
            'fields': ('status', 'received_by', 'checked_by', 'posted_by', 'posted_at')
        }),
        ('Remarks', {
            'fields': ('remarks',),
            'classes': ('collapse',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )


@admin.register(VendorChallanItem)
class VendorChallanItemAdmin(admin.ModelAdmin):
    list_display = ('challan', 'item', 'quantity', 'unit', 'condition', 'rate')
    list_filter = ('condition', 'unit', 'challan__status')
    search_fields = ('challan__challan_number', 'item__material_code', 'serial_number')
    autocomplete_fields = ('challan', 'po_item', 'item')


# =============================================================================
# REQUISITION ADMIN
# =============================================================================

@admin.register(Requisition)
class RequisitionAdmin(admin.ModelAdmin):
    list_display = (
        'requisition_number', 'requisition_date', 'from_location', 'to_location',
        'priority', 'status', 'requested_by'
    )
    list_filter = ('status', 'priority', 'requisition_date', 'from_location', 'to_location')
    search_fields = (
        'requisition_number', 'from_location__location_name',
        'to_location__location_name', 'requested_by__email'
    )
    date_hierarchy = 'requisition_date'
    ordering = ('-requisition_date', '-id')
    autocomplete_fields = (
        'from_location', 'to_location', 'requested_by',
        'approved_by', 'rejected_by'
    )
    inlines = [RequisitionItemInline]
    readonly_fields = ('approved_at', 'rejected_at', 'created_at', 'updated_at')
    
    fieldsets = (
        (None, {
            'fields': (
                'requisition_number', 'requisition_date',
                'from_location', 'to_location', 'priority', 'required_by_date'
            )
        }),
        ('Status', {
            'fields': ('status',)
        }),
        ('Request Details', {
            'fields': ('requested_by', 'purpose', 'remarks')
        }),
        ('Approval', {
            'fields': ('approved_by', 'approved_at', 'approval_remarks'),
            'classes': ('collapse',)
        }),
        ('Rejection', {
            'fields': ('rejected_by', 'rejected_at', 'rejection_remarks'),
            'classes': ('collapse',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )


@admin.register(RequisitionItem)
class RequisitionItemAdmin(admin.ModelAdmin):
    list_display = (
        'requisition', 'item', 'quantity_requested',
        'quantity_approved', 'quantity_issued', 'unit'
    )
    list_filter = ('requisition__status', 'unit')
    search_fields = ('requisition__requisition_number', 'item__material_code')
    autocomplete_fields = ('requisition', 'item')


# =============================================================================
# INTERNAL CHALLAN ADMIN
# =============================================================================

@admin.register(InternalChallan)
class InternalChallanAdmin(admin.ModelAdmin):
    list_display = (
        'challan_number', 'challan_date', 'purpose',
        'from_location', 'to_location', 'status', 'created_by'
    )
    list_filter = ('status', 'purpose', 'challan_date', 'from_location', 'to_location')
    search_fields = (
        'challan_number', 'gate_pass_number',
        'from_location__location_name', 'to_location__location_name'
    )
    date_hierarchy = 'challan_date'
    ordering = ('-challan_date', '-id')
    autocomplete_fields = (
        'from_location', 'to_location', 'requisition', 'vendor',
        'created_by', 'issued_by', 'received_by', 'approved_by', 'posted_by'
    )
    inlines = [InternalChallanItemInline]
    readonly_fields = ('approved_at', 'posted_at', 'created_at', 'updated_at')
    
    fieldsets = (
        (None, {
            'fields': (
                'challan_number', 'gate_pass_number', 'challan_date',
                'purpose', 'from_location', 'to_location'
            )
        }),
        ('References', {
            'fields': ('requisition', 'vendor', 'vendor_challan_number'),
            'classes': ('collapse',)
        }),
        ('Status', {
            'fields': ('status',)
        }),
        ('Transport', {
            'fields': ('vehicle_number', 'driver_name', 'driver_phone', 'transporter_name'),
            'classes': ('collapse',)
        }),
        ('Personnel', {
            'fields': (
                'created_by', 'issued_by', 'received_by',
                'approved_by', 'approved_at', 'posted_by', 'posted_at'
            )
        }),
        ('Dates', {
            'fields': ('dispatch_date', 'received_date'),
            'classes': ('collapse',)
        }),
        ('Remarks', {
            'fields': ('remarks', 'receiving_remarks'),
            'classes': ('collapse',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )


@admin.register(InternalChallanItem)
class InternalChallanItemAdmin(admin.ModelAdmin):
    list_display = ('challan', 'item', 'quantity', 'unit', 'condition')
    list_filter = ('condition', 'unit', 'challan__status', 'challan__purpose')
    search_fields = ('challan__challan_number', 'item__material_code', 'serial_number')
    autocomplete_fields = ('challan', 'requisition_item', 'item')


# =============================================================================
# STOCK MOVEMENT ADMIN
# =============================================================================

@admin.register(StockMovement)
class StockMovementAdmin(admin.ModelAdmin):
    list_display = (
        'date', 'terminal', 'item', 'movement_type', 'reason',
        'quantity', 'unit', 'condition', 'gate_pass_number'
    )
    list_filter = (
        'movement_type', 'reason', 'condition', 'date',
        'terminal', 'item__material_type'
    )
    search_fields = (
        'terminal__location_name', 'item__material_code', 'item__material_name',
        'po_number', 'vendor_challan_number', 'internal_challan_number',
        'gate_pass_number', 'serial_number', 'counterparty'
    )
    date_hierarchy = 'date'
    ordering = ('-date', '-id')
    autocomplete_fields = (
        'terminal', 'item', 'po', 'vendor_challan',
        'internal_challan', 'requisition', 'adjustment',
        'handled_by', 'created_by'
    )
    readonly_fields = ('created_at',)
    
    fieldsets = (
        (None, {
            'fields': ('terminal', 'item', 'date', 'movement_type', 'reason')
        }),
        ('Quantity', {
            'fields': ('quantity', 'unit', 'condition', 'rate')
        }),
        ('Document References', {
            'fields': (
                'po', 'po_number', 'vendor_challan', 'vendor_challan_number',
                'internal_challan', 'internal_challan_number',
                'requisition', 'requisition_number', 'adjustment', 'gate_pass_number'
            ),
            'classes': ('collapse',)
        }),
        ('Asset Details', {
            'fields': ('material_make', 'material_model', 'serial_number'),
            'classes': ('collapse',)
        }),
        ('Other', {
            'fields': ('counterparty', 'handled_by', 'created_by', 'remarks')
        }),
        ('Timestamps', {
            'fields': ('created_at',),
            'classes': ('collapse',)
        }),
    )
    
    def has_add_permission(self, request):
        # Stock movements should be created via challan posting, not manually
        return request.user.is_superuser
    
    def has_change_permission(self, request, obj=None):
        return request.user.is_superuser
    
    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser


# =============================================================================
# STOCK ADJUSTMENT ADMIN
# =============================================================================

@admin.register(StockAdjustment)
class StockAdjustmentAdmin(admin.ModelAdmin):
    list_display = (
        'adjustment_number', 'adjustment_date', 'terminal',
        'adjustment_type', 'status', 'adjusted_by'
    )
    list_filter = ('status', 'adjustment_type', 'adjustment_date', 'terminal')
    search_fields = ('adjustment_number', 'terminal__location_name', 'reason')
    date_hierarchy = 'adjustment_date'
    ordering = ('-adjustment_date', '-id')
    autocomplete_fields = ('terminal', 'adjusted_by', 'approved_by', 'posted_by')
    inlines = [StockAdjustmentItemInline]
    readonly_fields = ('posted_at', 'created_at', 'updated_at')
    
    fieldsets = (
        (None, {
            'fields': (
                'adjustment_number', 'adjustment_date', 'terminal',
                'adjustment_type', 'status'
            )
        }),
        ('Details', {
            'fields': ('reason',)
        }),
        ('Personnel', {
            'fields': ('adjusted_by', 'approved_by', 'posted_by', 'posted_at')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )


@admin.register(StockAdjustmentItem)
class StockAdjustmentItemAdmin(admin.ModelAdmin):
    list_display = (
        'adjustment', 'item', 'condition',
        'system_quantity', 'physical_quantity', 'unit', 'get_difference'
    )
    list_filter = ('condition', 'unit', 'adjustment__status')
    search_fields = ('adjustment__adjustment_number', 'item__material_code')
    autocomplete_fields = ('adjustment', 'item')
    
    @admin.display(description='Difference')
    def get_difference(self, obj):
        diff = obj.difference
        if diff > 0:
            return format_html('<span style="color: green;">+{}</span>', diff)
        elif diff < 0:
            return format_html('<span style="color: red;">{}</span>', diff)
        return diff


# =============================================================================
# DOCUMENT SEQUENCE ADMIN
# =============================================================================

@admin.register(DocumentNumberSequence)
class DocumentNumberSequenceAdmin(admin.ModelAdmin):
    list_display = (
        'document_type', 'prefix', 'current_number',
        'padding', 'financial_year', 'reset_annually'
    )
    list_filter = ('document_type', 'reset_annually')
    search_fields = ('prefix', 'financial_year')