from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [('store', '0018_browser_delivery')]

    operations = [migrations.AddField(
        model_name='productfileversion', name='download_name',
        field=models.CharField(blank=True, max_length=180),
    )]
