# models.py
from django.db import models
from django.utils import timezone
from decimal import Decimal


class NetworkDevice(models.Model):
    """
    Represents a network device (OLT, Switch, Router, etc.)
    """
    DEVICE_TYPE_CHOICES = [
        ('optical_switch', 'Optical Switch'),
        ('rf_switch', 'RF Switch'),
        ('olt', 'OLT'),
        ('ont', 'ONT'),
        ('switch', 'Switch'),
        ('router', 'Router'),
        ('server', 'Server'),
        ('ap', 'Access Point'),
        ('firewall', 'Firewall'),
        ('ipqam', 'IpQam'),
        ('other', 'Other'),
        
    ]
    
    STATUS_CHOICES = [
        ('ONLINE', 'Online'),
        ('OFFLINE', 'Offline'),
        ('UNKNOWN', 'Unknown'),
        ('MAINTENANCE', 'Maintenance'),
    ]

    NETWORK_ZONE_CHOICES = [
        ('calcom_n_24p_nadia_msd', 'CALCOM_N 24P_NADIA_MSD'),
        ('calcom_howrah_hooghly', 'CALCOM_HOWRAH_HOOGHLY'),
        ('calcom_west_mdp_jh', 'CALCOM_WEST MDP_JH'),
        ('calcom_kolkata_n_24p', 'CALCOM_KOLKATA_N 24P'),
        ('calcom_east_mdp_orrisa', 'CALCOM_EAST MDP_ORRISA'),
        ('other', 'Other'),
       
    ]
    
    network_zone = models.CharField(max_length=50, choices=NETWORK_ZONE_CHOICES, default='other')

    name = models.CharField(max_length=255)
    ip_address = models.GenericIPAddressField()
    device_type = models.CharField(max_length=50, choices=DEVICE_TYPE_CHOICES, default='other')

    # Authentication credentials
    username = models.CharField(max_length=100, default='admin', blank=True)
    password = models.CharField(max_length=100, default='admin', blank=True)

    current_status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='UNKNOWN')
    
    # Parent device for hierarchy (tree structure)
    parent_device = models.ForeignKey(
        'self', 
        on_delete=models.SET_NULL, 
        null=True, 
        blank=True, 
        related_name='child_devices'
    )
    
    # Monitoring fields
    last_ping_ms = models.DecimalField(
        max_digits=10, 
        decimal_places=2, 
        null=True, 
        blank=True,
        help_text="Last ping response time in milliseconds"
    )
    last_checked = models.DateTimeField(null=True, blank=True)
    last_online = models.DateTimeField(null=True, blank=True)
    
    # Device metadata
    location = models.CharField(max_length=255, blank=True)
    description = models.TextField(blank=True)
    mac_address = models.CharField(max_length=17, blank=True)
    serial_number = models.CharField(max_length=100, blank=True)
    model_name = models.CharField(max_length=100, blank=True)
    vendor = models.CharField(max_length=100, blank=True)
    
    # SNMP settings
    snmp_community = models.CharField(max_length=100, blank=True, default='public')
    snmp_port = models.IntegerField(default=161)
    snmp_version = models.CharField(max_length=10, default='2c')
    
    # Status flags
    is_active = models.BooleanField(default=True)
    is_monitored = models.BooleanField(default=True)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['name']
        verbose_name = 'Network Device'
        verbose_name_plural = 'Network Devices'
    
    def __str__(self):
        return f"{self.name} ({self.ip_address})"
    
    def update_status(self, is_online, ping_ms=None):
        """Update device status based on ping result"""
        self.last_checked = timezone.now()
        if is_online:
            self.current_status = 'ONLINE'
            self.last_online = timezone.now()
            if ping_ms is not None:
                self.last_ping_ms = Decimal(str(ping_ms))
        else:
            self.current_status = 'OFFLINE'
            self.last_ping_ms = None
        self.save(update_fields=['current_status', 'last_checked', 'last_online', 'last_ping_ms'])
    
    @property
    def is_online(self):
        return self.current_status == 'ONLINE'
    
    @property
    def has_unhealthy_ports(self):
        """Check if any port is unhealthy"""
        return self.ports.filter(is_healthy=False).exists()
    
    @property
    def unhealthy_port_count(self):
        """Count of unhealthy ports"""
        return self.ports.filter(is_healthy=False).count()


class DevicePort(models.Model):
    """
    Represents a port on a network device (for optical power monitoring)
    """
    PORT_TYPE_CHOICES = [
        ('pon', 'PON Port'),
        ('uplink', 'Uplink'),
        ('downlink', 'Downlink'),
        ('sfp', 'SFP Port'),
        ('ethernet', 'Ethernet'),
        ('fiber', 'Fiber'),
        ('other', 'Other'),
    ]
    
    device = models.ForeignKey(
        NetworkDevice, 
        on_delete=models.CASCADE, 
        related_name='ports'
    )
    port_number = models.IntegerField()
    port_name = models.CharField(max_length=100, blank=True)
    port_type = models.CharField(max_length=50, choices=PORT_TYPE_CHOICES, default='other')
    
    # Optical power levels (in dBm)
    current_level = models.DecimalField(
        max_digits=8, 
        decimal_places=2, 
        null=True, 
        blank=True,
        help_text="Current optical power level in dBm"
    )
    min_level = models.DecimalField(
        max_digits=8, 
        decimal_places=2, 
        null=True, 
        blank=True,
        help_text="Minimum acceptable power level in dBm (threshold)"
    )
    max_level = models.DecimalField(
        max_digits=8, 
        decimal_places=2, 
        null=True, 
        blank=True,
        help_text="Maximum acceptable power level in dBm (threshold)"
    )
    
    # TX/RX power for bidirectional monitoring
    tx_power = models.DecimalField(
        max_digits=8, 
        decimal_places=2, 
        null=True, 
        blank=True,
        help_text="Transmit power in dBm"
    )
    rx_power = models.DecimalField(
        max_digits=8, 
        decimal_places=2, 
        null=True, 
        blank=True,
        help_text="Receive power in dBm"
    )
    
    # Health status
    is_healthy = models.BooleanField(
        default=True,
        help_text="Whether the port is within acceptable thresholds"
    )
    is_enabled = models.BooleanField(default=True)
    
    # Status information
    status = models.CharField(max_length=50, default='unknown')
    last_updated = models.DateTimeField(auto_now=True)
    
    # Additional metadata
    description = models.TextField(blank=True)
    connected_device = models.CharField(max_length=255, blank=True, help_text="Description of connected device")
    
    class Meta:
        ordering = ['device', 'port_number']
        unique_together = ['device', 'port_number']
        verbose_name = 'Device Port'
        verbose_name_plural = 'Device Ports'
    
    def __str__(self):
        name = self.port_name or f"Port {self.port_number}"
        return f"{self.device.name} - {name}"
    
    def check_health(self):
        """
        Check if the port's current level is within acceptable thresholds
        Updates is_healthy field and returns the result
        """
        if self.current_level is None:
            # Can't determine health without a reading
            return self.is_healthy
        
        is_healthy = True
        
        # Check against minimum threshold
        if self.min_level is not None and self.current_level < self.min_level:
            is_healthy = False
        
        # Check against maximum threshold
        if self.max_level is not None and self.current_level > self.max_level:
            is_healthy = False
        
        # Update if changed
        if self.is_healthy != is_healthy:
            self.is_healthy = is_healthy
            self.save(update_fields=['is_healthy'])
        
        return is_healthy
    
    def update_level(self, level):
        """Update the current power level and check health"""
        self.current_level = Decimal(str(level)) if level is not None else None
        self.last_updated = timezone.now()
        self.save(update_fields=['current_level', 'last_updated'])
        self.check_health()
    
    @property
    def health_status(self):
        """Return a descriptive health status"""
        if self.current_level is None:
            return 'unknown'
        if not self.is_healthy:
            if self.min_level and self.current_level < self.min_level:
                return 'low_power'
            if self.max_level and self.current_level > self.max_level:
                return 'high_power'
            return 'unhealthy'
        return 'healthy'


class Alert(models.Model):
    """
    Represents an alert/alarm for a network device
    """
    SEVERITY_CHOICES = [
        ('critical', 'Critical'),
        ('major', 'Major'),
        ('minor', 'Minor'),
        ('warning', 'Warning'),
        ('info', 'Information'),
    ]
    
    ALERT_TYPE_CHOICES = [
        ('device_offline', 'Device Offline'),
        ('port_down', 'Port Down'),
        ('high_power', 'High Power Level'),
        ('low_power', 'Low Power Level'),
        ('threshold_exceeded', 'Threshold Exceeded'),
        ('connection_lost', 'Connection Lost'),
        ('performance', 'Performance Issue'),
        ('other', 'Other'),
    ]
    
    device = models.ForeignKey(
        NetworkDevice, 
        on_delete=models.CASCADE, 
        related_name='alerts'
    )
    port = models.ForeignKey(
        DevicePort, 
        on_delete=models.CASCADE, 
        null=True, 
        blank=True, 
        related_name='alerts',
        help_text="Associated port (if applicable)"
    )
    
    alert_type = models.CharField(max_length=50, choices=ALERT_TYPE_CHOICES, default='other')
    severity = models.CharField(max_length=20, choices=SEVERITY_CHOICES, default='warning')
    message = models.TextField()
    
    # Alert status
    is_active = models.BooleanField(default=True)
    is_acknowledged = models.BooleanField(default=False)
    acknowledged_by = models.CharField(max_length=100, blank=True)
    acknowledged_at = models.DateTimeField(null=True, blank=True)
    
    # Resolution
    is_resolved = models.BooleanField(default=False)
    resolved_at = models.DateTimeField(null=True, blank=True)
    resolved_by = models.CharField(max_length=100, blank=True)
    resolution_notes = models.TextField(blank=True)
    
    # Timestamps
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    class Meta:
        ordering = ['-created_at']
        verbose_name = 'Alert'
        verbose_name_plural = 'Alerts'
    
    def __str__(self):
        return f"{self.get_severity_display()}: {self.device.name} - {self.message[:50]}"
    
    def acknowledge(self, user='system'):
        """Acknowledge the alert"""
        self.is_acknowledged = True
        self.acknowledged_by = user
        self.acknowledged_at = timezone.now()
        self.save(update_fields=['is_acknowledged', 'acknowledged_by', 'acknowledged_at'])
    
    def resolve(self, user='system', notes=''):
        """Resolve the alert"""
        self.is_active = False
        self.is_resolved = True
        self.resolved_by = user
        self.resolved_at = timezone.now()
        self.resolution_notes = notes
        self.save(update_fields=['is_active', 'is_resolved', 'resolved_by', 'resolved_at', 'resolution_notes'])


class DeviceStatusHistory(models.Model):
    """
    Stores historical status data for devices
    """
    device = models.ForeignKey(
        NetworkDevice, 
        on_delete=models.CASCADE, 
        related_name='status_history'
    )
    status = models.CharField(max_length=20)
    ping_ms = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    recorded_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-recorded_at']
        verbose_name = 'Device Status History'
        verbose_name_plural = 'Device Status Histories'
    
    def __str__(self):
        return f"{self.device.name} - {self.status} at {self.recorded_at}"


class PortLevelHistory(models.Model):
    """
    Stores historical power level data for ports
    """
    port = models.ForeignKey(
        DevicePort, 
        on_delete=models.CASCADE, 
        related_name='level_history'
    )
    level = models.DecimalField(max_digits=8, decimal_places=2)
    is_healthy = models.BooleanField(default=True)
    recorded_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['-recorded_at']
        verbose_name = 'Port Level History'
        verbose_name_plural = 'Port Level Histories'
    
    def __str__(self):
        return f"{self.port} - {self.level} dBm at {self.recorded_at}"
