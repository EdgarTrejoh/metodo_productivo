"""Contrato reversible y búsqueda de la referencia comercial de compra."""

import tempfile
import uuid
from pathlib import Path

from django.contrib.auth import get_user_model
from django.test import SimpleTestCase, TestCase, override_settings
from django.urls import reverse
from django_otp import DEVICE_ID_SESSION_KEY
from django_otp.plugins.otp_totp.models import TOTPDevice

from store.commercial_reference import (format_commercial_reference,
                                        parse_commercial_reference)
from store.order_services import create_order
from store.test_checkout_sessions import checkout_fixture


class CommercialReferenceCodecTests(SimpleTestCase):
    def test_all_128_bits_are_reversible_and_distinct(self):
        identifiers = (uuid.UUID(int=0), uuid.UUID(int=1),
                       uuid.UUID(int=(1 << 128) - 1), uuid.uuid4(), uuid.uuid4())
        references = [format_commercial_reference(identifier) for identifier in identifiers]
        self.assertEqual(len(set(references)), len(identifiers))
        for identifier, reference in zip(identifiers, references):
            with self.subTest(identifier=identifier):
                self.assertEqual(parse_commercial_reference(reference), identifier)
                self.assertEqual(len(reference), 33)  # MP- + 26 dígitos y cuatro separadores.

    def test_noncanonical_characters_length_grouping_and_range_are_rejected(self):
        canonical = format_commercial_reference(uuid.UUID(int=1))
        invalid = (canonical.lower(), canonical + '0', canonical[:-1],
                   canonical.replace('-', '', 1), canonical.replace('0', 'O', 1),
                   canonical.replace('0', 'I', 1), canonical.replace('0', 'L', 1),
                   canonical.replace('0', 'U', 1), 'MP-8' + canonical[4:],
                   ' ' + canonical, canonical + ' ', '')
        for reference in invalid:
            with self.subTest(reference=reference), self.assertRaises(ValueError):
                parse_commercial_reference(reference)
        with self.assertRaises(TypeError):
            format_commercial_reference('00000000-0000-0000-0000-000000000001')


class CommercialReferenceAdminTests(TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        storage = override_settings(PRIVATE_PRODUCT_ROOT=Path(temporary.name))
        storage.enable()
        self.addCleanup(storage.disable)
        product, _, self.order, _, _ = checkout_fixture(
            temporary.name, f'reference-{uuid.uuid4().hex}')
        self.other = create_order(product_id=product.pk, creation_key=uuid.uuid4(),
                                  environment='test')
        user = get_user_model().objects.create_superuser(
            username='reference-admin', email='admin@example.invalid', password='test-only')
        self.client.force_login(user)
        device = TOTPDevice.objects.create(user=user, name='test', confirmed=True)
        session = self.client.session
        session[DEVICE_ID_SESSION_KEY] = device.persistent_id
        session.save()

    def test_admin_finds_historical_order_by_commercial_reference_or_uuid(self):
        url = reverse('otpadmin:store_order_changelist')
        reference = format_commercial_reference(self.order.public_id)
        for query in (reference, str(self.order.public_id)):
            with self.subTest(query=query):
                response = self.client.get(url, {'q': query})
                self.assertEqual(response.status_code, 200)
                self.assertEqual([order.pk for order in response.context['cl'].result_list],
                                 [self.order.pk])
                self.assertContains(response, reference)
        self.assertNotEqual(self.order.public_id, self.other.public_id)
