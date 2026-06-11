from django.db import migrations
from django.db.models import F, Q


def sync_delivery_cost(apps, schema_editor):
    SaleInvoice = apps.get_model('sales', 'SaleInvoice')
    SaleInvoice.objects.filter(
        Q(delivery_cost=0) | Q(delivery_cost__isnull=True),
        delivery_fee__gt=0,
    ).update(delivery_cost=F('delivery_fee'))


def noop_reverse(apps, schema_editor):
    pass


class Migration(migrations.Migration):

    dependencies = [
        ('sales', '0002_saleinvoice_money_account'),
    ]

    operations = [
        migrations.RunPython(sync_delivery_cost, noop_reverse),
    ]
