"""
Stock Management Models for SITI Network
=========================================

Covers:
- Material master (StockItem)
- Locations / Terminals / Repair Vendors (Terminal)
- Terminal Access (TerminalAccess)
- Vendor master (Vendor)
- Purchase Orders (PurchaseOrder, PurchaseOrderItem)
- Vendor Challans / Goods Receipt (VendorChallan, VendorChallanItem)
- Internal Requisitions (Requisition, RequisitionItem)
- Internal Challans / Gatepass (InternalChallan, InternalChallanItem)
- Stock Ledger (StockMovement)
- Stock Adjustment (StockAdjustment, StockAdjustmentItem)

Migration commands:
    docker compose run --rm web python manage.py makemigrations stock
    docker compose run --rm web python manage.py migrate
"""

from django.db import models
from django.conf import settings
from django.core.validators import MinValueValidator
from django.utils import timezone
from decimal import Decimal


# =============================================================================
# SHARED CHOICES
# =============================================================================

class MaterialType(models.TextChoices):
    CONSUMABLE = 'CONSUMABLE', 'Consumable'
    ASSET = 'ASSET', 'Asset'


class UnitChoices(models.TextChoices):
    PCS = 'Pcs', 'Pcs'
    METER = 'Meter', 'Meter'
    GRAM = 'Gram', 'Gram'
    ML = 'Ml', 'Ml'
    KG = 'Kg', 'Kg'
    LITER = 'Liter', 'Liter'
    SET = 'Set', 'Set'
    ROLL = 'Roll', 'Roll'
    BOX = 'Box', 'Box'
    PAIR = 'Pair', 'Pair'


class ItemCondition(models.TextChoices):
    GOOD = 'GOOD', 'Good / Serviceable'
    FAULTY = 'FAULTY', 'Faulty'
    UNDER_REPAIR = 'UNDER_REPAIR', 'Under Repair'
    REPAIRED = 'REPAIRED', 'Repaired'
    SCRAP = 'SCRAP', 'Scrap / Not Usable'


class TerminalType(models.TextChoices):
    NOC_STB = 'NOC_STB', 'NOC & STB'
    NOC = 'NOC', 'NOC'
    STB = 'STB', 'STB'
    WAREHOUSE = 'WAREHOUSE', 'Warehouse'
    HUB = 'HUB', 'Consumer Hub'
    REPAIR_VENDOR = 'REPAIR_VENDOR', 'Repair Vendor'
    FIELD = 'FIELD', 'Field Location'


# =============================================================================
# MASTER TABLES
# =============================================================================

class StockItem(models.Model):
    """
    Master list of all materials / items that can be stocked.
    """
    material_name = models.CharField(max_length=100)
    material_code = models.CharField(max_length=50, unique=True)
    material_type = models.CharField(
        max_length=20,
        choices=MaterialType.choices,
        default=MaterialType.CONSUMABLE,
    )
    unit = models.CharField(
        max_length=20,
        choices=UnitChoices.choices,
        default=UnitChoices.PCS,
    )
    description = models.TextField(blank=True)
    
    # Optional fields for better tracking
    hsn_code = models.CharField(max_length=20, blank=True, help_text='HSN/SAC Code for GST')
    minimum_stock = models.DecimalField(
        max_digits=12,
        decimal_places=3,
        default=0,
        help_text='Minimum stock level for alerts',
    )
    
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['material_name']
        verbose_name = 'Stock Item'
        verbose_name_plural = 'Stock Items'

    def __str__(self):
        return f"{self.material_name} ({self.material_code})"


class Vendor(models.Model):
    """
    Vendor master - both suppliers and repair vendors.
    """
    class VendorType(models.TextChoices):
        SUPPLIER = 'SUPPLIER', 'Supplier'
        REPAIR = 'REPAIR', 'Repair Vendor'
        BOTH = 'BOTH', 'Supplier & Repair'

    name = models.CharField(max_length=200, unique=True)
    vendor_code = models.CharField(max_length=50, unique=True, blank=True, null=True)
    vendor_type = models.CharField(
        max_length=20,
        choices=VendorType.choices,
        default=VendorType.SUPPLIER,
    )
    
    contact_person = models.CharField(max_length=100, blank=True)
    phone = models.CharField(max_length=30, blank=True)
    alternate_phone = models.CharField(max_length=30, blank=True)
    email = models.EmailField(blank=True)
    
    address = models.TextField(blank=True)
    city = models.CharField(max_length=50, blank=True)
    state = models.CharField(max_length=50, blank=True)
    pincode = models.CharField(max_length=10, blank=True)
    
    gst_number = models.CharField(max_length=20, blank=True)
    pan_number = models.CharField(max_length=15, blank=True)
    
    bank_name = models.CharField(max_length=100, blank=True)
    bank_account = models.CharField(max_length=30, blank=True)
    bank_ifsc = models.CharField(max_length=15, blank=True)
    
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['name']
        verbose_name = 'Vendor'
        verbose_name_plural = 'Vendors'

    def __str__(self):
        return self.name


class Terminal(models.Model):
    """
    All locations: Warehouses, Hubs, NOC/STB sites, Repair Vendors, etc.
    """
    location_name = models.CharField(max_length=100, unique=True)
    location_code = models.CharField(max_length=50, unique=True)
    category = models.CharField(
        max_length=20,
        choices=TerminalType.choices,
        default=TerminalType.HUB,
    )
    
    # For hierarchical locations (sub-warehouses, etc.)
    parent = models.ForeignKey(
        'self',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='children',
        help_text='Parent location (e.g., main warehouse for sub-locations)',
    )
    
    # Link to vendor if this is a repair vendor location
    vendor = models.ForeignKey(
        Vendor,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='terminals',
        help_text='Linked vendor (for repair vendor locations)',
    )
    
    # Primary Supervisor (User)
    supervisor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='supervised_terminals',
        help_text='Primary supervisor for this location',
    )
    
    # Alternate supervisor
    alternate_supervisor = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='alternate_supervised_terminals',
        help_text='Alternate supervisor for this location',
    )
    
    # Contact (if different from supervisor)
    contact_phone = models.CharField(max_length=30, blank=True)
    contact_email = models.EmailField(blank=True)
    
    # Address
    address = models.TextField(blank=True)
    city = models.CharField(max_length=50, blank=True)
    state = models.CharField(max_length=50, blank=True)
    pincode = models.CharField(max_length=10, blank=True)
    location_lat_long = models.CharField(max_length=100, blank=True)
    
    # Rental details (for rented locations)
    rent_amount = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        null=True,
        blank=True,
    )
    next_renewal_date = models.DateField(null=True, blank=True)
    renewal_period_months = models.PositiveIntegerField(
        null=True,
        blank=True,
        help_text='Renewal period in months',
    )
    
    description = models.TextField(blank=True)
    is_active = models.BooleanField(default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['location_name']
        verbose_name = 'Terminal / Location'
        verbose_name_plural = 'Terminals / Locations'

    def __str__(self):
        return f"{self.location_name} ({self.get_category_display()})"

    @property
    def is_warehouse(self):
        return self.category == TerminalType.WAREHOUSE

    @property
    def is_repair_vendor(self):
        return self.category == TerminalType.REPAIR_VENDOR

    def get_all_supervisors(self):
        """Return list of all supervisors with access to this terminal."""
        supervisors = []
        if self.supervisor:
            supervisors.append(self.supervisor)
        if self.alternate_supervisor:
            supervisors.append(self.alternate_supervisor)
        # Add users with explicit access
        for access in self.user_access.filter(user__is_active=True):
            if access.user not in supervisors:
                supervisors.append(access.user)
        return supervisors


class TerminalAccess(models.Model):
    """
    Defines which users have access to which terminals.
    Useful when a user needs access to multiple locations.
    """
    class AccessLevel(models.TextChoices):
        VIEW = 'VIEW', 'View Only'
        REQUISITION = 'REQUISITION', 'Can Create Requisition'
        RECEIVE = 'RECEIVE', 'Can Receive Material'
        ISSUE = 'ISSUE', 'Can Issue Material'
        FULL = 'FULL', 'Full Access'

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name='terminal_access',
    )
    terminal = models.ForeignKey(
        Terminal,
        on_delete=models.CASCADE,
        related_name='user_access',
    )
    access_level = models.CharField(
        max_length=20,
        choices=AccessLevel.choices,
        default=AccessLevel.VIEW,
    )
    
    granted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='granted_accesses',
    )
    granted_at = models.DateTimeField(auto_now_add=True)
    
    is_active = models.BooleanField(default=True)

    class Meta:
        unique_together = ('user', 'terminal')
        verbose_name = 'Terminal Access'
        verbose_name_plural = 'Terminal Accesses'

    def __str__(self):
        return f"{self.user.get_full_name()} - {self.terminal.location_name} ({self.get_access_level_display()})"


# =============================================================================
# PURCHASE ORDER
# =============================================================================

class PurchaseOrder(models.Model):
    """
    Purchase Order header - for ordering materials from vendors.
    """
    class Status(models.TextChoices):
        DRAFT = 'DRAFT', 'Draft'
        PENDING_APPROVAL = 'PENDING_APPROVAL', 'Pending Approval'
        APPROVED = 'APPROVED', 'Approved'
        SENT = 'SENT', 'Sent to Vendor'
        PARTIAL = 'PARTIAL', 'Partially Received'
        RECEIVED = 'RECEIVED', 'Fully Received'
        CLOSED = 'CLOSED', 'Closed'
        CANCELLED = 'CANCELLED', 'Cancelled'

    po_number = models.CharField(max_length=50, unique=True)
    po_date = models.DateField(default=timezone.now)
    
    vendor = models.ForeignKey(
        Vendor,
        on_delete=models.PROTECT,
        related_name='purchase_orders',
    )
    
    delivery_location = models.ForeignKey(
        Terminal,
        on_delete=models.PROTECT,
        related_name='purchase_orders',
        help_text='Where materials will be delivered (usually main warehouse)',
    )
    
    expected_delivery_date = models.DateField(null=True, blank=True)
    
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
    )
    
    # Amounts
    subtotal = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    tax_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    discount_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    total_amount = models.DecimalField(max_digits=14, decimal_places=2, default=0)
    
    terms_and_conditions = models.TextField(blank=True)
    remarks = models.TextField(blank=True)
    
    # User references
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='created_purchase_orders',
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='approved_purchase_orders',
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-po_date', '-id']
        verbose_name = 'Purchase Order'
        verbose_name_plural = 'Purchase Orders'

    def __str__(self):
        return f"PO-{self.po_number} ({self.vendor.name})"

    def update_totals(self):
        """Recalculate totals from line items."""
        items = self.items.all()
        self.subtotal = sum(item.line_total for item in items)
        self.tax_amount = sum(item.tax_amount for item in items)
        self.total_amount = self.subtotal + self.tax_amount - self.discount_amount
        self.save(update_fields=['subtotal', 'tax_amount', 'total_amount'])


class PurchaseOrderItem(models.Model):
    """
    Purchase Order line items.
    """
    po = models.ForeignKey(
        PurchaseOrder,
        on_delete=models.CASCADE,
        related_name='items',
    )
    item = models.ForeignKey(
        StockItem,
        on_delete=models.PROTECT,
        related_name='po_items',
    )
    
    quantity = models.DecimalField(
        max_digits=12,
        decimal_places=3,
        validators=[MinValueValidator(Decimal('0.001'))],
    )
    unit = models.CharField(max_length=20, choices=UnitChoices.choices)
    
    rate = models.DecimalField(
        max_digits=12,
        decimal_places=2,
        default=0,
        help_text='Rate per unit',
    )
    
    tax_percent = models.DecimalField(
        max_digits=5,
        decimal_places=2,
        default=0,
        help_text='Tax percentage (e.g., 18 for 18%)',
    )
    
    # Tracking received quantity
    quantity_received = models.DecimalField(
        max_digits=12,
        decimal_places=3,
        default=0,
        help_text='Total quantity received so far',
    )
    
    remarks = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ['id']
        verbose_name = 'PO Item'
        verbose_name_plural = 'PO Items'

    def __str__(self):
        return f"{self.po.po_number} - {self.item.material_code}"

    @property
    def line_total(self):
        return self.quantity * self.rate

    @property
    def tax_amount(self):
        return self.line_total * (self.tax_percent / 100)

    @property
    def pending_quantity(self):
        return self.quantity - self.quantity_received

    @property
    def is_fully_received(self):
        return self.quantity_received >= self.quantity


# =============================================================================
# VENDOR CHALLAN (GOODS RECEIPT)
# =============================================================================

class VendorChallan(models.Model):
    """
    Goods receipt from vendor - can be against PO or direct (non-PO).
    Multiple challans can exist for one PO.
    """
    class ChallanType(models.TextChoices):
        PO = 'PO', 'Against Purchase Order'
        DIRECT = 'DIRECT', 'Direct Purchase (No PO)'
        REPAIR_RETURN = 'REPAIR_RETURN', 'Return from Repair'
        OTHER = 'OTHER', 'Other / Misc'

    class Status(models.TextChoices):
        DRAFT = 'DRAFT', 'Draft'
        POSTED = 'POSTED', 'Posted to Stock'
        CANCELLED = 'CANCELLED', 'Cancelled'

    challan_number = models.CharField(max_length=50)
    vendor_challan_number = models.CharField(
        max_length=50,
        blank=True,
        help_text="Vendor's own challan/invoice number",
    )
    challan_date = models.DateField(default=timezone.now)
    
    challan_type = models.CharField(
        max_length=20,
        choices=ChallanType.choices,
        default=ChallanType.PO,
    )
    
    # Optional PO link (null for direct purchases)
    po = models.ForeignKey(
        PurchaseOrder,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name='challans',
        help_text='Null for direct / non-PO receipts',
    )
    
    vendor = models.ForeignKey(
        Vendor,
        on_delete=models.PROTECT,
        related_name='challans',
    )
    
    receiving_location = models.ForeignKey(
        Terminal,
        on_delete=models.PROTECT,
        related_name='vendor_challans',
        help_text='Location receiving the materials (usually warehouse)',
    )
    
    gate_pass_no = models.CharField(max_length=50, blank=True)
    vehicle_number = models.CharField(max_length=30, blank=True)
    driver_name = models.CharField(max_length=100, blank=True)
    driver_phone = models.CharField(max_length=30, blank=True)
    
    # User references
    received_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='received_vendor_challans',
        help_text='User who received the material',
    )
    checked_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='checked_vendor_challans',
        help_text='User who checked/verified the material',
    )
    
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
    )
    
    remarks = models.TextField(blank=True)
    posted_at = models.DateTimeField(null=True, blank=True)
    posted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='posted_vendor_challans',
    )
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-challan_date', '-id']
        unique_together = ('challan_number', 'vendor')
        verbose_name = 'Vendor Challan'
        verbose_name_plural = 'Vendor Challans'

    def __str__(self):
        return f"VC-{self.challan_number} ({self.vendor.name})"


class VendorChallanItem(models.Model):
    """
    Line items for vendor challan (goods receipt).
    """
    challan = models.ForeignKey(
        VendorChallan,
        on_delete=models.CASCADE,
        related_name='items',
    )
    
    # Optional link to PO item (for tracking against PO)
    po_item = models.ForeignKey(
        PurchaseOrderItem,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name='received_items',
    )
    
    item = models.ForeignKey(
        StockItem,
        on_delete=models.PROTECT,
        related_name='vendor_challan_items',
    )
    
    quantity = models.DecimalField(
        max_digits=12,
        decimal_places=3,
        validators=[MinValueValidator(Decimal('0.001'))],
    )
    unit = models.CharField(max_length=20, choices=UnitChoices.choices)
    
    condition = models.CharField(
        max_length=20,
        choices=ItemCondition.choices,
        default=ItemCondition.GOOD,
        help_text='Condition of received material',
    )
    
    # Rate for direct purchases
    rate = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    
    # Asset details (for asset items)
    material_make = models.CharField(max_length=100, blank=True)
    material_model = models.CharField(max_length=100, blank=True)
    serial_number = models.CharField(max_length=100, blank=True)
    
    batch_number = models.CharField(max_length=50, blank=True)
    expiry_date = models.DateField(null=True, blank=True)
    
    remarks = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ['id']
        verbose_name = 'Vendor Challan Item'
        verbose_name_plural = 'Vendor Challan Items'

    def __str__(self):
        return f"{self.challan.challan_number} - {self.item.material_code}"


# =============================================================================
# INTERNAL REQUISITION
# =============================================================================

class Requisition(models.Model):
    """
    Internal requisition - request for materials from one location to another.
    Typically: Consumer hub supervisor requests from main warehouse.
    """
    class Status(models.TextChoices):
        DRAFT = 'DRAFT', 'Draft'
        SUBMITTED = 'SUBMITTED', 'Submitted'
        PARTIAL_APPROVED = 'PARTIAL_APPROVED', 'Partially Approved'
        APPROVED = 'APPROVED', 'Approved'
        REJECTED = 'REJECTED', 'Rejected'
        PARTIAL_ISSUED = 'PARTIAL_ISSUED', 'Partially Issued'
        FULFILLED = 'FULFILLED', 'Fully Issued'
        CANCELLED = 'CANCELLED', 'Cancelled'

    class Priority(models.TextChoices):
        LOW = 'LOW', 'Low'
        NORMAL = 'NORMAL', 'Normal'
        HIGH = 'HIGH', 'High'
        URGENT = 'URGENT', 'Urgent'

    requisition_number = models.CharField(max_length=50, unique=True)
    requisition_date = models.DateField(default=timezone.now)
    
    # From where materials will be supplied
    from_location = models.ForeignKey(
        Terminal,
        on_delete=models.PROTECT,
        related_name='outgoing_requisitions',
        help_text='Supplying location (e.g., main warehouse)',
    )
    
    # Where materials are needed
    to_location = models.ForeignKey(
        Terminal,
        on_delete=models.PROTECT,
        related_name='incoming_requisitions',
        help_text='Requesting location (e.g., consumer hub)',
    )
    
    priority = models.CharField(
        max_length=10,
        choices=Priority.choices,
        default=Priority.NORMAL,
    )
    
    required_by_date = models.DateField(null=True, blank=True)
    
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
    )
    
    # User references
    requested_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='created_requisitions',
        help_text='Supervisor who created the requisition',
    )
    
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='approved_requisitions',
    )
    approved_at = models.DateTimeField(null=True, blank=True)
    
    rejected_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='rejected_requisitions',
    )
    rejected_at = models.DateTimeField(null=True, blank=True)
    
    purpose = models.TextField(blank=True, help_text='Purpose / reason for requisition')
    remarks = models.TextField(blank=True)
    approval_remarks = models.TextField(blank=True)
    rejection_remarks = models.TextField(blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-requisition_date', '-id']
        verbose_name = 'Requisition'
        verbose_name_plural = 'Requisitions'

    def __str__(self):
        return f"REQ-{self.requisition_number} ({self.to_location.location_name})"


class RequisitionItem(models.Model):
    """
    Line items for requisition.
    """
    requisition = models.ForeignKey(
        Requisition,
        on_delete=models.CASCADE,
        related_name='items',
    )
    item = models.ForeignKey(
        StockItem,
        on_delete=models.PROTECT,
        related_name='requisition_items',
    )
    
    quantity_requested = models.DecimalField(
        max_digits=12,
        decimal_places=3,
        validators=[MinValueValidator(Decimal('0.001'))],
    )
    
    quantity_approved = models.DecimalField(
        max_digits=12,
        decimal_places=3,
        null=True,
        blank=True,
        help_text='Approved quantity (can be less than requested)',
    )
    
    quantity_issued = models.DecimalField(
        max_digits=12,
        decimal_places=3,
        default=0,
        help_text='Quantity issued so far',
    )
    
    unit = models.CharField(max_length=20, choices=UnitChoices.choices)
    
    remarks = models.CharField(max_length=200, blank=True)
    approval_remarks = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ['id']
        verbose_name = 'Requisition Item'
        verbose_name_plural = 'Requisition Items'

    def __str__(self):
        return f"{self.requisition.requisition_number} - {self.item.material_code}"

    @property
    def pending_quantity(self):
        approved = self.quantity_approved or 0
        return approved - self.quantity_issued


# =============================================================================
# INTERNAL CHALLAN / GATEPASS
# =============================================================================

class InternalChallan(models.Model):
    """
    Internal challan / gatepass for all internal stock movements.
    """
    class Purpose(models.TextChoices):
        ISSUE = 'ISSUE', 'Issue to Terminal/Hub'
        TRANSFER = 'TRANSFER', 'Transfer between Locations'
        CONSUMPTION = 'CONSUMPTION', 'Consumption to Field'
        RETURN = 'RETURN', 'Return from Field/Hub'
        REPAIR_SEND = 'REPAIR_SEND', 'Send to Vendor for Repair'
        REPAIR_RECEIVE = 'REPAIR_RECEIVE', 'Receive from Repair'
        SCRAP = 'SCRAP', 'Scrap / Write-off'

    class Status(models.TextChoices):
        DRAFT = 'DRAFT', 'Draft'
        PENDING_APPROVAL = 'PENDING_APPROVAL', 'Pending Approval'
        APPROVED = 'APPROVED', 'Approved'
        IN_TRANSIT = 'IN_TRANSIT', 'In Transit'
        RECEIVED = 'RECEIVED', 'Received at Destination'
        POSTED = 'POSTED', 'Posted to Stock'
        CANCELLED = 'CANCELLED', 'Cancelled'

    challan_number = models.CharField(max_length=50, unique=True)
    gate_pass_number = models.CharField(max_length=50, blank=True)
    challan_date = models.DateField(default=timezone.now)
    
    purpose = models.CharField(max_length=20, choices=Purpose.choices)
    
    from_location = models.ForeignKey(
        Terminal,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name='issued_challans',
        help_text='Source location',
    )
    
    to_location = models.ForeignKey(
        Terminal,
        null=True,
        blank=True,
        on_delete=models.PROTECT,
        related_name='received_challans',
        help_text='Destination location',
    )
    
    requisition = models.ForeignKey(
        Requisition,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='challans',
        help_text='If issued against a requisition',
    )
    
    vendor = models.ForeignKey(
        Vendor,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='repair_challans',
        help_text='Repair vendor (for repair send/receive)',
    )
    
    vendor_challan_number = models.CharField(max_length=50, blank=True)
    
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
    )
    
    # Transport details
    vehicle_number = models.CharField(max_length=30, blank=True)
    driver_name = models.CharField(max_length=100, blank=True)
    driver_phone = models.CharField(max_length=30, blank=True)
    transporter_name = models.CharField(max_length=100, blank=True)
    
    # User references
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='created_internal_challans',
    )
    issued_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='issued_internal_challans',
    )
    received_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='received_internal_challans',
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='approved_internal_challans',
    )
    posted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='posted_internal_challans',
    )
    
    approved_at = models.DateTimeField(null=True, blank=True)
    dispatch_date = models.DateField(null=True, blank=True)
    received_date = models.DateField(null=True, blank=True)
    posted_at = models.DateTimeField(null=True, blank=True)
    
    remarks = models.TextField(blank=True)
    receiving_remarks = models.TextField(blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-challan_date', '-id']
        verbose_name = 'Internal Challan'
        verbose_name_plural = 'Internal Challans'

    def __str__(self):
        return f"IC-{self.challan_number} ({self.get_purpose_display()})"


class InternalChallanItem(models.Model):
    """
    Line items for internal challan.
    """
    challan = models.ForeignKey(
        InternalChallan,
        on_delete=models.CASCADE,
        related_name='items',
    )
    
    requisition_item = models.ForeignKey(
        RequisitionItem,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='challan_items',
    )
    
    item = models.ForeignKey(
        StockItem,
        on_delete=models.PROTECT,
        related_name='internal_challan_items',
    )
    
    quantity = models.DecimalField(
        max_digits=12,
        decimal_places=3,
        validators=[MinValueValidator(Decimal('0.001'))],
    )
    unit = models.CharField(max_length=20, choices=UnitChoices.choices)
    
    condition = models.CharField(
        max_length=20,
        choices=ItemCondition.choices,
        default=ItemCondition.GOOD,
    )
    
    material_make = models.CharField(max_length=100, blank=True)
    material_model = models.CharField(max_length=100, blank=True)
    serial_number = models.CharField(max_length=100, blank=True)
    
    return_reason = models.CharField(
        max_length=200,
        blank=True,
        help_text='Reason for return (unused, faulty, old asset, etc.)',
    )
    
    remarks = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ['id']
        verbose_name = 'Internal Challan Item'
        verbose_name_plural = 'Internal Challan Items'

    def __str__(self):
        return f"{self.challan.challan_number} - {self.item.material_code}"


# =============================================================================
# STOCK MOVEMENT LEDGER
# =============================================================================

class StockMovement(models.Model):
    """
    Central stock ledger - single source of truth for all stock changes.
    """
    class MovementType(models.TextChoices):
        IN = 'IN', 'In (Received)'
        OUT = 'OUT', 'Out (Issued)'

    class Reason(models.TextChoices):
        VENDOR_RECEIPT = 'VENDOR_RECEIPT', 'Vendor Receipt'
        VENDOR_RECEIPT_DIRECT = 'VENDOR_RECEIPT_DIRECT', 'Direct Vendor Receipt (No PO)'
        ISSUE = 'ISSUE', 'Issue to Terminal/Hub'
        TRANSFER = 'TRANSFER', 'Transfer between Locations'
        CONSUMPTION = 'CONSUMPTION', 'Consumption to Field'
        RETURN = 'RETURN', 'Return from Field/Hub'
        REPAIR_SEND = 'REPAIR_SEND', 'Sent to Vendor for Repair'
        REPAIR_RECEIVE = 'REPAIR_RECEIVE', 'Received from Repair'
        SCRAP = 'SCRAP', 'Scrap / Write-off'
        OPENING = 'OPENING', 'Opening Balance'
        ADJUSTMENT_PLUS = 'ADJUSTMENT_PLUS', 'Stock Adjustment (+)'
        ADJUSTMENT_MINUS = 'ADJUSTMENT_MINUS', 'Stock Adjustment (-)'

    terminal = models.ForeignKey(
        Terminal,
        on_delete=models.PROTECT,
        related_name='movements',
    )
    
    item = models.ForeignKey(
        StockItem,
        on_delete=models.PROTECT,
        related_name='movements',
    )
    
    movement_type = models.CharField(max_length=3, choices=MovementType.choices)
    reason = models.CharField(max_length=25, choices=Reason.choices)
    
    date = models.DateField()
    
    quantity = models.DecimalField(
        max_digits=12,
        decimal_places=3,
        validators=[MinValueValidator(Decimal('0.001'))],
    )
    unit = models.CharField(max_length=20, choices=UnitChoices.choices)
    
    condition = models.CharField(
        max_length=20,
        choices=ItemCondition.choices,
        default=ItemCondition.GOOD,
    )
    
    # Document references (ForeignKeys)
    po = models.ForeignKey(
        PurchaseOrder,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='stock_movements',
    )
    vendor_challan = models.ForeignKey(
        VendorChallan,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='stock_movements',
    )
    internal_challan = models.ForeignKey(
        InternalChallan,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='stock_movements',
    )
    requisition = models.ForeignKey(
        Requisition,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='stock_movements',
    )
    adjustment = models.ForeignKey(
        'StockAdjustment',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='stock_movements',
    )
    
    # Text references (for display convenience)
    po_number = models.CharField(max_length=50, blank=True)
    vendor_challan_number = models.CharField(max_length=50, blank=True)
    internal_challan_number = models.CharField(max_length=50, blank=True)
    requisition_number = models.CharField(max_length=50, blank=True)
    gate_pass_number = models.CharField(max_length=50, blank=True)
    
    counterparty = models.CharField(max_length=150, blank=True)
    
    handled_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='handled_movements',
    )
    
    material_make = models.CharField(max_length=100, blank=True)
    material_model = models.CharField(max_length=100, blank=True)
    serial_number = models.CharField(max_length=100, blank=True)
    
    rate = models.DecimalField(max_digits=12, decimal_places=2, default=0)
    
    remarks = models.TextField(blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    created_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='created_movements',
    )

    class Meta:
        ordering = ['date', 'id']
        indexes = [
            models.Index(fields=['terminal', 'item']),
            models.Index(fields=['terminal', 'item', 'condition']),
            models.Index(fields=['date']),
            models.Index(fields=['item', 'date']),
        ]
        verbose_name = 'Stock Movement'
        verbose_name_plural = 'Stock Movements'

    def __str__(self):
        direction = self.get_movement_type_display()
        return (
            f"{self.terminal.location_name} - "
            f"{self.item.material_code} {direction} "
            f"{self.quantity} {self.unit} ({self.condition}) on {self.date}"
        )

    @property
    def signed_quantity(self):
        return self.quantity if self.movement_type == self.MovementType.IN else -self.quantity

    @property
    def line_value(self):
        return self.signed_quantity * self.rate


# =============================================================================
# STOCK ADJUSTMENT
# =============================================================================

class StockAdjustment(models.Model):
    """
    For manual stock adjustments, opening balances, physical verification.
    """
    class AdjustmentType(models.TextChoices):
        OPENING = 'OPENING', 'Opening Balance'
        PHYSICAL_COUNT = 'PHYSICAL_COUNT', 'Physical Count Adjustment'
        DAMAGE = 'DAMAGE', 'Damage / Breakage'
        CORRECTION = 'CORRECTION', 'Correction'
        OTHER = 'OTHER', 'Other'

    class Status(models.TextChoices):
        DRAFT = 'DRAFT', 'Draft'
        POSTED = 'POSTED', 'Posted to Stock'
        CANCELLED = 'CANCELLED', 'Cancelled'

    adjustment_number = models.CharField(max_length=50, unique=True)
    adjustment_date = models.DateField(default=timezone.now)
    
    terminal = models.ForeignKey(
        Terminal,
        on_delete=models.PROTECT,
        related_name='adjustments',
    )
    
    adjustment_type = models.CharField(
        max_length=20,
        choices=AdjustmentType.choices,
        default=AdjustmentType.CORRECTION,
    )
    
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.DRAFT,
    )
    
    reason = models.TextField(help_text='Reason for adjustment')
    
    adjusted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name='created_adjustments',
    )
    approved_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='approved_adjustments',
    )
    
    posted_at = models.DateTimeField(null=True, blank=True)
    posted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='posted_adjustments',
    )
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-adjustment_date', '-id']
        verbose_name = 'Stock Adjustment'
        verbose_name_plural = 'Stock Adjustments'

    def __str__(self):
        return f"ADJ-{self.adjustment_number} ({self.terminal.location_name})"


class StockAdjustmentItem(models.Model):
    """
    Line items for stock adjustment.
    """
    adjustment = models.ForeignKey(
        StockAdjustment,
        on_delete=models.CASCADE,
        related_name='items',
    )
    
    item = models.ForeignKey(
        StockItem,
        on_delete=models.PROTECT,
        related_name='adjustment_items',
    )
    
    condition = models.CharField(
        max_length=20,
        choices=ItemCondition.choices,
        default=ItemCondition.GOOD,
    )
    
    system_quantity = models.DecimalField(
        max_digits=12,
        decimal_places=3,
        default=0,
    )
    
    physical_quantity = models.DecimalField(
        max_digits=12,
        decimal_places=3,
    )
    
    unit = models.CharField(max_length=20, choices=UnitChoices.choices)
    
    remarks = models.CharField(max_length=200, blank=True)

    class Meta:
        ordering = ['id']
        verbose_name = 'Adjustment Item'
        verbose_name_plural = 'Adjustment Items'

    def __str__(self):
        return f"{self.adjustment.adjustment_number} - {self.item.material_code}"

    @property
    def difference(self):
        return self.physical_quantity - self.system_quantity


# =============================================================================
# DOCUMENT NUMBER SEQUENCE
# =============================================================================

class DocumentNumberSequence(models.Model):
    """
    Auto-generate document numbers with prefix and sequence.
    """
    class DocumentType(models.TextChoices):
        PO = 'PO', 'Purchase Order'
        VENDOR_CHALLAN = 'VC', 'Vendor Challan'
        REQUISITION = 'REQ', 'Requisition'
        INTERNAL_CHALLAN = 'IC', 'Internal Challan'
        GATE_PASS = 'GP', 'Gate Pass'
        ADJUSTMENT = 'ADJ', 'Stock Adjustment'

    document_type = models.CharField(
        max_length=20,
        choices=DocumentType.choices,
        unique=True,
    )
    prefix = models.CharField(max_length=20)
    current_number = models.PositiveIntegerField(default=0)
    padding = models.PositiveIntegerField(default=5, help_text='Number of digits')
    financial_year = models.CharField(max_length=10, blank=True, help_text='e.g., 2024-25')
    
    reset_annually = models.BooleanField(default=True)
    last_reset_date = models.DateField(null=True, blank=True)

    class Meta:
        verbose_name = 'Document Number Sequence'
        verbose_name_plural = 'Document Number Sequences'

    def __str__(self):
        return f"{self.get_document_type_display()} - {self.prefix}"

    def get_next_number(self):
        """Generate and return the next document number."""
        self.current_number += 1
        self.save(update_fields=['current_number'])
        
        if self.financial_year:
            return f"{self.prefix}{self.financial_year}/{str(self.current_number).zfill(self.padding)}"
        return f"{self.prefix}{str(self.current_number).zfill(self.padding)}"