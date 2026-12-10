"""Cobertura HTTP de la entrada pública de recuperación, sin envíos reales."""

from unittest.mock import patch

from django.test import Client, SimpleTestCase
from django.urls import reverse


class RecoveryViewTests(SimpleTestCase):
    def setUp(self):
        self.url = reverse('store_recover')
        self.client = Client(enforce_csrf_checks=True)

    def csrf_token(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        return self.client.cookies['csrftoken'].value

    def test_get_shows_recovery_form_and_csrf(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'name="email"')
        self.assertContains(response, 'name="csrfmiddlewaretoken"')
        self.assertContains(response, 'Solicitar enlace')

    @patch('store.views.recover_email')
    def test_post_requires_csrf(self, recover):
        self.csrf_token()
        response = self.client.post(self.url, {'email': 'cliente@example.com'})
        self.assertEqual(response.status_code, 403)
        recover.assert_not_called()

    @patch('store.views.recover_email', return_value=True)
    def test_valid_post_calls_existing_recovery_service(self, recover):
        token = self.csrf_token()
        response = self.client.post(self.url, {'email': 'cliente@example.com'},
                                    HTTP_X_CSRFTOKEN=token)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Si hay compras elegibles')
        self.assertNotContains(response, 'enviaremos un enlace nuevo')
        recover.assert_called_once_with('cliente@example.com', '127.0.0.1')

    @patch('store.views.recover_email')
    def test_invalid_email_keeps_generic_reply_without_recovery(self, recover):
        token = self.csrf_token()
        response = self.client.post(self.url, {'email': 'correo-invalido'},
                                    HTTP_X_CSRFTOKEN=token)
        self.assertEqual(response.status_code, 200)
        self.assertContains(response, 'Si hay compras elegibles')
        self.assertNotContains(response, 'correo-invalido')
        recover.assert_not_called()

    def test_response_does_not_enumerate_buyers(self):
        token = self.csrf_token()
        with patch('store.views.recover_email', return_value=True) as existing:
            known = self.client.post(self.url, {'email': 'cliente@example.com'},
                                     HTTP_X_CSRFTOKEN=token)
        with patch('store.views.recover_email', return_value=False) as missing:
            unknown = self.client.post(self.url, {'email': 'ausente@example.com'},
                                       HTTP_X_CSRFTOKEN=token)
        self.assertEqual((known.status_code, unknown.status_code), (200, 200))
        self.assertEqual(known.content, unknown.content)
        existing.assert_called_once()
        missing.assert_called_once()
