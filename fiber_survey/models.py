from django.db import models


class FiberSurvey(models.Model):

    # ✅ Zone Choices
    ZONE_CHOICES = [
        ("CALCOM_N 24P_NADIA_MSD", "CALCOM_N 24P_NADIA_MSD"),
        ("CALCOM_HOWRAH_HOOGHLY", "CALCOM_HOWRAH_HOOGHLY"),
        ("CALCOM_WEST MDP_JH", "CALCOM_WEST MDP_JH"),
        ("CALCOM_KOLKATA_N 24P", "CALCOM_KOLKATA_N 24P"),
        ("CALCOM_EAST MDP_ORRISA", "CALCOM_EAST MDP_ORRISA"),
    ]

    # ✅ Business Type Choices (optional — edit if needed)
    BUSINESS_TYPE_CHOICES = [
        ("CATV", "CATV"),
        ("BB", "BB"),
        ("OTHER", "OTHER"),
    ]

    # -------------------------
    # BASIC INFO
    # -------------------------
    date = models.DateField()

    zone = models.CharField(
        max_length=100,
        choices=ZONE_CHOICES
    )

    business_type = models.CharField(
        max_length=100,
        choices=BUSINESS_TYPE_CHOICES,
        default="BB"
    )

    coordinator_name = models.CharField(max_length=150)
    related_hub = models.CharField(max_length=150)

    # -------------------------
    # LCO DETAILS
    # -------------------------
    lco_name = models.CharField(max_length=150)
    contact = models.CharField(max_length=20)
    lco_location = models.TextField()

    # -------------------------
    # TECHNICAL DETAILS
    # -------------------------
    migration_count = models.CharField(max_length=150)

    active_connection_details = models.CharField(max_length=150)
    existing_mso_isp = models.CharField(max_length=150)

    # -------------------------
    # DISCUSSION POINTS
    # -------------------------
    discussion_1 = models.TextField(blank=True)
    discussion_2 = models.TextField(blank=True)
    discussion_3 = models.TextField(blank=True)
    discussion_4 = models.TextField(blank=True)
    discussion_5 = models.TextField(blank=True)

    # -------------------------
    # FEASIBILITY
    # -------------------------
    feasible_hub = models.CharField(max_length=150)
    connection_possibility = models.BooleanField(default=False)

    # -------------------------
    # COSTING
    # -------------------------
    required_materials = models.TextField()
    capex = models.DecimalField(max_digits=10, decimal_places=2)

    # -------------------------
    # META
    # -------------------------
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"{self.lco_name} - {self.zone}"
