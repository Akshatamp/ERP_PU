from django.test import TestCase
from rest_framework.test import APIClient
from rest_framework_simplejwt.tokens import RefreshToken

from institution.models import Institution, set_current_institution, set_allow_all
from accounts.models import CustomUser, Role


def auth_client(user):
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION='Bearer ' + str(RefreshToken.for_user(user).access_token))
    return client


class UserStatusAndResetPasswordTests(TestCase):
    def setUp(self):
        set_allow_all(True)
        self.institution = Institution.objects.create(name='Test College', short_name='TCU')
        set_current_institution(self.institution)

        self.super_admin_role = Role.objects.create(name='super_admin', hierarchy_level=1)
        self.faculty_role = Role.objects.create(name='faculty', hierarchy_level=5)

        self.super_admin = CustomUser.objects.create(
            username='admin1', email='admin1@test.com', role=self.super_admin_role,
            institution=self.institution, first_name='Admin', last_name='One'
        )
        self.faculty = CustomUser.objects.create(
            username='fac1', email='fac1@test.com', role=self.faculty_role,
            institution=self.institution, first_name='Fac', last_name='Ulti'
        )
        self.faculty.set_password('OldPass@123')
        self.faculty.save()

    def test_super_admin_can_deactivate_user_via_patch(self):
        client = auth_client(self.super_admin)
        response = client.patch(f'/api/auth/users/{self.faculty.id}/', {'is_active': False}, format='json')
        self.assertEqual(response.status_code, 200)
        self.faculty.refresh_from_db()
        self.assertFalse(self.faculty.is_active)

    def test_super_admin_can_reactivate_user_via_patch(self):
        self.faculty.is_active = False
        self.faculty.save()
        client = auth_client(self.super_admin)
        response = client.patch(f'/api/auth/users/{self.faculty.id}/', {'is_active': True}, format='json')
        self.assertEqual(response.status_code, 200)
        self.faculty.refresh_from_db()
        self.assertTrue(self.faculty.is_active)

    def test_non_admin_cannot_toggle_is_active(self):
        client = auth_client(self.faculty)
        response = client.patch(f'/api/auth/users/{self.faculty.id}/', {'is_active': False}, format='json')
        self.assertEqual(response.status_code, 403)
        self.faculty.refresh_from_db()
        self.assertTrue(self.faculty.is_active)

    def test_super_admin_can_reset_faculty_password(self):
        client = auth_client(self.super_admin)
        response = client.post(f'/api/auth/users/{self.faculty.id}/reset-password/', {}, format='json')
        self.assertEqual(response.status_code, 200)
        new_password = response.data['password']
        self.assertTrue(new_password)
        self.faculty.refresh_from_db()
        self.assertTrue(self.faculty.check_password(new_password))
        self.assertFalse(self.faculty.check_password('OldPass@123'))

    def test_faculty_cannot_reset_password(self):
        client = auth_client(self.faculty)
        response = client.post(f'/api/auth/users/{self.faculty.id}/reset-password/', {}, format='json')
        self.assertEqual(response.status_code, 403)

    def test_me_serializer_exposes_institution_logo(self):
        self.institution.logo = None
        client = auth_client(self.faculty)
        response = client.get('/api/auth/me/')
        self.assertEqual(response.status_code, 200)
        self.assertIn('institution_logo', response.data['user'])
        self.assertIsNone(response.data['user']['institution_logo'])
