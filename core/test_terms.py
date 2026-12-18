from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import yaml
from django.conf import settings
from django.test import SimpleTestCase, override_settings
from django.urls import reverse


@override_settings(DJANGO_ENV='local')
class TermsPresentationTests(SimpleTestCase):
    def setUp(self):
        directory = TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.path = Path(directory.name) / 'synthetic.yaml'
        self.settings_override = override_settings(SITE_CONFIG_PATH=self.path)
        self.settings_override.enable()
        self.addCleanup(self.settings_override.disable)
        self.config = yaml.safe_load((settings.BASE_DIR / 'config.example.yaml').read_text(encoding='utf8'))

    def save(self):
        self.path.write_text(yaml.safe_dump(self.config), encoding='utf8')

    def complete_privacy(self):
        self.config['responsable'].update(nombre_legal='Identidad sintética', domicilio='Domicilio sintético')
        self.config['privacidad'].update(
            version_aviso='PRUEBA-ARCO', fecha_actualizacion='2026-12-18',
            correo_arco='arco@example.invalid', responsable_atencion='Atención de prueba',
        )
        self.save()

    def test_local_document_and_links(self):
        self.assertEqual(reverse('terms'), '/terminos/')
        response = self.client.get('/terminos/')
        self.assertTemplateUsed(response, 'terms.html')
        self.assertContains(response, 'content="noindex,nofollow"')
        self.assertContains(response, '<h1>', count=1)
        self.assertContains(response, '<h1>Términos de <span>uso y compra</span></h1>')
        self.assertContains(response, 'href="/privacidad/">Aviso de Privacidad</a>')
        self.assertContains(response, 'href="/">Ir al inicio</a>')
        self.assertNotContains(response, 'href="#"')
        self.assertNotContains(response, str(self.path))
        for name in ('operador', 'uso', 'gratuitos', 'tienda', 'entrega', 'licencia',
                     'reembolsos', 'facturacion', 'cambios'):
            self.assertContains(response, f'href="#terminos-{name}"', count=1)
            self.assertContains(response, f'id="terminos-{name}"', count=1)
            self.assertContains(response, f'aria-labelledby="terminos-{name}"', count=1)

    def test_missing_identity(self):
        response = self.client.get('/terminos/')
        self.assertIsNone(response.context['site_admin_config'])
        self.assertContains(response, '[nombre legal del proveedor]')
        self.assertContains(response, '[domicilio físico]')

    def test_partial_then_updated_identity_in_both_documents(self):
        self.config['responsable']['nombre_legal'] = 'Ejemplo <prueba> & socios'
        self.save()
        for route in ('/terminos/', '/privacidad/'):
            response = self.client.get(route)
            self.assertContains(response, 'Ejemplo &lt;prueba&gt; &amp; socios')
            self.assertNotContains(response, '<prueba>')
            self.assertContains(response, '[domicilio físico]' if route == '/terminos/' else 'domicilio pendiente')
        self.complete_privacy()
        for route in ('/terminos/', '/privacidad/'):
            response = self.client.get(route)
            self.assertContains(response, 'Identidad sintética')
            self.assertContains(response, 'Domicilio sintético')
            self.assertNotContains(response, 'Ejemplo &lt;prueba&gt;')

    def test_privacy_does_not_supply_terms_version_or_commercial_contact(self):
        self.complete_privacy()
        privacy = self.client.get('/privacidad/')
        self.assertTrue(privacy.context['site_admin_config_ready'])
        terms = self.client.get('/terminos/')
        for value in ('PRUEBA-ARCO', '2026-12-18', 'arco@example.invalid', 'Atención de prueba'):
            self.assertContains(privacy, value)
            self.assertNotContains(terms, value)
        for label in ('Versión pendiente', 'Fecha de vigencia por definir', '[correo de atención]',
                      '[teléfono]', '[canal de facturación]', '[plazo por definir]'):
            self.assertContains(terms, label)
        self.assertNotContains(terms, '5 días hábiles')

    @override_settings(DJANGO_ENV='staging')
    def test_staging_remains_provisional(self):
        self.complete_privacy()
        response = self.client.get('/terminos/')
        self.assertTemplateUsed(response, 'section.html')
        self.assertTemplateNotUsed(response, 'terms.html')
        self.assertContains(response, 'Términos de uso en preparación.')
        self.assertNotContains(response, 'Identidad sintética')
        self.assertNotIn('site_admin_config', response.context)

    def test_unrelated_page_does_not_load_identity(self):
        with patch('core.context_processors.load_site_config') as load:
            response = self.client.get('/acerca/')
            self.assertEqual(response.status_code, 200)
            self.assertNotIn('site_admin_config', response.context)
            load.assert_not_called()

    def test_delivery_and_refund_distinctions(self):
        response = self.client.get('/terminos/')
        self.assertContains(response, 'class="legal-summary"', count=2)
        for phrase in ('72 horas', 'tres accesos autorizados', 'Abrir el enlace no consume un acceso',
                       '336 horas', 'tres descargas completadas', 'por pedido',
                       'el servidor registra la transferencia íntegra', 'no reinicia el plazo ni repone descargas',
                       '3 de 3', 'aunque ya hayas descargado', 'La regla de 3 de 3 no limita estos derechos',
                       'El CFDI se emite manualmente', 'conservamos la versión y la fecha de tu aceptación'):
            self.assertContains(response, phrase)
