from django.test import TestCase
from rest_framework.test import APIClient

from accounts.models import CustomUser, Role
from .models import Institution


class InstitutionAdminEmailUpdateTests(TestCase):
    def setUp(self):
        self.institution = Institution.objects.create(
            name='Old College',
            short_name='OLD',
            email='admin@old.example',
        )
        self.super_admin_role = Role.objects.create(
            name='super_admin',
            display_name='Super Admin',
            hierarchy_level=1,
        )
        self.platform_admin_role = Role.objects.create(
            name='platform_admin',
            display_name='Platform Admin',
            hierarchy_level=0,
        )
        self.institution_admin = CustomUser.objects.create_user(
            email=self.institution.email,
            username='admin_old',
            first_name='Institution',
            last_name='Admin',
            role=self.super_admin_role,
            password='EarlierPass@123',
            institution=self.institution,
        )
        self.platform_admin = CustomUser.objects.create_user(
            email='platform@example.com',
            username='platform_admin',
            first_name='Platform',
            last_name='Admin',
            role=self.platform_admin_role,
            password='PlatformPass@123',
        )
        self.client = APIClient()
        self.client.force_authenticate(user=self.platform_admin)

    def test_new_institution_email_logs_in_with_existing_password(self):
        response = self.client.put(
            f'/api/institutions/{self.institution.pk}/',
            {
                'name': 'New College',
                'short_name': 'OLD',
                'email': 'admin@new.example',
                'address': '',
                'is_active': True,
            },
            format='json',
        )
        self.assertEqual(response.status_code, 200, response.data)

        self.institution_admin.refresh_from_db()
        self.assertEqual(self.institution_admin.email, 'admin@new.example')

        login_response = APIClient().post(
            '/api/auth/login/',
            {'email': 'admin@new.example', 'password': 'EarlierPass@123'},
            format='json',
        )
        self.assertEqual(login_response.status_code, 200, login_response.data)
