"""BL-04A: presentación y permisos administrativos sin escrituras financieras."""

import uuid

from django.contrib.auth import get_user_model
from django.contrib.auth.models import Permission
from django.test import RequestFactory, SimpleTestCase, TestCase
from django.urls import reverse
from django_otp import DEVICE_ID_SESSION_KEY
from django_otp.plugins.otp_totp.models import TOTPDevice

from config.urls import site
from store.admin import OrderAdmin
from store.admin_display import monetary_amount, recorded_environment
from store.models import Order
from store.order_services import create_order
from store.test_checkout_sessions import checkout_fixture


class AdministrativeFormatTests(SimpleTestCase):
    def test_decimal_precision_and_unknown_currency(self):
        self.assertEqual(monetary_amount(2000, 'MXN'), '$20.00 MXN')
        self.assertEqual(monetary_amount(2000, 'JPY'), '$2,000 JPY')
        self.assertEqual(monetary_amount(2000, 'KWD'), '$2.000 KWD')
        self.assertIn('precisión no configurada', monetary_amount(2000, 'ZZZ'))
        self.assertEqual(monetary_amount(None, 'MXN'), 'Sin evidencia')
        self.assertEqual([recorded_environment(value) for value in ('test', 'live', '')],
                         ['TEST', 'LIVE', 'Sin evidencia'])
        self.assertEqual(OrderAdmin.contract_amount.admin_order_field, 'amount_minor')
        admin_view = site._registry[Order]
        self.assertEqual(admin_view.persistent_environment(Order(environment='live')), 'LIVE')
        self.assertEqual(admin_view.persistent_environment(Order(environment='test')), 'TEST')


class AdministrativeGroupingTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_superuser(
            username='bl04a-admin', email='admin@example.invalid', password='test-only')
        self.factory = RequestFactory()

    def test_existing_store_models_are_grouped_without_changing_urls(self):
        request = self.factory.get('/backoffice/')
        request.user = self.user
        groups = [app for app in site.get_app_list(request) if app['app_label'] == 'store']
        self.assertEqual([app['name'] for app in groups], [
            'Catálogo digital', 'Operaciones comerciales',
            'Seguimiento financiero', 'Entrega y recuperación'])
        self.assertEqual(sum(len(app['models']) for app in groups), 13)
        self.assertEqual(len({model['object_name'] for app in groups
                              for model in app['models']}), 13)
        self.assertEqual(len(site.get_app_list(request, 'store')), 1)
        self.assertEqual(reverse('otpadmin:store_order_changelist'),
                         '/backoffice/store/order/')

    def test_user_with_only_order_view_sees_no_other_store_models(self):
        user = get_user_model().objects.create_user(
            username='bl04a-viewer', password='test-only', is_staff=True)
        user.user_permissions.add(Permission.objects.get(
            content_type__app_label='store', codename='view_order'))
        request = self.factory.get('/backoffice/')
        request.user = user
        groups = [app for app in site.get_app_list(request) if app['app_label'] == 'store']
        self.assertEqual([app['name'] for app in groups], ['Operaciones comerciales'])
        self.assertEqual([model['object_name'] for model in groups[0]['models']], ['Order'])
        self.assertFalse(site._registry[Order].has_change_permission(request))

    def test_otp_index_and_all_existing_store_lists_remain_accessible(self):
        self.client.force_login(self.user)
        device = TOTPDevice.objects.create(user=self.user, name='all-lists', confirmed=True)
        session = self.client.session
        session[DEVICE_ID_SESSION_KEY] = device.persistent_id
        session.save()
        index = self.client.get(reverse('otpadmin:index'))
        self.assertEqual(index.status_code, 200)
        for title, _ in site.store_groups:
            self.assertContains(index, title)
        for model in site._registry:
            if model._meta.app_label == 'store':
                with self.subTest(model=model.__name__):
                    url = reverse(f'otpadmin:store_{model._meta.model_name}_changelist')
                    self.assertEqual(self.client.get(url).status_code, 200)

    def test_otp_admin_renders_money_environment_and_preserves_order(self):
        import tempfile
        from pathlib import Path
        from django.test import override_settings
        with tempfile.TemporaryDirectory() as directory, override_settings(
                PRIVATE_PRODUCT_ROOT=Path(directory)):
            product, _, order, _, _ = checkout_fixture(directory, f'bl04a-{uuid.uuid4().hex}')
            original = (order.amount_minor, order.currency, order.environment)
            product.price = '20.00'
            product.save()
            cheaper = create_order(product_id=product.pk, creation_key=uuid.uuid4(),
                                   environment='test')
            self.client.force_login(self.user)
            device = TOTPDevice.objects.create(user=self.user, name='test', confirmed=True)
            session = self.client.session
            session[DEVICE_ID_SESSION_KEY] = device.persistent_id
            session.save()
            response = self.client.get(reverse('otpadmin:store_order_changelist'))
            self.assertEqual(response.status_code, 200)
            self.assertContains(response, monetary_amount(order.amount_minor, order.currency))
            self.assertContains(response, 'TEST')
            self.assertContains(response, '$20.00 MXN')
            ordered = self.client.get(reverse('otpadmin:store_order_changelist'), {'o': '5'})
            self.assertEqual([item.pk for item in ordered.context['cl'].result_list],
                             [cheaper.pk, order.pk])
            detail = self.client.get(reverse('otpadmin:store_order_change', args=[order.pk]))
            self.assertEqual(detail.status_code, 200)
            self.assertContains(detail, str(order.amount_minor))
            order.refresh_from_db()
            self.assertEqual((order.amount_minor, order.currency, order.environment), original)
