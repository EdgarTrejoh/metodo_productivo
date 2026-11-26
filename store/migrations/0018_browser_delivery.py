import uuid

import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('store', '0017_catalog_sync_tracking')]

    operations = [
        migrations.CreateModel(name='DeliveryRecoveryRequest', fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('email_sha256', models.CharField(max_length=64)),
            ('source_sha256', models.CharField(max_length=64)),
            ('accepted', models.BooleanField(default=False)),
            ('created_at', models.DateTimeField(auto_now_add=True)),
        ], options={'indexes': [models.Index(fields=['email_sha256', 'created_at'], name='store_deliv_email_s_1c8c09_idx'),
                               models.Index(fields=['source_sha256', 'created_at'], name='store_deliv_source__b1015a_idx')]}),
        migrations.CreateModel(name='DeliveryAccess', fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('public_id', models.UUIDField(default=uuid.uuid4, editable=False, unique=True)),
            ('email', models.EmailField(max_length=254)),
            ('token_generation', models.PositiveIntegerField(default=1)),
            ('emailed_generation', models.PositiveIntegerField(default=0)),
            ('created_at', models.DateTimeField(auto_now_add=True)),
            ('last_emailed_at', models.DateTimeField(blank=True, null=True)),
            ('entitlement', models.OneToOneField(on_delete=django.db.models.deletion.PROTECT,
                related_name='browser_access', to='store.deliveryentitlement')),
        ]),
        migrations.CreateModel(name='DeliveryDownloadAttempt', fields=[
            ('id', models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name='ID')),
            ('state', models.CharField(choices=[('reserved', 'Reserva activa'), ('completed', 'Descarga completada'),
                                        ('interrupted', 'Descarga interrumpida')], default='reserved', max_length=12)),
            ('started_at', models.DateTimeField(auto_now_add=True)),
            ('finished_at', models.DateTimeField(blank=True, null=True)),
            ('access', models.ForeignKey(on_delete=django.db.models.deletion.PROTECT,
                related_name='download_attempts', to='store.deliveryaccess')),
        ]),
    ]
