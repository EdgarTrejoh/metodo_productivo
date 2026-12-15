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

    @patch('store.views.recover_email')
    def test_public_confirmation_and_fresh_get(self, recover):
        page = self.client.get(self.url)
        self.assertEqual(page['Referrer-Policy'], 'same-origin')
        self.assertContains(page, 'content="noindex,nofollow"')
        self.assertContains(page, f'method="post" action="{self.url}"')
        self.assertContains(page, 'type="email"')
        self.assertContains(page, 'maxlength="254"')
        self.assertContains(page, 'required')
        self.assertNotContains(page, 'Solicitud recibida')
        token = page.context['csrf_token']
        public = None
        for case, email, result in (
            ('eligible', 'una@example.invalid', True),
            ('invalid', 'sin-arroba', None),
            ('unknown', 'ausente@example.invalid', False),
            ('ineligible', 'agotada@example.invalid', False),
            ('limited', 'limite@example.invalid', False),
            ('multiple', 'varias@example.invalid', True),
        ):
            with self.subTest(case=case):
                recover.reset_mock()
                recover.return_value = result
                response = self.client.post(self.url, {'email': email, 'csrfmiddlewaretoken': token},
                                            HTTP_ORIGIN='http://testserver')
                if result is None:
                    recover.assert_not_called()
                else:
                    recover.assert_called_once_with(email, '127.0.0.1')
                self.assertTrue(response.context['sent'])
                self.assertEqual(response['Referrer-Policy'], 'same-origin')
                for value in ('Solicitud recibida', 'Si hay compras elegibles asociadas al correo indicado',
                              'Entorno TEST', 'no restablece descargas ni amplía la vigencia',
                              'content="noindex,nofollow"', reverse('contact'), reverse('store'),
                              f'href="{self.url}">Usar otro correo</a>'):
                    self.assertContains(response, value)
                self.assertNotContains(response, email)
                self.assertNotContains(response, '<form')
                if public is None:
                    public = response.content
                self.assertEqual(response.content, public)

        recover.reset_mock()
        fresh = self.client.get(self.url)
        self.assertFalse(fresh.context['sent'])
        self.assertFalse(fresh.context['form'].is_bound)
        self.assertNotContains(fresh, 'Solicitud recibida')
        recover.assert_not_called()

    @patch('store.views.recover_email')
    def test_bad_token_or_untrusted_origin_does_not_recover(self, recover):
        token = self.csrf_token()
        for origin, csrf in (('http://testserver', 'invalid'), ('null', token),
                             ('https://untrusted.invalid', token)):
            with self.subTest(origin=origin):
                response = self.client.post(self.url, {'email': 'prueba@example.invalid',
                                                       'csrfmiddlewaretoken': csrf},
                                            HTTP_ORIGIN=origin)
                self.assertEqual(response.status_code, 403)
                recover.assert_not_called()
