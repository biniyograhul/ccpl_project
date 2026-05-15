"""
Custom User Manager for SITI Network
"""

from django.contrib.auth.models import BaseUserManager


class UserManager(BaseUserManager):
    """
    Custom user manager for email-based authentication.
    """
    
    def create_user(self, email, password=None, **extra_fields):
        if not email:
            raise ValueError('Email is required')
        
        email = self.normalize_email(email)
        user = self.model(email=email, **extra_fields)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        extra_fields.setdefault('is_active', True)
        extra_fields.setdefault('role', 'ADMIN')
        
        if extra_fields.get('is_staff') is not True:
            raise ValueError('Superuser must have is_staff=True.')
        if extra_fields.get('is_superuser') is not True:
            raise ValueError('Superuser must have is_superuser=True.')
        
        return self.create_user(email, password, **extra_fields)

    def get_by_natural_key(self, email):
        return self.get(email__iexact=email)

    # Custom querysets
    def active(self):
        return self.filter(is_active=True)

    def supervisors(self):
        return self.active().filter(role='SUPERVISOR')

    def warehouse_staff(self):
        return self.active().filter(role__in=['WAREHOUSE_MANAGER', 'WAREHOUSE_STAFF'])

    def admins(self):
        return self.active().filter(role='ADMIN')

    def by_role(self, role):
        return self.active().filter(role=role)