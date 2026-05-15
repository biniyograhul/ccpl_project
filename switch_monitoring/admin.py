# switch_monitoring/admin.py
from django.contrib import admin
from django.utils.html import format_html
from django.utils import timezone
from .models import NetworkDevice, DevicePort, Alert


class DevicePortInline(admin.TabularInline):
    """Inline admin for device ports"""
    model = DevicePort
    extra = 0
    fields = ['port_number', 'port_name', 'port_type', 'current_level', 'min_level', 'max_level', 'is_healthy', 'is_enabled']
    readonly_fields = ['current_level', 'is_healthy']
    ordering = ['port_number']


class AlertInline(admin.TabularInline):
    """Inline admin for device alerts"""
    model = Alert
    extra = 0
    fields = ['alert_type', 'severity', 'message', 'is_active', 'is_acknowledged', 'created_at']
    readonly_fields = ['created_at']
    ordering = ['-created_at']
    
    def get_queryset(self, request):
        qs = super().get_queryset(request)
        return qs.filter(is_active=True)


@admin.register(NetworkDevice)
class NetworkDeviceAdmin(admin.ModelAdmin):
    """Admin configuration for Network Devices"""
    
    list_display = [
        'name', 
        'ip_address', 
        'device_type', 
        'status_badge', 
        'ping_badge',
        'port_health_badge',
        'alert_count_badge',
        'is_active',
        'last_checked'
    ]
    
    list_filter = [
        'device_type', 
        'current_status', 
        'is_active', 
        'is_monitored'
    ]
    
    search_fields = [
        'name', 
        'ip_address', 
        'location', 
        'description',
        'mac_address',
        'serial_number'
    ]
    
    ordering = ['name']
    list_editable = ['is_active']
    
    readonly_fields = [
        'current_status', 
        'last_ping_ms', 
        'last_checked', 
        'last_online',
        'created_at',
        'updated_at'
    ]
    
    inlines = [DevicePortInline, AlertInline]
    
    fieldsets = (
        ('Basic Information', {
            'fields': ('network_zone' ,'name', 'ip_address', 'device_type', 'username' , 'password', 'parent_device')
        }),
        ('Status', {
            'fields': ('current_status', 'is_active', 'is_monitored', 'last_ping_ms', 'last_checked', 'last_online')
        }),
        ('Device Details', {
            'fields': ('location', 'description', 'mac_address', 'serial_number', 'model_name', 'vendor'),
            'classes': ('collapse',)
        }),
        ('SNMP Settings', {
            'fields': ('snmp_community', 'snmp_port', 'snmp_version'),
            'classes': ('collapse',)
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def status_badge(self, obj):
        """Display status as colored badge"""
        colors = {
            'ONLINE': '#4caf50',
            'OFFLINE': '#f44336',
            'UNKNOWN': '#9e9e9e',
            'MAINTENANCE': '#ff9800',
        }
        color = colors.get(obj.current_status, '#9e9e9e')
        return format_html(
            '<span style="background-color: {}; color: white; padding: 3px 10px; '
            'border-radius: 3px; font-size: 11px; font-weight: bold;">{}</span>',
            color, obj.current_status
        )
    status_badge.short_description = 'Status'
    status_badge.admin_order_field = 'current_status'
    
    def ping_badge(self, obj):
        """Display ping time with color coding"""
        if obj.last_ping_ms is None:
            return format_html('<span style="color: #999;">N/A</span>')
        
        try:
            ping = float(obj.last_ping_ms)
        except (ValueError, TypeError):
            return format_html('<span style="color: #999;">N/A</span>')
        
        if ping < 50:
            color = '#4caf50'
        elif ping < 100:
            color = '#ff9800'
        else:
            color = '#f44336'
        
        # Format the ping value as string first, then use format_html
        ping_str = '{:.1f}'.format(ping)
        return format_html(
            '<span style="color: {}; font-weight: bold;">{} ms</span>',
            color, ping_str
        )
    ping_badge.short_description = 'Ping'
    ping_badge.admin_order_field = 'last_ping_ms'
    
    def port_health_badge(self, obj):
        """Display port health status"""
        total_ports = obj.ports.count()
        if total_ports == 0:
            return format_html('<span style="color: #999;">No ports</span>')
        
        unhealthy = obj.ports.filter(is_healthy=False).count()
        if unhealthy == 0:
            return format_html(
                '<span style="color: #4caf50;">✓ {}/{}</span>',
                total_ports, total_ports
            )
        else:
            return format_html(
                '<span style="color: #f44336; font-weight: bold;">⚠ {}/{} unhealthy</span>',
                unhealthy, total_ports
            )
    port_health_badge.short_description = 'Ports'
    
    def alert_count_badge(self, obj):
        """Display active alert count"""
        count = obj.alerts.filter(is_active=True).count()
        if count == 0:
            return format_html('<span style="color: #4caf50;">0</span>')
        else:
            return format_html(
                '<span style="background-color: #f44336; color: white; padding: 2px 8px; '
                'border-radius: 10px; font-weight: bold;">{}</span>',
                count
            )
    alert_count_badge.short_description = 'Alerts'
    
    actions = ['mark_online', 'mark_offline', 'enable_devices', 'disable_devices']
    
    @admin.action(description='Mark selected as ONLINE')
    def mark_online(self, request, queryset):
        queryset.update(current_status='ONLINE', last_checked=timezone.now())
        self.message_user(request, f'{queryset.count()} devices marked as online.')
    
    @admin.action(description='Mark selected as OFFLINE')
    def mark_offline(self, request, queryset):
        queryset.update(current_status='OFFLINE', last_checked=timezone.now())
        self.message_user(request, f'{queryset.count()} devices marked as offline.')
    
    @admin.action(description='Enable selected devices')
    def enable_devices(self, request, queryset):
        queryset.update(is_active=True)
        self.message_user(request, f'{queryset.count()} devices enabled.')
    
    @admin.action(description='Disable selected devices')
    def disable_devices(self, request, queryset):
        queryset.update(is_active=False)
        self.message_user(request, f'{queryset.count()} devices disabled.')


@admin.register(DevicePort)
class DevicePortAdmin(admin.ModelAdmin):
    """Admin configuration for Device Ports"""
    
    list_display = [
        'device',
        'port_number',
        'port_name',
        'port_type',
        'level_badge',
        'health_badge',
        'is_enabled',
        'last_updated'
    ]
    
    list_filter = [
        'is_healthy',
        'is_enabled',
        'port_type',
        'device__device_type',
        'device'
    ]
    
    search_fields = [
        'port_name',
        'device__name',
        'device__ip_address',
        'description'
    ]
    
    ordering = ['device', 'port_number']
    list_editable = ['is_enabled']
    readonly_fields = ['current_level', 'is_healthy', 'last_updated']
    
    fieldsets = (
        ('Port Information', {
            'fields': ('device', 'port_number', 'port_name', 'port_type')
        }),
        ('Power Levels', {
            'fields': ('current_level', 'min_level', 'max_level', 'tx_power', 'rx_power')
        }),
        ('Status', {
            'fields': ('is_healthy', 'is_enabled', 'status', 'last_updated')
        }),
        ('Additional Info', {
            'fields': ('description', 'connected_device'),
            'classes': ('collapse',)
        }),
    )
    
    def level_badge(self, obj):
        """Display current level with color coding"""
        if obj.current_level is None:
            return format_html('<span style="color: #999;">N/A</span>')
        
        try:
            level = float(obj.current_level)
        except (ValueError, TypeError):
            return format_html('<span style="color: #999;">N/A</span>')
        
        # Determine color based on thresholds
        color = '#4caf50'  # Default green
        if obj.min_level is not None:
            try:
                if level < float(obj.min_level):
                    color = '#f44336'  # Red - below minimum
            except (ValueError, TypeError):
                pass
        
        if obj.max_level is not None:
            try:
                if level > float(obj.max_level):
                    color = '#ff9800'  # Orange - above maximum
            except (ValueError, TypeError):
                pass
        
        # Format level as string first
        level_str = '{:.2f}'.format(level)
        return format_html(
            '<span style="color: {}; font-weight: bold;">{} dBm</span>',
            color, level_str
        )
    level_badge.short_description = 'Level'
    level_badge.admin_order_field = 'current_level'
    
    def health_badge(self, obj):
        """Display health status as badge"""
        if obj.is_healthy:
            return format_html(
                '<span style="background-color: #4caf50; color: white; padding: 2px 8px; '
                'border-radius: 3px; font-size: 11px;">Healthy</span>'
            )
        else:
            return format_html(
                '<span style="background-color: #f44336; color: white; padding: 2px 8px; '
                'border-radius: 3px; font-size: 11px; font-weight: bold;">Unhealthy</span>'
            )
    health_badge.short_description = 'Health'
    health_badge.admin_order_field = 'is_healthy'
    
    actions = ['check_health', 'mark_healthy', 'mark_unhealthy']
    
    @admin.action(description='Recheck health status')
    def check_health(self, request, queryset):
        updated = 0
        for port in queryset:
            if hasattr(port, 'check_health'):
                port.check_health()
            updated += 1
        self.message_user(request, f'Health check completed for {updated} ports.')
    
    @admin.action(description='Mark selected as Healthy')
    def mark_healthy(self, request, queryset):
        queryset.update(is_healthy=True)
        self.message_user(request, f'{queryset.count()} ports marked as healthy.')
    
    @admin.action(description='Mark selected as Unhealthy')
    def mark_unhealthy(self, request, queryset):
        queryset.update(is_healthy=False)
        self.message_user(request, f'{queryset.count()} ports marked as unhealthy.')


@admin.register(Alert)
class AlertAdmin(admin.ModelAdmin):
    """Admin configuration for Alerts"""
    
    list_display = [
        'id',
        'device',
        'port',
        'alert_type',
        'severity_badge',
        'short_message',
        'status_badges',
        'created_at',
        'resolved_at'
    ]
    
    list_filter = [
        'alert_type',
        'severity',
        'is_active',
        'is_acknowledged',
        'is_resolved',
        'device__device_type',
        'created_at'
    ]
    
    search_fields = [
        'device__name',
        'device__ip_address',
        'message',
        'resolution_notes'
    ]
    
    ordering = ['-created_at']
    
    readonly_fields = [
        'created_at',
        'updated_at',
        'acknowledged_at',
        'resolved_at'
    ]
    
    fieldsets = (
        ('Alert Information', {
            'fields': ('device', 'port', 'alert_type', 'severity', 'message')
        }),
        ('Status', {
            'fields': ('is_active', 'is_acknowledged', 'acknowledged_by', 'acknowledged_at')
        }),
        ('Resolution', {
            'fields': ('is_resolved', 'resolved_by', 'resolved_at', 'resolution_notes')
        }),
        ('Timestamps', {
            'fields': ('created_at', 'updated_at'),
            'classes': ('collapse',)
        }),
    )
    
    def severity_badge(self, obj):
        """Display severity as colored badge"""
        colors = {
            'critical': '#d32f2f',
            'major': '#f44336',
            'minor': '#ff9800',
            'warning': '#ffc107',
            'info': '#2196f3',
        }
        color = colors.get(obj.severity, '#9e9e9e')
        return format_html(
            '<span style="background-color: {}; color: white; padding: 2px 8px; '
            'border-radius: 3px; font-size: 11px; text-transform: uppercase;">{}</span>',
            color, obj.severity
        )
    severity_badge.short_description = 'Severity'
    severity_badge.admin_order_field = 'severity'
    
    def short_message(self, obj):
        """Display truncated message"""
        if len(obj.message) > 50:
            return '{}...'.format(obj.message[:50])
        return obj.message
    short_message.short_description = 'Message'
    
    def status_badges(self, obj):
        """Display status badges"""
        badges = []
        
        if obj.is_active:
            badges.append('<span style="background-color: #f44336; color: white; padding: 1px 6px; border-radius: 3px; font-size: 10px; margin-right: 3px;">Active</span>')
        else:
            badges.append('<span style="background-color: #4caf50; color: white; padding: 1px 6px; border-radius: 3px; font-size: 10px; margin-right: 3px;">Cleared</span>')
        
        if obj.is_acknowledged:
            badges.append('<span style="background-color: #2196f3; color: white; padding: 1px 6px; border-radius: 3px; font-size: 10px; margin-right: 3px;">Ack</span>')
        
        if obj.is_resolved:
            badges.append('<span style="background-color: #9e9e9e; color: white; padding: 1px 6px; border-radius: 3px; font-size: 10px;">Resolved</span>')
        
        return format_html(''.join(badges))
    status_badges.short_description = 'Status'
    
    actions = ['acknowledge_alerts', 'resolve_alerts', 'reactivate_alerts']
    
    @admin.action(description='Acknowledge selected alerts')
    def acknowledge_alerts(self, request, queryset):
        for alert in queryset.filter(is_acknowledged=False):
            if hasattr(alert, 'acknowledge'):
                alert.acknowledge(user=request.user.username)
            else:
                alert.is_acknowledged = True
                alert.acknowledged_by = request.user.username
                alert.acknowledged_at = timezone.now()
                alert.save()
        self.message_user(request, f'{queryset.count()} alerts acknowledged.')
    
    @admin.action(description='Resolve selected alerts')
    def resolve_alerts(self, request, queryset):
        for alert in queryset.filter(is_resolved=False):
            if hasattr(alert, 'resolve'):
                alert.resolve(user=request.user.username, notes='Resolved via admin')
            else:
                alert.is_active = False
                alert.is_resolved = True
                alert.resolved_by = request.user.username
                alert.resolved_at = timezone.now()
                alert.save()
        self.message_user(request, f'{queryset.count()} alerts resolved.')
    
    @admin.action(description='Reactivate selected alerts')
    def reactivate_alerts(self, request, queryset):
        queryset.update(is_active=True, is_resolved=False, resolved_at=None)
        self.message_user(request, f'{queryset.count()} alerts reactivated.')