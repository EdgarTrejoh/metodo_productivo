"""RE-02. Sesiones de prueba sin acceso al archivo ni al correo operativo."""

from datetime import timedelta
from unittest.mock import patch
from uuid import uuid4

from django.test import Client, TestCase
from django.urls import reverse

from leads.lead_magnet import issue_request
from leads.models import Consent, LeadMagnetRequest


class ThanksPresentationTests(TestCase):
    def setUp(self):
        self.url = reverse('lead_magnet_thanks')
        self.resource = reverse('lead_magnet_resource')
        self.client = Client(enforce_csrf_checks=True)
        self.available = self.enterContext(patch('leads.views.storage.available', return_value=True))
        self.allowed = self.enterContext(patch('leads.views.allowed_request', return_value=True))
        self.send = self.enterContext(patch('leads.views.send_access_email'))

    def select(self, execution):
        session = self.client.session
        session['lead_magnet_claim'] = str(execution)
        session.save()

    def prepare(self, status='failed', commercial=False):
        self.claim, token = issue_request('Nombre privado', 'privado@example.invalid', commercial)
        self.claim.email_status = status
        self.claim.save(update_fields=['email_status'])
        self.select(self.claim.execution)
        page = self.client.get(self.url)
        self.available.assert_not_called()
        self.allowed.assert_not_called()
        self.check_page(page, status == 'failed', status == 'sent')
        self.assertNotContains(page, token)
        return page

    def check_page(self, page, retry=False, another=False, code=200):
        self.assertEqual(page.status_code, code)
        html = page.content.decode()
        for private in (self.claim.name, self.claim.lead.email, self.claim.token_hash, str(self.claim.execution)):
            self.assertNotIn(private, html)
        self.assertIn('content="noindex,nofollow"', html)
        self.assertEqual(html.count('<form'), int(retry))
        self.assertEqual(html.count('Reintentar envío'), int(retry))
        self.assertEqual('name="csrfmiddlewaretoken"' in html, retry)
        self.assertEqual(f'href="{self.resource}"' in html, another)
        for route in ('resources', 'contact', 'entry'):
            self.assertIn(f'href="{reverse(route)}"', html)
        self.assertIn('tres accesos autorizados', html)
        self.assertIn('Confirmar la descarga autoriza una entrega y consume un acceso', html)

    def post(self):
        return self.client.post(self.url, {'csrfmiddlewaretoken': self.client.cookies['csrftoken'].value})

    def test_missing_and_unknown_claim(self):
        self.assertRedirects(self.client.get(self.url), self.resource, fetch_redirect_response=False)
        self.select(uuid4())
        self.assertRedirects(self.client.get(self.url), self.resource, fetch_redirect_response=False)

    def test_sent(self):
        page = self.prepare('sent')
        self.assertContains(page, 'Esto no confirma entrega a un correo real.')
        self.assertContains(page, 'Solicitar con otro correo')

    def test_pending(self):
        page = self.prepare('pending')
        self.assertContains(page, 'todavía no tenemos confirmación')
        self.assertNotContains(page, 'No pudimos enviar')
        self.assertNotContains(page, 'aceptó el mensaje')

    def test_sent_and_pending_ignore_post(self):
        self.prepare()
        for status in ('sent', 'pending'):
            self.claim.email_status = status
            self.claim.save(update_fields=['email_status'])
            self.check_page(self.post(), another=status == 'sent')
        self.assertEqual(LeadMagnetRequest.objects.count(), 1)
        self.send.assert_not_called()
        self.allowed.assert_not_called()

    def test_blocked(self):
        self.prepare()
        self.available.return_value = False
        page = self.post()
        self.check_page(page, code=503)
        self.assertIn('El archivo privado ya no está disponible', page.content.decode())
        self.allowed.assert_not_called()
        self.send.assert_not_called()

    def test_limited(self):
        self.prepare()
        self.allowed.return_value = False
        page = self.post()
        self.check_page(page, code=429)
        self.assertIn('Hubo demasiados reintentos recientes', page.content.decode())
        self.send.assert_not_called()

    def test_missing_csrf(self):
        self.prepare()
        self.assertEqual(self.client.post(self.url).status_code, 403)
        self.allowed.assert_not_called()
        self.send.assert_not_called()

    def check_retry(self, commercial):
        page = self.prepare(commercial=commercial)
        self.assertContains(page, '<form method="post">')
        self.assertContains(page, 'Si se autoriza el reintento')
        self.assertRedirects(self.post(), self.url, fetch_redirect_response=False)
        self.claim.refresh_from_db()
        self.assertFalse(self.claim.active)
        new = LeadMagnetRequest.objects.get(active=True)
        self.assertNotEqual(new.token_hash, self.claim.token_hash)
        self.assertEqual(new.expires_at - new.issued_at, timedelta(hours=72))
        self.assertEqual(new.access_count, 0)
        self.assertEqual(self.client.session['lead_magnet_claim'], str(new.execution))
        self.assertEqual(Consent.objects.get(execution=new.execution, purpose='commercial').granted, commercial)
        self.send.assert_called_once()
        self.assertEqual(self.send.call_args.args[0], new)

    def test_retry_with_consent(self):
        self.check_retry(True)

    def test_retry_without_consent(self):
        self.check_retry(False)
