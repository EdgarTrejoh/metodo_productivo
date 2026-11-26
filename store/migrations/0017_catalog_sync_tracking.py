from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('store', '0016_b03d_financial_guards')]

    operations = [
        migrations.AddField(
            model_name='digitalproduct', name='catalog_sync_started_at',
            field=models.DateTimeField(blank=True, editable=False, null=True),
        ),
        migrations.AddField(
            model_name='digitalproduct', name='catalog_sync_name_snapshot',
            field=models.CharField(blank=True, editable=False, max_length=180),
        ),
    ]
