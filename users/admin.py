from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin
from django.utils.translation import gettext_lazy as _

from .models import User, AuditLog, Notification


@admin.register(User)
class UserAdmin(BaseUserAdmin):
    list_display = (
        'email', 'employee_id', 'first_name', 'last_name',
        'role', 'primary_location', 'is_active', 'is_staff'
    )
    list_filter = ('role', 'groups', 'is_active', 'is_staff')
    search_fields = ('email', 'first_name', 'last_name', 'employee_id', 'phone')
    ordering = ('first_name', 'last_name')
    autocomplete_fields = ('primary_location',)
    filter_horizontal = ('groups', 'user_permissions')
    
    fieldsets = (
        (None, {'fields': ('email', 'password')}),
        (_('Personal Info'), {
            'fields': (
                'first_name', 'last_name', 'employee_id',
                'phone', 'alternate_phone', 'profile_photo'
            )
        }),
        (_('Role & Access'), {
            'fields': ('role', 'groups', 'user_permissions'),
        }),
        (_('Location'), {
            'fields': ('primary_location',),
            'classes': ('collapse',),
        }),
        (_('Address'), {
            'fields': ('address', 'city', 'state', 'pincode'),
            'classes': ('collapse',),
        }),
        (_('Permissions'), {
            'fields': ('is_active', 'is_staff', 'is_superuser'),
            'classes': ('collapse',),
        }),
        (_('Important Dates'), {
            'fields': ('date_of_joining', 'last_login', 'date_joined'),
            'classes': ('collapse',),
        }),
    )
    
    add_fieldsets = (
        (None, {
            'classes': ('wide',),
            'fields': (
                'email', 'first_name', 'last_name', 'password1', 'password2',
                'role', 'groups', 'is_active', 'is_staff'
            ),
        }),
    )
    
    readonly_fields = ('last_login', 'date_joined')


@admin.register(AuditLog)
class AuditLogAdmin(admin.ModelAdmin):
    list_display = ('timestamp', 'user', 'action', 'model_name', 'object_repr', 'ip_address')
    list_filter = ('action', 'model_name', 'timestamp')
    search_fields = ('user__email', 'object_repr', 'ip_address')
    date_hierarchy = 'timestamp'
    ordering = ('-timestamp',)
    readonly_fields = (
        'timestamp', 'user', 'action', 'model_name', 'object_id',
        'object_repr', 'changes', 'ip_address', 'user_agent', 'remarks'
    )
    
    def has_add_permission(self, request):
        return False
    
    def has_change_permission(self, request, obj=None):
        return False
    
    def has_delete_permission(self, request, obj=None):
        return request.user.is_superuser


@admin.register(Notification)
class NotificationAdmin(admin.ModelAdmin):
    list_display = ('title', 'recipient', 'notification_type', 'is_read', 'created_at')
    list_filter = ('notification_type', 'is_read', 'created_at')
    search_fields = ('title', 'message', 'recipient__email')
    date_hierarchy = 'created_at'
    ordering = ('-created_at',)
    readonly_fields = ('created_at', 'read_at', 'email_sent_at')