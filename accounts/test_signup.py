from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.db import IntegrityError
from django.test import Client, TestCase
from django.urls import reverse

from fleet.models import Fleet, Vehicle
from .rate_limit import reserve_attempt

User = get_user_model()


class SignupTests(TestCase):
    password = 'Classroom-signup-72!'

    def data(self, **changes):
        return dict(sacco_name='Fictional Signup SACCO', first_name='Sample', last_name='Manager',
                    email='sample.signup@example.test', password1=self.password,
                    password2=self.password, **changes)

    def test_page_has_signup_links_accessible_fields_and_new_password_autofill(self):
        response = self.client.get(reverse('signup'))
        self.assertContains(response, 'Create an account')
        self.assertContains(response, 'autocomplete="organization"')
        self.assertContains(response, 'autocomplete="username"')
        self.assertContains(response, 'autocomplete="new-password"', count=2)
        self.assertContains(response, 'id="id_password1_helptext"')
        self.assertContains(response, 'name="csrfmiddlewaretoken"')
        self.assertContains(self.client.get(reverse('login')), reverse('signup'))
        self.assertIn('no-store', response['Cache-Control'])

    def test_signup_creates_isolated_manager_ignores_privileges_and_rotates_session(self):
        other = User.objects.create_user('other@example.test')
        Vehicle.objects.create(fleet=other.sacco, registration='PRIVATE01')
        old = self.client.session
        old['pre_signup'] = True
        old.save()
        response = self.client.post(reverse('signup'), self.data(
            sacco=other.sacco_id, sacco_id=other.sacco_id, role='operations',
            is_staff='true', is_superuser='true', next='https://example.com/'))
        self.assertRedirects(response, reverse('dashboard'))
        user = User.objects.get(email='sample.signup@example.test')
        self.assertEqual(user.role, User.Role.MANAGER)
        self.assertNotEqual(user.sacco_id, other.sacco_id)
        self.assertEqual(user.sacco.name, 'Fictional Signup SACCO')
        self.assertFalse(user.is_staff or user.is_superuser)
        self.assertTrue(user.check_password(self.password))
        self.assertNotEqual(user.password, self.password)
        self.assertEqual(self.client.session['_auth_user_id'], str(user.pk))
        self.assertNotEqual(self.client.session.session_key, old.session_key)
        self.assertTrue(self.client.session.get_expire_at_browser_close())
        self.assertNotContains(self.client.get(reverse('vehicles')), 'PRIVATE01')
        self.assertEqual(Fleet.objects.count(), 2)
        self.client.post(reverse('logout'))
        self.assertRedirects(self.client.post(reverse('login'), {
            'username': user.email, 'password': self.password}), reverse('dashboard'))

    def test_invalid_passwords_and_missing_fields_create_no_accounts_or_fleets(self):
        for changes in ({'password1': 'short', 'password2': 'short'},
                        {'password2': 'Different-signup-64!'}, {'sacco_name': ''}, {'sacco_name': 'A' * 101}, {'email': 'invalid'}):
            with self.subTest(changes=changes):
                data = self.data()
                data.update(changes)
                response = self.client.post(reverse('signup'), data)
                self.assertEqual(response.status_code, 200)
                self.assertTrue(response.context['form'].errors)
                self.assertNotContains(response, f'value="{data["password1"]}"')
                self.assertEqual((User.objects.count(), Fleet.objects.count()), (0, 0))

    def test_duplicate_email_is_case_insensitive_and_does_not_leave_a_fleet(self):
        User.objects.create_user('SAMPLE.SIGNUP@example.test', self.password)
        response = self.client.post(reverse('signup'), self.data())
        self.assertFormError(response.context['form'], 'email', 'An account already uses this email address.')
        self.assertEqual((User.objects.count(), Fleet.objects.count()), (1, 1))
        self.assertNotIn('_auth_user_id', self.client.session)

    def test_signup_requires_csrf(self):
        client = Client(enforce_csrf_checks=True)
        self.assertEqual(client.post(reverse('signup'), self.data()).status_code, 403)
        client.get(reverse('signup'))
        data = self.data()
        data['csrfmiddlewaretoken'] = client.cookies['csrftoken'].value
        self.assertRedirects(client.post(reverse('signup'), data), reverse('dashboard'))

    def test_throttle_returns_retry_after_without_password_or_new_fleet(self):
        for _ in range(5):
            reserve_attempt('sample.signup@example.test', '127.0.0.1', namespace='signup')
        response = self.client.post(reverse('signup'), self.data())
        self.assertEqual(response.status_code, 429)
        self.assertEqual(response['Retry-After'], '600')
        self.assertNotContains(response, self.password, status_code=429)
        self.assertEqual((User.objects.count(), Fleet.objects.count()), (0, 0))

    def test_failed_user_save_rolls_back_its_new_sacco(self):
        with patch('accounts.models.User.save', side_effect=IntegrityError('simulated failure')):
            with self.assertRaises(IntegrityError):
                self.client.post(reverse('signup'), self.data())
        self.assertEqual((User.objects.count(), Fleet.objects.count()), (0, 0))

    def test_signed_in_users_cannot_accidentally_create_another_workspace(self):
        user = User.objects.create_user('existing@example.test')
        self.client.force_login(user)
        self.assertRedirects(self.client.get(reverse('signup')), reverse('dashboard'))
        self.assertRedirects(self.client.post(reverse('signup'), self.data()), reverse('dashboard'))
        self.assertEqual((User.objects.count(), Fleet.objects.count()), (1, 1))

    def test_successful_registrations_still_count_toward_signup_ip_limit(self):
        with patch('accounts.rate_limit.IP_LIMIT', 1):
            self.assertRedirects(self.client.post(reverse('signup'), self.data()), reverse('dashboard'))
            self.client.post(reverse('logout'))
            data = self.data()
            data['email'] = 'second.signup@example.test'
            response = self.client.post(reverse('signup'), data)
        self.assertEqual(response.status_code, 429)
        self.assertEqual((User.objects.count(), Fleet.objects.count()), (1, 1))
