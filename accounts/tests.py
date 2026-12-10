from datetime import timedelta
from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import default_token_generator
from django.urls import reverse
from djoser.utils import encode_uid
from rest_framework import status
from rest_framework.test import APITestCase
from rest_framework_simplejwt.settings import api_settings
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken
from rest_framework_simplejwt.tokens import RefreshToken
from unittest.mock import patch
from django.core.files.uploadedfile import SimpleUploadedFile
from io import BytesIO
from PIL import Image


User = get_user_model()


class LogoutAPITests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='logout_user',
            password='TestPassword123!',
        )
        self.logout_url = '/auth/jwt/logout/'
        self.refresh_url = '/auth/jwt/refresh/'

    def post_logout(self, refresh=None, include_refresh=True):
        data = {}
        if include_refresh:
            data['refresh'] = refresh
        return self.client.post(self.logout_url, data, format='json')

    def post_refresh(self, refresh):
        return self.client.post(
            self.refresh_url,
            {'refresh': refresh},
            format='json',
        )

    def test_logout_blacklists_refresh_token_and_returns_204(self):
        refresh = RefreshToken.for_user(self.user)
        raw_refresh = str(refresh)

        response = self.post_logout(raw_refresh)

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertTrue(
            BlacklistedToken.objects.filter(token__jti=refresh['jti']).exists()
        )

        reused = self.post_refresh(raw_refresh)
        self.assertEqual(reused.status_code, status.HTTP_401_UNAUTHORIZED)

    def test_logout_does_not_require_authorization_header(self):
        refresh = RefreshToken.for_user(self.user)

        response = self.post_logout(str(refresh))

        self.assertEqual(self.client._credentials, {})
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertTrue(
            BlacklistedToken.objects.filter(token__jti=refresh['jti']).exists()
        )

    def test_logout_without_refresh_field_returns_400(self):
        response = self.post_logout(include_refresh=False)

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('refresh', response.data)

    def test_logout_with_invalid_token_returns_401(self):
        response = self.post_logout('not-a-valid-token')

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertEqual(BlacklistedToken.objects.count(), 0)

    def test_logout_with_expired_token_returns_401(self):
        refresh = RefreshToken.for_user(self.user)
        refresh.set_exp(lifetime=timedelta(seconds=-30))

        response = self.post_logout(str(refresh))

        self.assertEqual(response.status_code, status.HTTP_401_UNAUTHORIZED)
        self.assertFalse(
            BlacklistedToken.objects.filter(token__jti=refresh['jti']).exists()
        )

    def test_repeated_logout_of_blacklisted_token_is_idempotent(self):
        refresh = RefreshToken.for_user(self.user)
        raw_refresh = str(refresh)

        first = self.post_logout(raw_refresh)
        second = self.post_logout(raw_refresh)

        self.assertEqual(first.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(second.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(
            BlacklistedToken.objects.filter(token__jti=refresh['jti']).count(),
            1,
        )

    def test_logout_of_one_session_keeps_the_other_session_active(self):
        first_session = RefreshToken.for_user(self.user)
        second_session = RefreshToken.for_user(self.user)

        response = self.post_logout(str(first_session))

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(
            self.post_refresh(str(first_session)).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self.assertEqual(
            self.post_refresh(str(second_session)).status_code,
            status.HTTP_200_OK,
        )


class PasswordChangeTokenRevocationTests(APITestCase):
    def setUp(self):
        self.password = 'TestPassword123!'
        self.new_password = 'NewPassword456!'
        self.user = User.objects.create_user(
            username='password_user',
            password=self.password,
        )
        self.other_user = User.objects.create_user(
            username='other_password_user',
            password=self.password,
        )
        self.set_password_url = '/auth/users/set_password/'
        self.reset_confirm_url = '/auth/users/reset_password_confirm/'
        self.refresh_url = '/auth/jwt/refresh/'

    def authenticate(self, refresh):
        self.client.credentials(
            HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}'
        )

    def post_refresh(self, refresh):
        return self.client.post(
            self.refresh_url,
            {'refresh': str(refresh)},
            format='json',
        )

    def test_set_password_blacklists_user_tokens_and_keeps_other_users(self):
        first_session = RefreshToken.for_user(self.user)
        second_session = RefreshToken.for_user(self.user)
        other_session = RefreshToken.for_user(self.other_user)
        self.authenticate(first_session)

        response = self.client.post(
            self.set_password_url,
            {
                'current_password': self.password,
                'new_password': self.new_password,
            },
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(
            self.post_refresh(first_session).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self.assertEqual(
            self.post_refresh(second_session).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self.assertEqual(
            self.post_refresh(other_session).status_code,
            status.HTTP_200_OK,
        )
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password(self.new_password))

    def test_reset_password_confirm_blacklists_only_that_users_tokens(self):
        user_session = RefreshToken.for_user(self.user)
        other_session = RefreshToken.for_user(self.other_user)

        response = self.client.post(
            self.reset_confirm_url,
            {
                'uid': encode_uid(self.user.pk),
                'token': default_token_generator.make_token(self.user),
                'new_password': self.new_password,
            },
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(
            self.post_refresh(user_session).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self.assertEqual(
            self.post_refresh(other_session).status_code,
            status.HTTP_200_OK,
        )

    def test_already_blacklisted_tokens_do_not_fail_password_change(self):
        blacklisted = RefreshToken.for_user(self.user)
        active = RefreshToken.for_user(self.user)
        blacklisted.blacklist()
        self.authenticate(active)

        response = self.client.post(
            self.set_password_url,
            {
                'current_password': self.password,
                'new_password': self.new_password,
            },
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        self.assertEqual(
            BlacklistedToken.objects.filter(token__user=self.user).count(),
            2,
        )
        self.assertEqual(
            self.post_refresh(blacklisted).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )
        self.assertEqual(
            self.post_refresh(active).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_previous_access_token_remains_valid_until_it_expires(self):
        self.assertEqual(api_settings.ACCESS_TOKEN_LIFETIME, timedelta(minutes=15))
        self.assertFalse(api_settings.CHECK_REVOKE_TOKEN)

        refresh = RefreshToken.for_user(self.user)
        access = str(refresh.access_token)
        self.client.credentials(HTTP_AUTHORIZATION=f'Bearer {access}')

        response = self.client.post(
            self.set_password_url,
            {
                'current_password': self.password,
                'new_password': self.new_password,
            },
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        profile = self.client.get('/auth/users/me/')
        self.assertEqual(profile.status_code, status.HTTP_200_OK)
        self.assertEqual(profile.data['username'], self.user.username)
        self.assertEqual(
            self.post_refresh(refresh).status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_failed_set_password_does_not_blacklist_tokens(self):
        refresh = RefreshToken.for_user(self.user)
        self.authenticate(refresh)

        response = self.client.post(
            self.set_password_url,
            {
                'current_password': 'wrong-password',
                'new_password': self.new_password,
            },
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(
            BlacklistedToken.objects.filter(token__jti=refresh['jti']).exists()
        )
        self.assertEqual(
            self.post_refresh(refresh).status_code,
            status.HTTP_200_OK,
        )
        self.assertTrue(self.user.check_password(self.password))

    def test_failed_reset_password_confirm_does_not_blacklist_tokens(self):
        refresh = RefreshToken.for_user(self.user)

        response = self.client.post(
            self.reset_confirm_url,
            {
                'uid': encode_uid(self.user.pk),
                'token': 'invalid-token',
                'new_password': self.new_password,
            },
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertFalse(
            BlacklistedToken.objects.filter(token__jti=refresh['jti']).exists()
        )
        self.assertEqual(
            self.post_refresh(refresh).status_code,
            status.HTTP_200_OK,
        )


class RefreshRotationTests(APITestCase):
    def setUp(self):
        self.user = User.objects.create_user(
            username='rotation_user',
            password='TestPassword123!',
        )
        self.refresh_url = '/auth/jwt/refresh/'

    def test_rotation_blacklists_old_refresh_and_accepts_the_new_one(self):
        refresh = RefreshToken.for_user(self.user)
        old_refresh = str(refresh)

        rotated = self.client.post(
            self.refresh_url,
            {'refresh': old_refresh},
            format='json',
        )

        self.assertEqual(rotated.status_code, status.HTTP_200_OK)
        self.assertIn('access', rotated.data)
        self.assertIn('refresh', rotated.data)
        self.assertNotEqual(rotated.data['refresh'], old_refresh)
        self.assertTrue(
            BlacklistedToken.objects.filter(token__jti=refresh['jti']).exists()
        )

        reused = self.client.post(
            self.refresh_url,
            {'refresh': old_refresh},
            format='json',
        )
        self.assertEqual(reused.status_code, status.HTTP_401_UNAUTHORIZED)

        new_refresh = self.client.post(
            self.refresh_url,
            {'refresh': rotated.data['refresh']},
            format='json',
        )
        self.assertEqual(new_refresh.status_code, status.HTTP_200_OK)


class ExistingAuthRouteTests(APITestCase):
    def setUp(self):
        self.password = 'TestPassword123!'
        self.user = User.objects.create_user(
            username='existing_auth_user',
            password=self.password,
        )

    def test_jwt_create_verify_and_current_user_still_work(self):
        created = self.client.post(
            '/auth/jwt/create/',
            {
                'username': self.user.username,
                'password': self.password,
            },
            format='json',
        )

        self.assertEqual(created.status_code, status.HTTP_200_OK)
        self.assertIn('access', created.data)
        self.assertIn('refresh', created.data)

        verified = self.client.post(
            '/auth/jwt/verify/',
            {'token': created.data['access']},
            format='json',
        )
        self.assertEqual(verified.status_code, status.HTTP_200_OK)

        self.client.credentials(
            HTTP_AUTHORIZATION=f"Bearer {created.data['access']}"
        )
        profile = self.client.get('/auth/users/me/')
        self.assertEqual(profile.status_code, status.HTTP_200_OK)
        self.assertEqual(profile.data['username'], self.user.username)

    def test_djoser_user_and_jwt_route_names_still_resolve(self):
        self.assertEqual(reverse('jwt-create'), '/auth/jwt/create/')
        self.assertEqual(reverse('jwt-refresh'), '/auth/jwt/refresh/')
        self.assertEqual(reverse('jwt-verify'), '/auth/jwt/verify/')
        self.assertEqual(reverse('jwt-logout'), '/auth/jwt/logout/')
        self.assertEqual(reverse('user-me'), '/auth/users/me/')
        self.assertEqual(reverse('user-set-password'), '/auth/users/set_password/')
        self.assertEqual(
            reverse('user-reset-password-confirm'),
            '/auth/users/reset_password_confirm/',
        )
        self.assertEqual(reverse('user-reset-password'), '/auth/users/reset_password/')
        self.assertEqual(reverse('user-list'), '/auth/users/')


class UserRegistrationTests(APITestCase):
    def setUp(self):
        self.register_url = reverse('user-list')
        self.password = 'StrongPassword123!'

    def register(self, username, email=None):
        data = {
            'username': username,
            'password': self.password,
        }

        if email is not None:
            data['email'] = email

        return self.client.post(
            self.register_url,
            data,
            format='json',
        )

    def test_registration_requires_email(self):
        response = self.register(username='user_without_email')

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('email', response.data)
        self.assertFalse(
            User.objects.filter(username='user_without_email').exists()
        )

    def test_registration_rejects_blank_email(self):
        response = self.register(
            username='user_blank_email',
            email='',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('email', response.data)

    def test_registration_rejects_duplicate_email(self):
        User.objects.create_user(
            username='existing_user',
            email='habib@example.com',
            password=self.password,
        )

        response = self.register(
            username='new_user',
            email='habib@example.com',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('email', response.data)

    def test_registration_rejects_email_with_different_letter_case(self):
        User.objects.create_user(
            username='existing_user',
            email='Habib@example.com',
            password=self.password,
        )

        response = self.register(
            username='new_user',
            email='habib@EXAMPLE.com',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn('email', response.data)

    def test_registration_normalizes_email_to_lowercase(self):
        response = self.register(
            username='new_user',
            email='Habib@Example.COM',
        )

        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

        user = User.objects.get(username='new_user')
        self.assertEqual(user.email, 'habib@example.com')


class WelcomeEmailFailureTests(APITestCase):

    @patch(
        'accounts.emails.send_mail',
        side_effect=Exception('Email service unavailable')
    )
    def test_user_creation_succeeds_when_email_fails(self, mock_send_mail):

        with self.captureOnCommitCallbacks(execute=True):
            user = User.objects.create_user(
                username='email_failure_user',
                email='failure@example.com',
                password='TestPassword123!'
            )

        self.assertTrue(
            User.objects.filter(pk=user.pk).exists()
        )

        self.assertTrue(
            hasattr(user, 'profile')
        )

        mock_send_mail.assert_called_once()


class UserProfileAPITests(APITestCase):

    def setUp(self):
        self.password = 'TestPassword123!'

        self.user = User.objects.create_user(
            username='profile_user',
            email='profile@example.com',
            password=self.password,
        )

        self.other_user = User.objects.create_user(
            username='other_profile_user',
            email='other@example.com',
            password=self.password,
        )

        self.profile_url = '/auth/users/me/profile/'

    def authenticate(self, user):
        from rest_framework_simplejwt.tokens import RefreshToken

        refresh = RefreshToken.for_user(user)

        self.client.credentials(
            HTTP_AUTHORIZATION=f'Bearer {refresh.access_token}'
        )

    def test_unauthenticated_user_cannot_view_profile(self):
        response = self.client.get(self.profile_url)

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_authenticated_user_can_view_own_profile(self):
        self.authenticate(self.user)

        response = self.client.get(self.profile_url)

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(
            response.data['job_title'],
            self.user.profile.job_title,
        )

    def test_authenticated_user_can_update_own_profile(self):
        self.authenticate(self.user)

        response = self.client.patch(
            self.profile_url,
            {
                'job_title': 'Python Backend Developer',
                'bio': 'Learning Django REST Framework',
            },
            format='json',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.user.profile.refresh_from_db()

        self.assertEqual(
            self.user.profile.job_title,
            'Python Backend Developer',
        )

        self.assertEqual(
            self.user.profile.bio,
            'Learning Django REST Framework',
        )

    def test_unauthenticated_user_cannot_update_profile(self):
        response = self.client.patch(
            self.profile_url,
            {'job_title': 'Developer'},
            format='json',
        )

        self.assertEqual(
            response.status_code,
            status.HTTP_401_UNAUTHORIZED,
        )

    def test_profile_update_does_not_change_username_or_email(self):
        self.authenticate(self.user)

        response = self.client.patch(
            self.profile_url,
            {
                'username': 'hacked_username',
                'email': 'hacked@example.com',
            },
            format='json',
        )

        self.user.refresh_from_db()

        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(self.user.username, 'profile_user')
        self.assertEqual(self.user.email, 'profile@example.com')

    def test_user_can_upload_png_avatar(self):
        self.authenticate(self.user)

        image_buffer = BytesIO()

        image = Image.new('RGB', (100, 100), color='blue')
        image.save(image_buffer, format='PNG')
        image_buffer.seek(0)

        uploaded_image = SimpleUploadedFile(
            'avatar.png',
            image_buffer.getvalue(),
            content_type='image/png',
        )

        response = self.client.patch(
            self.profile_url,
            {'avatar': uploaded_image},
            format='multipart',
        )

        self.assertEqual(response.status_code, status.HTTP_200_OK)

        self.user.profile.refresh_from_db()

        self.assertTrue(
            self.user.profile.avatar.name.startswith('avatars/avatar')
        )
        self.assertTrue(
            self.user.profile.avatar.name.endswith('.png')
        )

    def test_user_cannot_upload_pdf_as_avatar(self):
        self.authenticate(self.user)

        file = SimpleUploadedFile(
            'document.pdf',
            b'%PDF-1.4 test content',
            content_type='application/pdf',
        )

        response = self.client.patch(
            self.profile_url,
            {'avatar': file},
            format='multipart',
        )

        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)