"""RE-03. Sesiones y archivos sintéticos para verificar presentación y autorización."""

from datetime import timedelta
from io import BytesIO
from unittest.mock import patch

from django.db import DatabaseError
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone

from analytics.models import ProductEvent
from leads.lead_magnet import issue_request
from leads.models import LeadMagnetAccess


class ResourceAccessTests(TestCase):
    def setUp(self):
        self.client = Client(enforce_csrf_checks=True)
        self.claim, self.token = issue_request('Persona privada', 'privado@example.invalid', False)
        self.url = reverse('lead_magnet_access', args=[self.token])
        self.available = self.enterContext(patch('leads.views.storage.available', return_value=True))
        self.open = self.enterContext(patch('leads.views.storage.open', side_effect=lambda key: BytesIO(b'PK-test')))

    def check_page(self, page, status, ready=False):
        self.assertEqual(page.status_code, status)
        self.assertEqual(page['Cache-Control'], 'private, no-store')
        self.assertEqual(page['Referrer-Policy'], 'strict-origin')
        self.assertIn('Cookie', page['Vary'])
        html = page.content.decode()
        self.assertIn('content="noindex,nofollow"', html)
        for private in (self.token, str(self.claim.execution), self.claim.name, self.claim.lead.email):
            self.assertNotIn(private, html)
        self.assertEqual('<form' in html, ready)
        self.assertEqual('name="operation"' in html, ready)
        self.assertEqual('class="quota"' in html, ready)
        self.assertEqual('href="./"' in html, status != 410)
        self.assertEqual('Solicitar otro enlace' in html, status == 410)
        if status in (409, 503):
            self.assertNotIn('agotó sus accesos', html)
            self.assertNotIn('Enlace vigente', html)
        return html

    def consult(self):
        page = self.client.get(self.url)
        self.check_page(page, 200, ready=True)
        return {'operation': page.context['operation'],
                'csrfmiddlewaretoken': self.client.cookies['csrftoken'].value}

    def count(self, expected):
        self.claim.refresh_from_db()
        self.assertEqual(self.claim.access_count, expected)
        self.assertEqual(LeadMagnetAccess.objects.filter(request=self.claim).count(), expected)
        self.assertEqual(ProductEvent.objects.filter(kind='LEADMAGNET_DELIVERED').count(), expected)

    def test_quota_and_file(self):
        for count in range(3):
            page = self.client.get(self.url)
            html = self.check_page(page, 200, ready=True)
            self.assertIn(f'<strong>{3 - count}</strong>', html)
            self.assertEqual('Último acceso' in html, count == 2)
            self.count(count)
            response = self.client.post(self.url, {
                'operation': page.context['operation'],
                'csrfmiddlewaretoken': self.client.cookies['csrftoken'].value,
            })
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response['Cache-Control'], 'no-store')
            self.assertEqual(response['Referrer-Policy'], 'no-referrer')
            self.assertEqual(b''.join(response.streaming_content), b'PK-test')
            self.count(count + 1)
        self.check_page(self.client.get(self.url), 410)

    def test_new_get_replaces_operation(self):
        old = self.consult()
        self.assertNotEqual(old['operation'], self.consult()['operation'])
        self.assertIn('Esta operación ya no está disponible', self.check_page(self.client.post(self.url, old), 409))
        self.count(0)

    def test_duplicate(self):
        data = self.consult()
        response = self.client.post(self.url, data)
        # El cliente de Django cierra la respuesta al agotar el flujo.
        self.assertEqual(b''.join(response.streaming_content), b'PK-test')
        self.assertIn('La operación ya fue autorizada', self.check_page(self.client.post(self.url, data), 409))
        self.count(1)

    def test_conflict_rolls_back(self):
        data = self.consult()
        with patch('leads.views.LeadMagnetAccess.objects.create', side_effect=DatabaseError):
            html = self.check_page(self.client.post(self.url, data), 409)
        self.assertIn('No se pudo autorizar esta operación', html)
        self.count(0)

    def test_expired_after_get(self):
        data = self.consult()
        self.claim.expires_at = timezone.now() - timedelta(seconds=1)
        self.claim.save(update_fields=['expires_at'])
        for page in (self.client.post(self.url, data), self.client.get(self.url)):
            self.assertIn('Este enlace ya no está vigente o agotó sus accesos', self.check_page(page, 410))
        self.count(0)

    def test_replaced(self):
        issue_request(self.claim.name, self.claim.lead.email, False)
        self.check_page(self.client.get(self.url), 410)
        self.count(0)

    def test_unavailable_get(self):
        self.available.return_value = False
        html = self.check_page(self.client.get(self.url), 200)
        self.assertIn('Archivo no disponible', html)
        self.assertIn(reverse('resources'), html)
        self.count(0)

    def test_unavailable_post(self):
        data = self.consult()
        self.available.return_value = False
        self.assertIn('no consumió un acceso', self.check_page(self.client.post(self.url, data), 503))
        self.count(0)

    def test_open_error(self):
        self.open.side_effect = OSError
        self.check_page(self.client.post(self.url, self.consult()), 503)
        self.count(0)

    def test_unknown_and_malformed(self):
        for token in ('X' * 43, 'malformado'):
            page = self.client.get(reverse('lead_magnet_access', args=[token]))
            self.assertEqual(page.status_code, 404)
            self.assertNotIn('lead_magnet_access.css', page.content.decode())

    def test_csrf_and_foreign_session(self):
        data = self.consult()
        rejected = self.client.post(self.url, {'operation': data['operation']})
        self.assertEqual(rejected.status_code, 403)
        self.assertNotIn('lead_magnet_access.css', rejected.content.decode())
        other = Client(enforce_csrf_checks=True)
        other.get(self.url)
        data['csrfmiddlewaretoken'] = other.cookies['csrftoken'].value
        self.check_page(other.post(self.url, data), 409)
        self.count(0)
