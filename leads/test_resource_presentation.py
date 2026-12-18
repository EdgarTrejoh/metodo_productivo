"""RE-01. Presentación y contrato de solicitud sin emisión de accesos reales."""

from types import SimpleNamespace
from unittest.mock import patch
from uuid import UUID

from django.test import Client, SimpleTestCase, override_settings
from django.urls import reverse


@override_settings(SESSION_ENGINE="django.contrib.sessions.backends.signed_cookies")
class ResourcePresentationTests(SimpleTestCase):
    def setUp(self):
        self.url = reverse('lead_magnet_resource')
        self.data = {'name': ' Persona ', 'email': 'Persona@Example.Invalid'}
        self.available = self.enterContext(patch('leads.views.storage.available', return_value=True))
        self.enterContext(patch('leads.views.ProductEvent.objects.create'))
        self.allowed = self.enterContext(patch('leads.views.allowed_request', return_value=True))
        self.issue = self.enterContext(patch('leads.views.issue_request', return_value=(
            SimpleNamespace(execution=UUID(int=1)), 'prueba')))
        self.send = self.enterContext(patch('leads.views.send_access_email'))

    def test_available(self):
        page = self.client.get(self.url)
        self.assertContains(page, 'tres accesos autorizados')
        self.assertContains(page, 'name="csrfmiddlewaretoken"')
        self.assertContains(page, 'name="commercial" type="checkbox">')
        self.assertContains(page, 'maxlength="120"')
        self.assertContains(page, 'maxlength="254"')
        self.assertContains(page, reverse('privacy'))
        self.assertEqual(list(page.context['form'].fields), ['name', 'email', 'commercial'])
        self.issue.assert_not_called()

    def test_unavailable(self):
        self.available.return_value = False
        for page, status in [(self.client.get(self.url), 200), (self.client.post(self.url, self.data), 503)]:
            self.assertNotContains(page, '<form', status_code=status)
            self.assertContains(page, 'deshabilitada', status_code=status)
            for route in ('resources', 'contact'):
                self.assertContains(page, reverse(route), status_code=status)
        self.issue.assert_not_called()

    def test_required_fields(self):
        page = self.client.post(self.url, {})
        for field in ('name', 'email'):
            self.assertContains(page, f'aria-invalid="true" aria-describedby="{field}-error"')
            self.assertContains(page, page.context['form'].errors[field][0])
        self.issue.assert_not_called()

    def test_invalid_email_preserves_values_and_opt_in(self):
        page = self.client.post(self.url, {'name': 'A & B', 'email': 'incorrecto', 'commercial': 'on'})
        self.assertContains(page, 'Escribe un correo electrónico válido.')
        self.assertContains(page, 'value="A &amp; B"')
        self.assertContains(page, 'value="incorrecto"')
        self.assertContains(page, 'type="checkbox" checked')
        self.issue.assert_not_called()

    def test_limited(self):
        self.allowed.return_value = False
        page = self.client.post(self.url, self.data)
        self.assertContains(page, 'Hay demasiadas solicitudes recientes.')
        self.assertContains(page, 'role="alert"')
        self.assertContains(page, 'value="Persona@Example.Invalid"')
        self.assertNotContains(page, 'type="checkbox" checked')
        self.issue.assert_not_called()

    def test_redirect_regardless_of_mail_acceptance(self):
        for commercial, sent in [(False, True), (True, False)]:
            with self.subTest(commercial=commercial, sent=sent):
                self.send.return_value = sent
                page = self.client.post(self.url, {**self.data, **({'commercial': 'on'} if commercial else {})})
                self.assertRedirects(page, reverse('lead_magnet_thanks'), fetch_redirect_response=False)
                self.issue.assert_called_with('Persona', 'persona@example.invalid', commercial)
                self.send.assert_called_once()
                self.send.reset_mock()

    def test_csrf(self):
        client = Client(enforce_csrf_checks=True)
        client.get(self.url)
        self.assertEqual(client.post(self.url, self.data).status_code, 403)
        self.issue.assert_not_called()
        data = {**self.data, 'csrfmiddlewaretoken': client.cookies['csrftoken'].value}
        self.assertRedirects(client.post(self.url, data), reverse('lead_magnet_thanks'),
                             fetch_redirect_response=False)
