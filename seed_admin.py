import os
import django

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')
django.setup()

from accounts.models import CustomUser, Role

# Create 8 roles
roles_data = {
    'super_admin': 'Super Admin',
    'principal': 'Principal',
    'hod': 'Head of Department',
    'faculty': 'Faculty',
    'student': 'Student',
    'admin_staff': 'Admin Staff',
    'accountant': 'Accountant',
    'hr_manager': 'HR Manager'
}

print("Creating roles...")
for role_name, description in roles_data.items():
    role, created = Role.objects.get_or_create(
        name=role_name,
        defaults={'description': description}
    )
    if created:
        print(f"  [OK] Created role: {role_name}")
    else:
        print(f"  [OK] Role already exists: {role_name}")

print(f"\nTotal roles: {Role.objects.count()}")

# Create Super Admin
print("\nCreating super admin...")
try:
    admin_role = Role.objects.get(name='super_admin')
    admin, created = CustomUser.objects.get_or_create(
        email='admin@collegeerp.com',
        defaults={
            'username': 'admin',
            'first_name': 'Super',
            'last_name': 'Admin',
            'role': admin_role
        }
    )
    if created:
        admin.set_password('Admin@12345')
        admin.save()
        print("  [OK] Super admin created successfully!")
        print(f"  Email: admin@collegeerp.com")
        print(f"  Password: Admin@12345")
    else:
        admin.set_password('Admin@12345')
        admin.save()
        print("  [OK] Super admin already exists, password reset to: Admin@12345")
except Exception as e:
    print(f"  [ERROR] Error creating admin: {e}")

print("\n[OK] Setup complete! You can now login at: http://127.0.0.1:8000/login/")
