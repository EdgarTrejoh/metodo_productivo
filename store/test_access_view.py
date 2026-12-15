from datetime import datetime, timezone
from types import SimpleNamespace
from unittest.mock import patch
from uuid import UUID

from django.test import Client, SimpleTestCase, override_settings
from django.urls import reverse
from django.utils.html import escape

from store.views import AccessDenied, format_commercial_reference


RESOLUTION_ERRORS = {
    'invalid': 'Enlace inválido.',
    'replaced': 'Enlace inválido o reemplazado.',
    'unavailable': 'El acceso no está disponible.',
    'expired': 'La vigencia del acceso concluyó.',
    'unconfirmed': 'La compra no tiene confirmación TEST vigente.',
}
AUTHORIZATION_ERRORS = {
    'version': 'La versión adquirida no está disponible.',
    'review': 'El archivo adquirido requiere revisión.',
    'stale': 'El acceso ya no está vigente.',
    'limit': 'Se alcanzó el límite de descargas.',
}


def sample_access():
    order = SimpleNamespace(public_id=UUID(int=42), product_name_snapshot='Plantilla de control mensual',
                            product_version_snapshot='2.4')
    entitlement = SimpleNamespace(order=order, download_limit=5,
                                  expires_at=datetime(2026, 12, 18, 16, 30, tzinfo=timezone.utc))
    return SimpleNamespace(public_id=UUID(int=1), entitlement=entitlement)


@override_settings(TIME_ZONE='America/Mexico_City')
class AccessPresentationTests(SimpleTestCase):
    def setUp(self):
        self.record = sample_access()
        self.args = [self.record.public_id, 'prueba-ti05']
        self.url = reverse('store_access', args=self.args)
        self.download = reverse('store_download', args=self.args)
        self.order = self.record.entitlement.order
        self.reference = format_commercial_reference(self.order.public_id)
        self.resolve = self.enterContext(patch('store.views.resolve_access', return_value=self.record))
        self.completed = self.enterContext(patch('store.views.completed_count', return_value=0))
        self.begin = self.enterContext(patch('store.views.begin_download'))

    def check_response(self, response, code, policy='same-origin'):
        self.assertEqual(response.status_code, code)
        self.assertEqual(response['Referrer-Policy'], policy)
        self.assertEqual(response['Cache-Control'], 'private, no-store')

    def test_get_quota_and_history(self):
        for remaining in (5, 3, 2, 1, 0):
            with self.subTest(remaining=remaining):
                self.completed.return_value = 5 - remaining
                page = self.client.get(self.url)
                self.check_response(page, 200)
                self.resolve.assert_called_with(*self.args)
                self.completed.assert_called_with(self.record)
                for value in (self.order.product_name_snapshot, self.order.product_version_snapshot,
                              self.reference, '18/12/2026 10:30', 'America/Mexico_City',
                              'noindex,nofollow', reverse('store_recover'), f'class="quota">{remaining}<'):
                    self.assertContains(page, value)
                self.assertContains(page, 'Te queda una descarga según', count=int(remaining == 1))
                self.assertContains(page, '<form', count=int(bool(remaining)))
                self.assertContains(page, self.download, count=int(bool(remaining)))
                if remaining:
                    self.assertContains(page, f'method="post" action="{self.download}"')
                    self.assertContains(page, 'name="csrfmiddlewaretoken"')
                else:
                    self.assertContains(page, 'Descargas agotadas')
                    self.assertNotContains(page, 'prueba-ti05')
        self.begin.assert_not_called()

    def test_denials(self):
        errors = {**RESOLUTION_ERRORS, **AUTHORIZATION_ERRORS, 'escape': '<b>mensaje</b>'}
        for key, message in errors.items():
            with self.subTest(key=key):
                if key in AUTHORIZATION_ERRORS:
                    self.resolve.side_effect = None
                    self.begin.side_effect = AccessDenied(message)
                    page = self.client.post(self.download)
                else:
                    self.resolve.side_effect = AccessDenied(message)
                    page = self.client.get(self.url)
                self.check_response(page, 403)
                for value in (escape(message), 'noindex,nofollow', 'role="alert"', reverse('store_recover'),
                              reverse('contact'), reverse('store')):
                    self.assertContains(page, value, status_code=403)
                for value in (self.order.product_name_snapshot, self.reference, 'prueba-ti05', '<form',
                              'class="receipt"', 'class="stats"', 'store_access.js'):
                    self.assertNotContains(page, value, status_code=403)

    def test_invalid_csrf_or_origin_cannot_start_download(self):
        client = Client(enforce_csrf_checks=True)
        page = client.get(self.url)
        token = page.context['csrf_token']
        self.resolve.reset_mock()
        for origin, value in (
            ('http://testserver', None),
            ('http://testserver', 'invalid'),
            ('null', token),
            ('https://untrusted.invalid', token),
        ):
            with self.subTest(origin=origin, has_token=bool(value)):
                data = {'csrfmiddlewaretoken': value} if value else {}
                response = client.post(self.download, data, HTTP_ORIGIN=origin)
                self.assertEqual(response.status_code, 403)
                self.resolve.assert_not_called()
                self.begin.assert_not_called()

    def test_post_csrf_and_stream(self):
        client = Client(enforce_csrf_checks=True)
        self.check_response(client.get(self.download), 405, 'no-referrer')
        page = client.get(self.url)
        self.check_response(page, 200)
        version = SimpleNamespace(download_name='demo.bin', size_bytes=2)
        attempt = object()
        self.begin.return_value = version, attempt
        with patch('store.views.stream_private_version', return_value=iter([b'ok'])) as stream:
            response = client.post(self.download, {'csrfmiddlewaretoken': page.context['csrf_token']},
                                   HTTP_ORIGIN='http://testserver')
            self.check_response(response, 200, 'no-referrer')
            self.resolve.assert_called_with(*self.args)
            self.begin.assert_called_once_with(self.record)
            stream.assert_called_once_with(version, attempt)
            self.assertEqual(response['Content-Disposition'], 'attachment; filename="demo.bin"')
            self.assertEqual(response['Content-Length'], '2')
            self.assertEqual(b''.join(response.streaming_content), b'ok')
