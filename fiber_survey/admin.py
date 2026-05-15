from django.contrib import admin
from .models import FiberSurvey


class FiberSurveyAdmin(admin.ModelAdmin):
    # ===== List Page =====
    list_display = (
        "date",
        "lco_name",
        "zone",
        "business_type",
        "related_hub",
        "feasible_hub",
        "connection_possibility",
        "capex",
        "created_at",
    )

    list_filter = (
        "zone",
        "business_type",
        "connection_possibility",
        "date",
    )

    search_fields = (
        "lco_name",
        "coordinator_name",
        "related_hub",
        "existing_mso_isp",
        "contact",
    )

    ordering = ("-date",)
    list_per_page = 25
    date_hierarchy = "date"

    # ===== Detail Page Layout =====
    fieldsets = (
        ("Basic Info", {
            "fields": (
                "date",
                "zone",
                "business_type",
                "coordinator_name",
                "related_hub",
            )
        }),
        ("LCO Details", {
            "fields": (
                "lco_name",
                "contact",
                "lco_location",
            )
        }),
        ("Technical Information", {
            "fields": (
                "migration_count",
                "active_connection_details",
                "existing_mso_isp",
            )
        }),
        ("Discussion Points", {
            "fields": (
                "discussion_1",
                "discussion_2",
                "discussion_3",
                "discussion_4",
                "discussion_5",
            )
        }),
        ("Feasibility", {
            "fields": (
                "feasible_hub",
                "connection_possibility",
            )
        }),
        ("Costing", {
            "fields": (
                "required_materials",
                "capex",
            )
        }),
    )

    readonly_fields = ("created_at",)

    # ===== Boolean Display Icon =====
    def connection_possibility(self, obj):
        return obj.connection_possibility

    connection_possibility.boolean = True
    connection_possibility.short_description = "Connection Possible"


# Make registration idempotent: if something registered it before, unregister it.
try:
    admin.site.unregister(FiberSurvey)
except admin.sites.NotRegistered:
    pass

admin.site.register(FiberSurvey, FiberSurveyAdmin)