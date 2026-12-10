"""BL-04B: relaciones exactas y presentación administrativa de eventos."""

import tempfile
import uuid
from pathlib import Path
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from django_otp import DEVICE_ID_SESSION_KEY
from django_otp.plugins.otp_totp.models import TOTPDevice

from config.urls import site
from store.commercial_reference import format_commercial_reference
from store.models import (CheckoutRequest, Order, PaymentAttempt,
                          PaymentProviderEvent)
from store.order_services import prepare_payment_attempt
from store.test_checkout_sessions import checkout_fixture


class AdminTraceabilityTests(TestCase):
    def setUp(self):
        self.temporary = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary.cleanup)
        setting = override_settings(PRIVATE_PRODUCT_ROOT=Path(self.temporary.name))
        setting.enable()
        self.addCleanup(setting.disable)
        _, _, self.order, _, _ = checkout_fixture(
            self.temporary.name, f'admin-trace-{uuid.uuid4().hex}')
        self.attempt = prepare_payment_attempt(order_id=self.order.pk,
            operation_id=uuid.uuid4(), provider_account_id='acct_synthetic',
            request_idempotency_key=uuid.uuid4())
        self.checkout = CheckoutRequest.objects.create(
            attempt=self.attempt, parameters_sha256='0' * 64)

    def login(self, *, limited=False):
        user = get_user_model().objects.create_user(
            username=f'admin-{uuid.uuid4().hex}', password='test-only',
            is_staff=True, is_superuser=not limited)
        if limited:
            user.user_permissions.add(Permission.objects.get(
                content_type__app_label='store', codename='view_order'))
        self.client.force_login(user)
        device = TOTPDevice.objects.create(user=user, name='test', confirmed=True)
        session = self.client.session
        session[DEVICE_ID_SESSION_KEY] = device.persistent_id
        session.save()

    def test_order_groups_snapshot_and_links_only_exact_relations(self):
        other = Order.objects.exclude(pk=self.order.pk).count()
        self.login()
        url = reverse('otpadmin:store_order_change', args=[self.order.pk])
        response = self.client.get(url)
        self.assertEqual(response.status_code, 200)
        for label in ('Identificación', 'Snapshot comercial', 'Importe y ambiente',
                      'Estado y fechas', 'Seguimiento'):
            self.assertContains(response, label)
        self.assertContains(response, self.order.product_name_snapshot)
        self.assertContains(response, str(self.order.public_id))
        self.assertContains(response, reverse('otpadmin:store_paymentattempt_change',
                                               args=[self.attempt.pk]))
        self.assertContains(response, reverse('otpadmin:store_checkoutrequest_change',
                                               args=[self.checkout.pk]))
        attempt = self.client.get(reverse('otpadmin:store_paymentattempt_change',
                                          args=[self.attempt.pk]))
        self.assertContains(attempt, url)
        self.assertEqual(Order.objects.exclude(pk=self.order.pk).count(), other)

    def test_missing_permission_hides_related_link_and_forbids_target(self):
        self.login(limited=True)
        response = self.client.get(reverse('otpadmin:store_order_change',
                                           args=[self.order.pk]))
        self.assertEqual(response.status_code, 200)
        attempt_url = reverse('otpadmin:store_paymentattempt_change',
                              args=[self.attempt.pk])
        self.assertNotContains(response, attempt_url)
        self.assertEqual(self.client.get(attempt_url).status_code, 403)

    def test_store_admin_uses_spanish_labels_and_commercial_references(self):
        self.login()
        reference = format_commercial_reference(self.order.public_id)
        app = self.client.get(reverse('otpadmin:app_list', args=['store']))
        self.assertContains(app, 'Compras')
        self.assertContains(app, 'Intentos de pago')
        order_list = self.client.get(reverse('otpadmin:store_order_changelist'))
        self.assertContains(order_list, 'UUID técnico')
        self.assertContains(order_list, 'Ambiente persistido')
        self.assertContains(order_list, 'Estado')
        self.assertEqual([spec.title for spec in order_list.context['cl'].filter_specs],
                         ['Estado', 'Ambiente persistido', 'Moneda', 'Creado el'])
        attempt_list = self.client.get(reverse('otpadmin:store_paymentattempt_changelist'))
        self.assertContains(attempt_list, f'Compra {reference}')
        self.assertNotContains(attempt_list, f'Order object ({self.order.pk})')
        attempt_detail = self.client.get(reverse('otpadmin:store_paymentattempt_change',
                                                 args=[self.attempt.pk]))
        self.assertContains(attempt_detail, f'Compra {reference}')
        self.assertContains(attempt_detail, 'Número de intento')
        self.assertContains(attempt_detail, 'Cuenta del proveedor')
        self.assertNotContains(attempt_detail, f'Order object ({self.order.pk})')
        checkout_detail = self.client.get(reverse('otpadmin:store_checkoutrequest_change',
                                                  args=[self.checkout.pk]))
        self.assertContains(checkout_detail, f'Intento #{self.attempt.pk}')
        self.assertContains(checkout_detail, 'Estado')
        self.assertEqual(reverse('otpadmin:store_order_changelist'), '/backoffice/store/order/')

    def test_related_columns_and_indirect_references_respect_record_access(self):
        reference = format_commercial_reference(self.order.public_id)
        user = get_user_model().objects.create_user(
            username=f'limited-related-{uuid.uuid4().hex}', password='test-only', is_staff=True)
        user.user_permissions.add(*Permission.objects.filter(
            content_type__app_label='store', codename__in=(
                'view_paymentattempt', 'view_checkoutrequest')))
        self.client.force_login(user)
        device = TOTPDevice.objects.create(user=user, name='related', confirmed=True)
        session = self.client.session
        session[DEVICE_ID_SESSION_KEY] = device.persistent_id
        session.save()
        attempt_url = reverse('otpadmin:store_paymentattempt_changelist')
        attempt_list = self.client.get(attempt_url)
        self.assertContains(attempt_list, 'Detalle restringido por permisos')
        self.assertNotContains(attempt_list, reference)
        checkout_page = self.client.get(reverse('otpadmin:store_checkoutrequest_change',
                                                args=[self.checkout.pk]))
        self.assertContains(checkout_page, f'Intento #{self.attempt.pk}')
        self.assertNotContains(checkout_page, reference)

        self.login()
        order_admin = site._registry[Order]
        with patch.object(order_admin, 'has_view_or_change_permission', return_value=False):
            attempt_list = self.client.get(attempt_url)
            self.assertContains(attempt_list, 'Detalle restringido por permisos')
            self.assertNotContains(attempt_list, reference)
            self.assertNotContains(self.client.get(reverse(
                'otpadmin:store_checkoutrequest_change', args=[self.checkout.pk])), reference)
        with patch.object(order_admin, 'get_queryset', return_value=Order.objects.none()):
            attempt_list = self.client.get(attempt_url)
            self.assertContains(attempt_list, 'Detalle restringido por permisos')
            self.assertNotContains(attempt_list, reference)
            self.assertNotContains(self.client.get(reverse(
                'otpadmin:store_checkoutrequest_change', args=[self.checkout.pk])), reference)

    def test_unsupported_uncorrelated_event_keeps_original_state_and_no_order_link(self):
        event = PaymentProviderEvent.objects.create(
            provider='stripe', provider_account_id='acct_synthetic',
            environment='test', external_event_id=f'evt_{uuid.uuid4().hex}',
            event_type='unsupported.synthetic', external_object_id='obj_synthetic',
            raw_sha256='0' * 64, provider_created_at=timezone.now(),
            verified_at=timezone.now(), state='verified')
        event.state = 'pending_reconciliation'
        event.reason_code = 'unsupported_event'
        event.save(update_fields=['state', 'reason_code'])
        self.login()
        page = self.client.get(reverse('otpadmin:store_paymentproviderevent_change',
                                       args=[event.pk]))
        self.assertContains(page, 'Tipo de evento no soportado')
        self.assertNotContains(page, reverse('otpadmin:store_order_change',
                                              args=[self.order.pk]))
        event.refresh_from_db()
        self.assertEqual((event.state, event.reason_code, event.order_id,
                          event.attempt_id),
                         ('pending_reconciliation', 'unsupported_event', None, None))
