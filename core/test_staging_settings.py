"""Configuración de staging para Render: disco único, SMTP y Stripe TEST."""

import json
import os
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from django.core.management import call_command
from django.core.management.base import CommandError
from django.test import SimpleTestCase, override_settings

from store import views as store_views

BASE_DIR = Path(__file__).resolve().parent.parent
STAGING = {
    'DJANGO_ENV': 'staging', 'DJANGO_DEBUG': '0', 'DJANGO_SECRET_KEY': 'x' * 64,
    'DJANGO_ALLOWED_HOSTS': 'staging.example.com',
    'DJANGO_CSRF_TRUSTED_ORIGINS': 'https://staging.example.com',
    'DB_ENGINE': 'postgresql', 'PGDATABASE': 'mp_staging', 'PGUSER': 'mpint02_web',
    'PGPASSWORD': 'p' * 40, 'PGHOST': 'db.internal',
    'DJANGO_EMAIL_BACKEND': 'django.core.mail.backends.locmem.EmailBackend',
}
PROBE = ('import json; from django.conf import settings as s; print(json.dumps({'
         '"media": str(s.MEDIA_ROOT), "from": s.DEFAULT_FROM_EMAIL, "user": s.EMAIL_HOST_USER, '
         '"tls": s.EMAIL_USE_TLS, "finance_db": s.STORE_FINANCE_DATABASE}))')


def load(extra):
    env = {k: v for k, v in os.environ.items() if not k.startswith(('DJANGO_', 'PG', 'STRIPE_', 'STORE_'))}
    env.update(STAGING, DJANGO_SETTINGS_MODULE='config.settings', **extra)
    code = 'import django; django.setup(); ' + PROBE
    return subprocess.run([sys.executable, '-c', code], cwd=BASE_DIR, env=env,
                          capture_output=True, text=True)


class StagingSettingsTests(SimpleTestCase):
    def test_media_smtp_and_sender_are_configurable(self):
        result = load({
            'MEDIA_ROOT': '/var/data/media',
            'DJANGO_EMAIL_BACKEND': 'django.core.mail.backends.smtp.EmailBackend',
            'DJANGO_EMAIL_HOST_USER': 'resend', 'DJANGO_EMAIL_HOST_PASSWORD': 'secret',
            'DJANGO_EMAIL_USE_TLS': '1', 'DJANGO_DEFAULT_FROM_EMAIL': 'avisos@example.com',
        })
        self.assertEqual(result.returncode, 0, result.stderr)
        values = json.loads(result.stdout)
        self.assertEqual(values['media'], '/var/data/media')
        self.assertEqual((values['from'], values['user'], values['tls']),
                         ('avisos@example.com', 'resend', True))

    def test_smtp_in_staging_rejects_undeliverable_sender(self):
        result = load({'DJANGO_EMAIL_BACKEND': 'django.core.mail.backends.smtp.EmailBackend'})
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('DJANGO_DEFAULT_FROM_EMAIL', result.stderr)

    def test_tls_and_ssl_are_exclusive(self):
        result = load({'DJANGO_EMAIL_USE_TLS': '1', 'DJANGO_EMAIL_USE_SSL': '1'})
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('excluyentes', result.stderr)

    def test_stripe_test_in_staging_requires_declared_finance_database(self):
        missing = load({'STRIPE_TEST_ADAPTER_ENABLED': '1'})
        self.assertNotEqual(missing.returncode, 0)
        self.assertIn('STORE_FINANCE_DATABASE', missing.stderr)
        declared = load({'STRIPE_TEST_ADAPTER_ENABLED': '1', 'STORE_FINANCE_DATABASE': 'mp_staging'})
        self.assertEqual(declared.returncode, 0, declared.stderr)
        self.assertEqual(json.loads(declared.stdout)['finance_db'], 'mp_staging')


def product(environment='test'):
    return SimpleNamespace(stripe_environment=environment, stripe_product_id='prod_1',
                           stripe_price_id='price_1', sellable_file_version_id=1)


class StoreStagingReadinessTests(SimpleTestCase):
    @override_settings(DJANGO_ENV='staging', STRIPE_TEST_ADAPTER_ENABLED=True)
    def test_staging_sells_only_stripe_test_products(self):
        self.assertTrue(store_views._ready(product('test')))
        self.assertFalse(store_views._ready(product('live')))

    @override_settings(DJANGO_ENV='staging', STRIPE_TEST_ADAPTER_ENABLED=False)
    def test_staging_without_adapter_is_not_ready(self):
        self.assertFalse(store_views._ready(product('test')))


class FinanceWorkerGuardTests(SimpleTestCase):
    @override_settings(DJANGO_ENV='staging', STRIPE_TEST_ADAPTER_ENABLED=True,
                       STORE_FINANCE_DATABASE='mp_staging')
    def test_worker_refuses_a_database_other_than_the_declared_one(self):
        with patch.dict(os.environ, {'PGDATABASE': 'otra_base'}):
            with self.assertRaisesMessage(CommandError, 'integración TEST aislada'):
                call_command('process_test_payments', '--once')
