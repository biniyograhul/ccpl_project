"""
User Management Models for SITI Network
========================================
"""

from django.db import models
from django.contrib.auth.models import AbstractUser
from django.utils import timezone

from .managers import UserManager


class UserRole(models.TextChoices):
    ADMIN = 'ADMIN', 'Administrator'
    WAREHOUSE_MANAGER = 'WAREHOUSE_MANAGER', 'Warehouse Manager'
    WAREHOUSE_STAFF = 'WAREHOUSE_STAFF', 'Warehouse Staff'
    SUPERVISOR = 'SUPERVISOR', 'Site Supervisor'
    TECHNICIAN = 'TECHNICIAN', 'Technician'
    ACCOUNTS = 'ACCOUNTS', 'Accounts'
    VIEWER = 'VIEWER', 'View Only'


class User(AbstractUser):
    """
    Custom User model for SITI Network stock management.
    """
    username = None
    email = models.EmailField('Email Address', unique=True)
    
    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['first_name', 'last_name']
    
    objects = UserManager()
    
    employee_id = models.CharField(max_length=50, unique=True, blank=True, null=True)
    role = models.CharField(
        max_length=20,
        choices=UserRole.choices,
        default=UserRole.VIEWER,
    )
    
    phone = models.CharField(max_length=20, blank=True)
    alternate_phone = models.CharField(max_length=20, blank=True)
    
    primary_location = models.ForeignKey(
        'stock.Terminal',
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='primary_users',
        help_text='Primary assigned location (for supervisors)',
    )
    
    address = models.TextField(blank=True)
    city = models.CharField(max_length=50, blank=True)
    state = models.CharField(max_length=50, blank=True)
    pincode = models.CharField(max_length=10, blank=True)
    
    profile_photo = models.ImageField(
        upload_to='user_photos/',
        blank=True,
        null=True,
    )
    
    date_of_joining = models.DateField(null=True, blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['first_name', 'last_name']
        verbose_name = 'User'
        verbose_name_plural = 'Users'

    def __str__(self):
        return f"{self.get_full_name()} ({self.get_role_display()})"

    def get_full_name(self):
        return f"{self.first_name} {self.last_name}".strip() or self.email

    def get_short_name(self):
        return self.first_name or self.email.split('@')[0]

    # Role checks
    @property
    def is_supervisor(self):
        return self.role == UserRole.SUPERVISOR

    @property
    def is_warehouse_manager(self):
        return self.role == UserRole.WAREHOUSE_MANAGER

    @property
    def is_warehouse_staff(self):
        return self.role in [UserRole.WAREHOUSE_MANAGER, UserRole.WAREHOUSE_STAFF]

    @property
    def is_admin_user(self):
        return self.role == UserRole.ADMIN or self.is_superuser

    @property
    def is_accounts(self):
        return self.role == UserRole.ACCOUNTS

    # Permission checks
    def can_approve_requisition(self):
        return self.role in [UserRole.ADMIN, UserRole.WAREHOUSE_MANAGER]

    def can_create_po(self):
        return self.role in [UserRole.ADMIN, UserRole.WAREHOUSE_MANAGER, UserRole.ACCOUNTS]

    def can_approve_po(self):
        return self.role in [UserRole.ADMIN, UserRole.WAREHOUSE_MANAGER]

    def can_receive_material(self):
        return self.role in [
            UserRole.ADMIN,
            UserRole.WAREHOUSE_MANAGER,
            UserRole.WAREHOUSE_STAFF,
            UserRole.SUPERVISOR,
        ]

    def can_issue_material(self):
        return self.role in [
            UserRole.ADMIN,
            UserRole.WAREHOUSE_MANAGER,
            UserRole.WAREHOUSE_STAFF,
        ]

    def can_create_requisition(self):
        return self.role in [
            UserRole.ADMIN,
            UserRole.WAREHOUSE_MANAGER,
            UserRole.SUPERVISOR,
            UserRole.TECHNICIAN,
        ]

    def can_view_reports(self):
        return self.role in [
            UserRole.ADMIN,
            UserRole.WAREHOUSE_MANAGER,
            UserRole.ACCOUNTS,
            UserRole.VIEWER,
        ]

    def can_manage_users(self):
        return self.role == UserRole.ADMIN or self.is_superuser

    def can_manage_masters(self):
        return self.role in [UserRole.ADMIN, UserRole.WAREHOUSE_MANAGER]

    def get_accessible_locations(self):
        """Return all locations this user can access."""
        from stock.models import Terminal, TerminalAccess
        
        if self.is_admin_user or self.is_warehouse_manager:
            return Terminal.objects.filter(is_active=True)
        
        location_ids = set()
        
        if self.primary_location_id:
            location_ids.add(self.primary_location_id)
        
        access_location_ids = TerminalAccess.objects.filter(
            user=self,
            is_active=True
        ).values_list('terminal_id', flat=True)
        location_ids.update(access_location_ids)
        
        supervised_ids = Terminal.objects.filter(
            models.Q(supervisor=self) | models.Q(alternate_supervisor=self),
            is_active=True
        ).values_list('id', flat=True)
        location_ids.update(supervised_ids)
        
        return Terminal.objects.filter(id__in=location_ids, is_active=True)

    def has_location_access(self, terminal, access_level=None):
        """Check if user has access to a specific terminal."""
        from stock.models import TerminalAccess
        
        if self.is_admin_user or self.is_warehouse_manager:
            return True
        
        if self.primary_location_id == terminal.id:
            return True
        
        if terminal.supervisor_id == self.id or terminal.alternate_supervisor_id == self.id:
            return True
        
        access_qs = TerminalAccess.objects.filter(
            user=self,
            terminal=terminal,
            is_active=True
        )
        
        if access_level:
            access_qs = access_qs.filter(access_level=access_level)
        
        return access_qs.exists()


class AuditLog(models.Model):
    """Audit trail for important actions."""
    
    class Action(models.TextChoices):
        CREATE = 'CREATE', 'Created'
        UPDATE = 'UPDATE', 'Updated'
        DELETE = 'DELETE', 'Deleted'
        POST = 'POST', 'Posted'
        CANCEL = 'CANCEL', 'Cancelled'
        APPROVE = 'APPROVE', 'Approved'
        REJECT = 'REJECT', 'Rejected'
        LOGIN = 'LOGIN', 'Logged In'
        LOGOUT = 'LOGOUT', 'Logged Out'
        PASSWORD_CHANGE = 'PASSWORD_CHANGE', 'Password Changed'

    timestamp = models.DateTimeField(auto_now_add=True)
    user = models.ForeignKey(
        User,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name='audit_logs',
    )
    action = models.CharField(max_length=20, choices=Action.choices)
    model_name = models.CharField(max_length=100)
    object_id = models.PositiveIntegerField(null=True, blank=True)
    object_repr = models.CharField(max_length=200)
    changes = models.JSONField(null=True, blank=True)
    ip_address = models.GenericIPAddressField(null=True, blank=True)
    user_agent = models.CharField(max_length=500, blank=True)
    remarks = models.TextField(blank=True)

    class Meta:
        ordering = ['-timestamp']
        indexes = [
            models.Index(fields=['user', 'timestamp']),
            models.Index(fields=['model_name', 'object_id']),
            models.Index(fields=['action', 'timestamp']),
        ]
        verbose_name = 'Audit Log'
        verbose_name_plural = 'Audit Logs'

    def __str__(self):
        user_str = self.user.get_full_name() if self.user else 'System'
        return f"{self.timestamp} - {user_str} - {self.action} - {self.model_name}"

    @classmethod
    def log(cls, user, action, obj, changes=None, remarks='', request=None):
        ip_address = None
        user_agent = ''
        
        if request:
            ip_address = cls.get_client_ip(request)
            user_agent = request.META.get('HTTP_USER_AGENT', '')[:500]
        
        return cls.objects.create(
            user=user,
            action=action,
            model_name=obj.__class__.__name__,
            object_id=obj.pk if hasattr(obj, 'pk') else None,
            object_repr=str(obj)[:200],
            changes=changes,
            ip_address=ip_address,
            user_agent=user_agent,
            remarks=remarks,
        )

    @staticmethod
    def get_client_ip(request):
        x_forwarded_for = request.META.get('HTTP_X_FORWARDED_FOR')
        if x_forwarded_for:
            ip = x_forwarded_for.split(',')[0].strip()
        else:
            ip = request.META.get('REMOTE_ADDR')
        return ip


class Notification(models.Model):
    """Notifications for users."""
    
    class NotificationType(models.TextChoices):
        REQUISITION_CREATED = 'REQ_CREATED', 'New Requisition'
        REQUISITION_APPROVED = 'REQ_APPROVED', 'Requisition Approved'
        REQUISITION_REJECTED = 'REQ_REJECTED', 'Requisition Rejected'
        MATERIAL_ISSUED = 'MAT_ISSUED', 'Material Issued'
        MATERIAL_RECEIVED = 'MAT_RECEIVED', 'Material Received'
        LOW_STOCK = 'LOW_STOCK', 'Low Stock Alert'
        PO_CREATED = 'PO_CREATED', 'PO Created'
        PO_APPROVED = 'PO_APPROVED', 'PO Approved'
        CHALLAN_RECEIVED = 'CHALLAN_RECEIVED', 'Challan Received'
        GENERAL = 'GENERAL', 'General Notification'

    recipient = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='notifications',
    )
    notification_type = models.CharField(
        max_length=20,
        choices=NotificationType.choices,
        default=NotificationType.GENERAL,
    )
    title = models.CharField(max_length=200)
    message = models.TextField()
    related_model = models.CharField(max_length=100, blank=True)
    related_object_id = models.PositiveIntegerField(null=True, blank=True)
    is_read = models.BooleanField(default=False)
    read_at = models.DateTimeField(null=True, blank=True)
    email_sent = models.BooleanField(default=False)
    email_sent_at = models.DateTimeField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['recipient', 'is_read']),
            models.Index(fields=['recipient', 'created_at']),
        ]
        verbose_name = 'Notification'
        verbose_name_plural = 'Notifications'

    def __str__(self):
        return f"{self.title} - {self.recipient.get_full_name()}"

    def mark_as_read(self):
        if not self.is_read:
            self.is_read = True
            self.read_at = timezone.now()
            self.save(update_fields=['is_read', 'read_at'])

    @classmethod
    def create_notification(cls, recipient, notification_type, title, message,
                            related_obj=None, send_email=False):
        notification = cls.objects.create(
            recipient=recipient,
            notification_type=notification_type,
            title=title,
            message=message,
            related_model=related_obj.__class__.__name__ if related_obj else '',
            related_object_id=related_obj.pk if related_obj else None,
        )
        
        if send_email:
            # TODO: Implement email sending
            pass
        
        return notification

    @classmethod
    def notify_users(cls, users, notification_type, title, message,
                     related_obj=None, send_email=False):
        notifications = []
        for user in users:
            notifications.append(
                cls.create_notification(
                    recipient=user,
                    notification_type=notification_type,
                    title=title,
                    message=message,
                    related_obj=related_obj,
                    send_email=send_email,
                )
            )
        return notifications