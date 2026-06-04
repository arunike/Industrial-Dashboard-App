from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [
        ("api", "0001_initial"),
    ]

    operations = [
        migrations.AlterField(
            model_name="asset",
            name="asset_type",
            field=models.CharField(
                choices=[
                    ("production_line", "Production Line"),
                    ("robot", "Robot"),
                    ("utility", "Utility"),
                    ("storage", "Storage"),
                    ("quality", "Quality"),
                    ("environmental_sensor", "Environmental Sensor"),
                ],
                max_length=32,
            ),
        ),
    ]
