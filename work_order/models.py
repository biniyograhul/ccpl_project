from decimal import Decimal
from django.db import models
from django.core.exceptions import ValidationError


class Vendor(models.Model):
    name = models.CharField(max_length=200)
    is_active = models.BooleanField(default=True)

    def __str__(self):
        return self.name


class WorkOrder(models.Model):
    DISTRIBUTOR_CHOICES = [
        ('CCPL', 'Calcutta Communication LLP'),
        ('SNL', 'SITI Network Limited'),
        ('SNL-ORS', 'SITI Network Limited ORS'),
    ]

    TYPE_OF_JOBS = [
        ('New Line', 'New Line'),
        ('Maintenance', 'Maintenance'),
        ('Dismantling', 'Dismantling'),
        ('Direct Feed', 'Direct Feed'),
        ('Backup Feed', 'Backup Feed'),
        ('Replacement', 'Replacement'),
    ]

    Sector_of_Work = [
        ('CATV', 'CATV'),
        ('Broadband', 'Broadband'),
        ('Live', 'Live'),
        ('Lease Line', 'Lease Line'),
        ('Only Labour', 'Only Labour'),
        ('Only Fiber', 'Only Labour'),
    ]

    # DATA COLUMNS
    date = models.DateField()

    vendor = models.ForeignKey(
        Vendor,
        on_delete=models.PROTECT,
        null=False,
        blank=False,
        related_name='work_orders',
        help_text="Vendor assigned to perform this job",
    )

    type_of_work = models.CharField(max_length=200, choices=TYPE_OF_JOBS)
    sector_of_work = models.CharField(max_length=200, choices=Sector_of_Work)

    distributor_name = models.CharField(
        max_length=200,
        choices=DISTRIBUTOR_CHOICES,
        default='CCPL', 
    )

    lco_name = models.CharField(
        max_length=100,
        blank=True,
        help_text="LCO name / trunk line",
    )
    lco_code = models.CharField(
        max_length=100,
        blank=True,
        help_text="LCO code (e.g. 0001, 0002, 0003)",
    )
    lco_address = models.CharField(
        max_length=150,
        blank=True,
        help_text="Address (village, P.O., P.S., PIN)",
    )
    lco_contact = models.CharField(
        max_length=150,
        blank=True,
        help_text="Contact (e.g. mobile no.)",
    )
    start_point = models.CharField(
        max_length=150,
        blank=True,
        help_text="Start address",
    )
    start_lat_long = models.CharField(
        max_length=150,
        blank=True,
        help_text="Start Lat‑Long",
    )
    end_point = models.CharField(
        max_length=150,
        blank=True,
        help_text="End address",
    )
    end_lat_long = models.CharField(
        max_length=150,
        blank=True,
        help_text="End Lat‑Long",
    )
    lat_long = models.CharField(
        max_length=150,
        blank=True,
        help_text="LCO C/R Lat‑Long",
    )
    remarks_and_observation = models.CharField(
        max_length=250,
        blank=True,
        help_text="Remarks / observations",
    )

    # Post Laying Details
    fiber_make = models.CharField(
        max_length=250,
        blank=True,
        help_text="Fiber make / manufacturer",
    )
    fiber_code = models.CharField(
        max_length=250,
        blank=True,
        help_text="Fiber code / batch",
    )
    fiber_type = models.CharField(
        max_length=250,
        blank=True,
        help_text="Fiber type (e.g. 6F, 12F, 24F)",
    )
    start_rudding = models.CharField(
        max_length=250,
        blank=True,
        help_text="Start KM (post laying)",
    )
    end_rudding = models.CharField(
        max_length=250,
        blank=True,
        help_text="End KM (post laying)",
    )
    total_rudding = models.CharField(
        max_length=250,
        blank=True,
        help_text="Total KM (post laying)",
    )

    # per‑distributor running number within FY
    sequence = models.PositiveIntegerField(
        editable=False,
        null=True,
        blank=True,
    )

    # FY start year (1 Apr–31 Mar) e.g. 2024 for FY 24‑25
    fy_start_year = models.PositiveIntegerField(
        editable=False,
        null=True,
        blank=True,
    )

    # final stored number, e.g. CCPL/24-25/003
    workorder_number = models.CharField(
        max_length=100,
        blank=True,
        editable=False,
    )

    @staticmethod
    def _get_fy_start_year(d):
        """
        Indian FY: 1 Apr – 31 Mar.
        If month >= 4 (Apr–Dec)  -> FY starts same year.
        If month <= 3 (Jan–Mar) -> FY starts previous year.
        """
        if d.month >= 4:
            return d.year
        return d.year - 1

    def save(self, *args, **kwargs):
        """
        Auto-calc FY start year from date.
        Auto-assign sequence per (distributor, FY) on first save.
        Build workorder_number = {dist}/{YY-YY}/{seq}.
        """

        # 🔒 Lock distributor_name forever
        if self.pk:
            old = WorkOrder.objects.get(pk=self.pk)
            self.distributor_name = old.distributor_name
            
        if self.date:
            self.fy_start_year = self._get_fy_start_year(self.date)

        creating = self.pk is None

        if creating:
            last = (
                WorkOrder.objects
                .filter(
                    distributor_name=self.distributor_name,
                    fy_start_year=self.fy_start_year,
                )
                .order_by('-sequence')
                .first()
            )
            self.sequence = (last.sequence if last else 0) + 1

            fy_start = self.fy_start_year % 100
            fy_end = (self.fy_start_year + 1) % 100
            code = self.distributor_name  # 'CCPL' or 'SITI'
            self.workorder_number = f"{code}/{fy_start:02d}-{fy_end:02d}/{self.sequence:03d}"

        super().save(*args, **kwargs)

    def __str__(self):
        return self.workorder_number or f"WorkOrder #{self.pk or 'NEW'}"


class WorkOrderMaterial(models.Model):
    DESCRIPTION_CHOICES = [
        ('Cable 6F Laying', 'Cable 6F Laying'),
        ('Cable 6F Remove', 'Cable 6F Remove'),
        ('Cable 12F Laying', 'Cable 12F Laying'),
        ('Cable 12F Remove', 'Cable 12F Remove'),
        ('Cable 24F Laying', 'Cable 24F Laying'),
        ('Cable 24F Remove', 'Cable 24F Remove'),
    ]

    UNIT_CHOICES = [
        ('mtr', 'Meter'),
        ('km', 'Kilometer'),
        ('pcs', 'Pcs'),
    ]

    work_order = models.ForeignKey(
        WorkOrder,
        on_delete=models.CASCADE,
        related_name='materials',
    )

    description = models.CharField(
        max_length=200,
        choices=DESCRIPTION_CHOICES,
        help_text="Material description (e.g. Cable 6F, Cable 12F)",
    )

    # renamed label only; field name remains quantity_issued for DB compatibility
    quantity_issued = models.DecimalField(
        "Quantity (Issued/Returned)",      # <- verbose_name for admin header
        max_digits=10,
        decimal_places=0,
        help_text="Net quantity for this line (e.g. 1200)",
    )

    unit = models.CharField(
        max_length=10,
        choices=UNIT_CHOICES,
        help_text="Unit (e.g. mtr, km, pcs)",
    )

    rate = models.DecimalField(
        max_digits=10,
        decimal_places=2,
        help_text="Rate per unit",
    )

    

    @property
    def amount(self) -> Decimal:
        """
        Line amount = issued * rate
        (we keep quantity_returned separately for internal tracking).
        """
        issued = self.quantity_issued or Decimal('0')
        rate = self.rate or Decimal('0')
        return issued * rate

    def __str__(self):
        return f"{self.work_order} – {self.description}"