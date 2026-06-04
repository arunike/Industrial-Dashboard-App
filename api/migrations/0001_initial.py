import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):
    initial = True

    dependencies = []

    operations = [
        migrations.CreateModel(
            name="Facility",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=160)),
                ("code", models.CharField(max_length=40, unique=True)),
                ("location", models.CharField(max_length=160)),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("operational", "Operational"),
                            ("warning", "Warning"),
                            ("critical", "Critical"),
                            ("offline", "Offline"),
                        ],
                        default="operational",
                        max_length=20,
                    ),
                ),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={
                "ordering": ["name"],
            },
        ),
        migrations.CreateModel(
            name="Asset",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("name", models.CharField(max_length=160)),
                (
                    "asset_type",
                    models.CharField(
                        choices=[
                            ("production_line", "Production Line"),
                            ("robot", "Robot"),
                            ("utility", "Utility"),
                            ("storage", "Storage"),
                            ("quality", "Quality"),
                        ],
                        max_length=32,
                    ),
                ),
                (
                    "status",
                    models.CharField(
                        choices=[
                            ("running", "Running"),
                            ("idle", "Idle"),
                            ("maintenance", "Maintenance"),
                            ("fault", "Fault"),
                            ("offline", "Offline"),
                        ],
                        default="running",
                        max_length=24,
                    ),
                ),
                ("manufacturer", models.CharField(blank=True, max_length=120)),
                ("installed_at", models.DateField(blank=True, null=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
                (
                    "facility",
                    models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="assets", to="api.facility"),
                ),
            ],
            options={
                "ordering": ["facility__name", "name"],
            },
        ),
        migrations.CreateModel(
            name="SensorReading",
            fields=[
                ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                ("metric_name", models.CharField(max_length=80)),
                ("value", models.FloatField()),
                ("unit", models.CharField(max_length=32)),
                ("timestamp", models.DateTimeField()),
                ("quality", models.CharField(default="good", max_length=20)),
                (
                    "asset",
                    models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="sensor_readings", to="api.asset"),
                ),
                (
                    "facility",
                    models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="sensor_readings", to="api.facility"),
                ),
            ],
            options={
                "ordering": ["-timestamp"],
            },
        ),
        migrations.AddIndex(model_name="facility", index=models.Index(fields=["code"], name="api_facilit_code_0255f6_idx")),
        migrations.AddIndex(model_name="facility", index=models.Index(fields=["status"], name="api_facilit_status_9da79d_idx")),
        migrations.AddIndex(model_name="asset", index=models.Index(fields=["facility", "asset_type"], name="api_asset_facilit_c8bc0c_idx")),
        migrations.AddIndex(model_name="asset", index=models.Index(fields=["facility", "status"], name="api_asset_facilit_7070df_idx")),
        migrations.AddConstraint(
            model_name="asset",
            constraint=models.UniqueConstraint(fields=("facility", "name"), name="unique_asset_name_per_facility"),
        ),
        migrations.AddIndex(model_name="sensorreading", index=models.Index(fields=["timestamp"], name="api_sensorr_timesta_6c70cc_idx")),
        migrations.AddIndex(model_name="sensorreading", index=models.Index(fields=["facility", "timestamp"], name="api_sensorr_facilit_f900d0_idx")),
        migrations.AddIndex(model_name="sensorreading", index=models.Index(fields=["asset", "timestamp"], name="api_sensorr_asset_i_e3e3f9_idx")),
        migrations.AddIndex(model_name="sensorreading", index=models.Index(fields=["metric_name", "timestamp"], name="api_sensorr_metric__8614c8_idx")),
        migrations.AddIndex(
            model_name="sensorreading",
            index=models.Index(fields=["facility", "asset", "metric_name", "timestamp"], name="api_sensorr_facilit_47ba49_idx"),
        ),
    ]
