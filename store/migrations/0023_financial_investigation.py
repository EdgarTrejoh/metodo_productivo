"""BL-02A.4: operational investigation, restricted resolution and late-event evidence.

All historical verification rows remain immutable. Reverse is refused once an
investigation exists; a multi-migration rollback must be planned separately.
"""

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models
from django.db.models import Q

from store.migrations import _financial_0023_sql


class Migration(migrations.Migration):
    dependencies = [
        ('store', '0022_async_capture_evidence'),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name='FinancialInvestigation',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False,
                                           verbose_name='ID')),
                ('request_key', models.UUIDField(unique=True)),
                ('kind', models.CharField(max_length=16, choices=[
                    ('investigate', 'Investigar'), ('hold', 'Reservar'),
                    ('resolution', 'Resolución financiera'),
                    ('incident', 'Incidencia posterior')])),
                ('state', models.CharField(max_length=12, default='requested', choices=[
                    ('requested', 'Solicitada'), ('claimed', 'En investigación'),
                    ('pending', 'Evidencia pendiente'), ('review', 'Revisión necesaria'),
                    ('completed', 'Concluida')])),
                ('reason_code', models.CharField(max_length=80)),
                ('result_code', models.CharField(max_length=80, blank=True)),
                ('hold_active', models.BooleanField(default=False)),
                ('requested_at', models.DateTimeField(auto_now_add=True)),
                ('claimed_at', models.DateTimeField(null=True, blank=True)),
                ('lease_until', models.DateTimeField(null=True, blank=True)),
                ('finished_at', models.DateTimeField(null=True, blank=True)),
                ('retry_count', models.PositiveIntegerField(default=0)),
            ],
            options={'permissions': [
                ('request_financial_investigation', 'Puede solicitar una investigación financiera'),
                ('reserve_financial_operation', 'Puede reservar una operación financiera')]},
        ),
        migrations.RemoveConstraint('paymentproviderevent', 'store_provider_event_state'),
        migrations.AlterField('paymentproviderevent', 'state', models.CharField(
            max_length=24, default='verified', choices=[
                ('verified', 'Firma verificada'),
                ('pending_reconciliation', 'Pendiente de conciliación'),
                ('contradiction', 'Contradicción'), ('applied', 'Aplicado por incremento posterior'),
                ('corroborated', 'Corroboración posterior')],
        )),
        migrations.AddConstraint('paymentproviderevent', models.CheckConstraint(
            condition=Q(state__in=['verified', 'pending_reconciliation', 'contradiction',
                                   'applied', 'corroborated']), name='store_provider_event_state')),
        migrations.AddField('financialinvestigation', 'order', models.ForeignKey(
            to='store.order', null=True, blank=True, on_delete=django.db.models.deletion.PROTECT,
            related_name='financial_investigations')),
        migrations.AddField('financialinvestigation', 'original_verification', models.ForeignKey(
            to='store.financialverification', null=True, blank=True,
            on_delete=django.db.models.deletion.PROTECT, related_name='investigated_as_original')),
        migrations.AddField('financialinvestigation', 'provider_event', models.ForeignKey(
            to='store.paymentproviderevent', null=True, blank=True,
            on_delete=django.db.models.deletion.PROTECT, related_name='investigations')),
        migrations.AddField('financialinvestigation', 'requested_by', models.ForeignKey(
            to=settings.AUTH_USER_MODEL, null=True, blank=True,
            on_delete=django.db.models.deletion.PROTECT, related_name='financial_investigations')),
        migrations.AddField('financialinvestigation', 'result_verification', models.ForeignKey(
            to='store.financialverification', null=True, blank=True,
            on_delete=django.db.models.deletion.PROTECT, related_name='investigated_as_result')),
        migrations.AddIndex('financialinvestigation', models.Index(
            fields=['state', 'requested_at'], name='store_fin_inv_queue_idx')),
        migrations.AddConstraint('financialinvestigation', models.CheckConstraint(
            condition=(Q(kind='hold', order__isnull=False, provider_event__isnull=True) |
                       Q(kind='resolution', order__isnull=False, provider_event__isnull=True,
                         original_verification__isnull=False, result_verification__isnull=False) |
                       (Q(kind='investigate') &
                        ((Q(order__isnull=False) & Q(provider_event__isnull=True)) |
                         (Q(order__isnull=True) & Q(provider_event__isnull=False)))) |
                       Q(kind='incident', order__isnull=False)),
            name='store_fin_investigation_target')),
        migrations.AddConstraint('financialinvestigation', models.UniqueConstraint(
            fields=['order'], condition=Q(kind='hold', hold_active=True),
            name='store_fin_one_active_hold')),
        migrations.AddConstraint('financialinvestigation', models.UniqueConstraint(
            fields=['order', 'reason_code'],
            condition=Q(kind='investigate', order__isnull=False,
                        state__in=['requested', 'claimed', 'pending']),
            name='store_fin_one_open_order_investigation')),
        migrations.AddConstraint('financialinvestigation', models.UniqueConstraint(
            fields=['provider_event', 'reason_code'],
            condition=Q(kind='investigate', provider_event__isnull=False,
                        state__in=['requested', 'claimed', 'pending']),
            name='store_fin_one_open_event_investigation')),
        migrations.CreateModel(
            name='FinancialInvestigationObservation',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True,
                                           serialize=False, verbose_name='ID')),
                ('attempt_number', models.PositiveIntegerField()),
                ('state', models.CharField(max_length=12, choices=[
                    ('requested', 'Solicitada'), ('claimed', 'En investigación'),
                    ('pending', 'Evidencia pendiente'), ('review', 'Revisión necesaria'),
                    ('completed', 'Concluida')])),
                ('result_code', models.CharField(max_length=80)),
                ('observed_at', models.DateTimeField()),
                ('investigation', models.ForeignKey(to='store.financialinvestigation',
                    on_delete=django.db.models.deletion.PROTECT,
                    related_name='observations')),
                ('verification', models.ForeignKey(to='store.financialverification',
                    null=True, blank=True, on_delete=django.db.models.deletion.PROTECT,
                    related_name='investigation_observations')),
            ],
        ),
        migrations.AddConstraint('financialinvestigationobservation',
            models.UniqueConstraint(fields=['investigation', 'attempt_number'],
                                    name='store_fin_one_observation_attempt')),
        migrations.RunPython(_financial_0023_sql.install, _financial_0023_sql.uninstall),
    ]
