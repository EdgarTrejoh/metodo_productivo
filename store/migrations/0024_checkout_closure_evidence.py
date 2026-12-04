"""Typed negative provider evidence and restricted unpaid closure (BL-02B.2)."""

import django.db.models.deletion
from django.db import migrations, models
from django.db.models import Q

from store.migrations import _financial_0024_sql


class Migration(migrations.Migration):
    dependencies = [('store', '0023_financial_investigation')]

    operations = [
        migrations.CreateModel(
            name='CheckoutClosureEvidence',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True,
                                           serialize=False, verbose_name='ID')),
                ('source_key', models.UUIDField(unique=True)),
                ('provider_account_id', models.CharField(max_length=100)),
                ('environment', models.CharField(max_length=4)),
                ('session_id', models.CharField(max_length=255)),
                ('session_status', models.CharField(max_length=20)),
                ('session_payment_status', models.CharField(max_length=20)),
                ('pi_presence', models.CharField(max_length=12, choices=[
                    ('absent', 'Explicitly absent'), ('canceled', 'Canceled PaymentIntent'),
                    ('unknown', 'Unknown'), ('incomplete', 'Incomplete response'),
                    ('error', 'Provider query error')])),
                ('payment_intent_id', models.CharField(max_length=255, blank=True)),
                ('intent_status', models.CharField(max_length=20, blank=True)),
                ('intent_amount_minor', models.PositiveBigIntegerField(null=True, blank=True)),
                ('intent_amount_received', models.PositiveBigIntegerField(null=True, blank=True)),
                ('intent_amount_capturable', models.PositiveBigIntegerField(null=True, blank=True)),
                ('intent_currency', models.CharField(max_length=3, blank=True)),
                ('charge_scan_complete', models.BooleanField(default=False)),
                ('charge_count', models.PositiveIntegerField(null=True, blank=True)),
                ('charge_facts_sha256', models.CharField(max_length=64, blank=True)),
                ('amount_minor', models.PositiveBigIntegerField()),
                ('currency', models.CharField(max_length=3)),
                ('price_id', models.CharField(max_length=100)),
                ('product_id', models.CharField(max_length=100)),
                ('quantity', models.PositiveSmallIntegerField()),
                ('source', models.CharField(max_length=40)),
                ('result', models.CharField(max_length=12, default='observed', choices=[
                    ('observed', 'Observed'), ('closed', 'Closed unpaid'),
                    ('review', 'Requires review')])),
                ('reason_code', models.CharField(max_length=80, blank=True)),
                ('checked_at', models.DateTimeField()),
                ('closed_at', models.DateTimeField(null=True, blank=True)),
                ('order', models.ForeignKey(to='store.order', on_delete=django.db.models.deletion.PROTECT)),
                ('attempt', models.ForeignKey(to='store.paymentattempt', on_delete=django.db.models.deletion.PROTECT)),
                ('checkout_request', models.ForeignKey(to='store.checkoutrequest', on_delete=django.db.models.deletion.PROTECT)),
            ],
            options={'indexes': [models.Index(fields=['order', 'checked_at'],
                                      name='store_close_order_checked_idx')],
                     'constraints': [
                         models.CheckConstraint(condition=Q(environment='test'),
                                                name='store_close_test_only'),
                         models.CheckConstraint(condition=Q(pi_presence__in=[
                             'absent', 'canceled', 'unknown', 'incomplete', 'error']),
                             name='store_close_presence_valid'),
                         models.CheckConstraint(condition=Q(result__in=['observed', 'closed', 'review']),
                                                name='store_close_result_valid'),
                         models.CheckConstraint(condition=Q(amount_minor__gt=0, quantity=1,
                                                            currency='MXN'),
                                                name='store_close_terms_valid'),
                     ]},
        ),
        migrations.RunPython(_financial_0024_sql.install, _financial_0024_sql.uninstall),
    ]
