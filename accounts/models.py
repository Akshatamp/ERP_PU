from django.db import models
from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.core.validators import RegexValidator
from institution.models import InstitutionAwareManager


class Role(models.Model):
    ROLE_CHOICES = [
        ('super_admin', 'Super Admin'),
        ('principal', 'Principal'),
        ('hod', 'Head of Department'),
        ('faculty', 'Faculty'),
        ('student', 'Student'),
        ('admin_staff', 'Admin Staff'),
        ('accountant', 'Accountant'),
        ('hr_manager', 'HR Manager'),
    ]
    
    name = models.CharField(max_length=50, unique=True)
    display_name = models.CharField(max_length=100)
    description = models.TextField(blank=True)
    hierarchy_level = models.IntegerField()
    
    class Meta:
        ordering = ['hierarchy_level']
    
    def __str__(self):
        return self.display_name


class ModulePermission(models.Model):
    role = models.ForeignKey(Role, on_delete=models.CASCADE, related_name='module_permissions')
    institution = models.ForeignKey('institution.Institution', on_delete=models.CASCADE)
    module = models.CharField(max_length=100)
    can_create = models.BooleanField(default=False)
    can_view = models.BooleanField(default=False)
    can_update = models.BooleanField(default=False)
    can_delete = models.BooleanField(default=False)
    can_approve = models.BooleanField(default=False)
    can_export = models.BooleanField(default=False)
    
    class Meta:
        unique_together = ('role', 'institution', 'module')
        verbose_name = 'Module Permission'
        verbose_name_plural = 'Module Permissions'
    
    def __str__(self):
        return f"{self.role.display_name} - {self.module}"


class InstitutionAwareUserManager(InstitutionAwareManager, BaseUserManager):
    """Manager that combines institution filtering with user creation methods."""

    def create_user(self, email, username, first_name, last_name, role, password=None, **extra_fields):
        if not email:
            raise ValueError('The Email field must be set')
        if not username:
            raise ValueError('The Username field must be set')
        if not first_name:
            raise ValueError('The First Name field must be set')
        if not last_name:
            raise ValueError('The Last Name field must be set')
        if not role:
            raise ValueError('The Role field must be set')

        email = self.normalize_email(email)
        user = self.model(
            email=email,
            username=username,
            first_name=first_name,
            last_name=last_name,
            role=role,
            **extra_fields
        )
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, username, first_name, last_name, role, password=None, **extra_fields):
        extra_fields.setdefault('is_staff', True)
        extra_fields.setdefault('is_superuser', True)
        extra_fields.setdefault('is_active', True)
        extra_fields.setdefault('is_verified', True)

        if extra_fields.get('is_staff') is not True:
            raise ValueError('Superuser must have is_staff=True.')
        if extra_fields.get('is_superuser') is not True:
            raise ValueError('Superuser must have is_superuser=True.')

        return self.create_user(email, username, first_name, last_name, role, password, **extra_fields)

    def get_queryset(self):
        """Override to use global querysets for user creation operations."""
        # For user creation, we need access to all users
        # Use the parent InstitutionAwareManager's get_queryset
        return super().get_queryset()


class CustomUser(AbstractBaseUser, PermissionsMixin):
    phone_validator = RegexValidator(
        regex=r'^\+?1?\d{9,15}$',
        message="Phone number must be entered in the format: '+999999999'. Up to 15 digits allowed."
    )
    
    email = models.EmailField(unique=True)
    username = models.CharField(max_length=150, unique=True)
    first_name = models.CharField(max_length=150)
    last_name = models.CharField(max_length=150)
    role = models.ForeignKey(Role, on_delete=models.PROTECT, related_name='users')
    phone = models.CharField(max_length=20, blank=True, validators=[phone_validator])
    profile_picture = models.ImageField(upload_to='profile_pics/', blank=True, null=True)
    institution = models.ForeignKey('institution.Institution', on_delete=models.CASCADE, null=True, blank=True)
    is_active = models.BooleanField(default=True)
    is_staff = models.BooleanField(default=False)
    is_verified = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    
    USERNAME_FIELD = 'email'
    REQUIRED_FIELDS = ['username', 'first_name', 'last_name', 'role']
    
    objects = InstitutionAwareUserManager()
    
    class Meta:
        ordering = ['-created_at']
        verbose_name = 'User'
        verbose_name_plural = 'Users'
    
    def get_full_name(self):
        return f"{self.first_name} {self.last_name}".strip()

    def get_short_name(self):
        return self.first_name
        
    def __str__(self):
        return self.email

    def get_full_name(self):
        """
        Returns the first_name plus the last_name, with a space in between.
        """
        full_name = f'{self.first_name} {self.last_name}'
        return full_name.strip()

    @property
    def full_name(self):
        """
        Property for accessing full name - useful for serializers.
        """
        return self.get_full_name()
