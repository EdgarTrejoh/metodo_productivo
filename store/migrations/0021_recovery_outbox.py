"""Aditiva: cabecera e ítems durables para recuperación consolidada."""

import django.db.models.deletion
from django.db import migrations, models


def block_nonempty_reverse(apps, schema_editor):
    with schema_editor.connection.cursor() as cursor:
        cursor.execute("""SELECT EXISTS(SELECT 1 FROM store_deliveryrecoveryitem)
            OR EXISTS(SELECT 1 FROM store_deliveryrecoveryrequest
                WHERE delivery_state <> 'none' OR send_attempts > 0)""")
        if cursor.fetchone()[0]:
            raise RuntimeError('BL-01C: no se puede descartar evidencia de recuperación')


class Migration(migrations.Migration):
    dependencies = [('store', '0020_checkout_delivery_identity')]

    operations = [
        migrations.CreateModel(
            name='DeliveryRecoveryItem',
            fields=[
                ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False,
                                           verbose_name='ID')),
                ('generation', models.PositiveIntegerField()),
            ],
        ),
        migrations.AddField(
            model_name='deliveryrecoveryrequest', name='claim_key',
            field=models.UUIDField(blank=True, editable=False, null=True),
        ),
        migrations.AddField(
            model_name='deliveryrecoveryrequest', name='delivery_state',
            field=models.CharField(choices=[
                ('none', 'Sin aviso'), ('pending', 'Pendiente de envío'),
                ('sending', 'En envío'), ('sent', 'Enviado'),
                ('superseded', 'Sustituido o no elegible'),
            ], default='none', max_length=12),
        ),
        migrations.AddField(
            model_name='deliveryrecoveryrequest', name='last_attempt_at',
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddField(
            model_name='deliveryrecoveryrequest', name='last_result_code',
            field=models.CharField(blank=True, max_length=40),
        ),
        migrations.AddField(
            model_name='deliveryrecoveryrequest', name='send_attempts',
            field=models.PositiveSmallIntegerField(default=0),
        ),
        migrations.AddField(
            model_name='deliveryrecoveryrequest', name='sent_at',
            field=models.DateTimeField(blank=True, null=True),
        ),
        migrations.AddIndex(
            model_name='deliveryrecoveryrequest',
            index=models.Index(fields=['delivery_state', 'last_attempt_at'],
                               name='store_recovery_outbox_idx'),
        ),
        migrations.AddField(
            model_name='deliveryrecoveryitem', name='access',
            field=models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,
                                    related_name='recovery_items', to='store.deliveryaccess'),
        ),
        migrations.AddField(
            model_name='deliveryrecoveryitem', name='request',
            field=models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,
                                    related_name='items', to='store.deliveryrecoveryrequest'),
        ),
        migrations.AddConstraint(
            model_name='deliveryrecoveryitem',
            constraint=models.UniqueConstraint(fields=('request', 'access'),
                                               name='store_recovery_one_item_per_access'),
        ),
        # En reversa se ejecuta primero; impide perder lotes ya preparados.
        migrations.RunPython(migrations.RunPython.noop, block_nonempty_reverse),
    ]
