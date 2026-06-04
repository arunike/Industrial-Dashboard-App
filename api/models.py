from django.db import models


class Facility(models.Model):
    class Status(models.TextChoices):
        OPERATIONAL = "operational", "Operational"
        WARNING = "warning", "Warning"
        CRITICAL = "critical", "Critical"
        OFFLINE = "offline", "Offline"

    name = models.CharField(max_length=160)
    code = models.CharField(max_length=40, unique=True)
    location = models.CharField(max_length=160)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.OPERATIONAL,
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["name"]
        indexes = [
            models.Index(fields=["code"]),
            models.Index(fields=["status"]),
        ]

    def __str__(self) -> str:
        return f"{self.code} - {self.name}"


class Asset(models.Model):
    class AssetType(models.TextChoices):
        PRODUCTION_LINE = "production_line", "Production Line"
        ROBOT = "robot", "Robot"
        UTILITY = "utility", "Utility"
        STORAGE = "storage", "Storage"
        QUALITY = "quality", "Quality"
        ENVIRONMENTAL_SENSOR = "environmental_sensor", "Environmental Sensor"

    class Status(models.TextChoices):
        RUNNING = "running", "Running"
        IDLE = "idle", "Idle"
        MAINTENANCE = "maintenance", "Maintenance"
        FAULT = "fault", "Fault"
        OFFLINE = "offline", "Offline"

    facility = models.ForeignKey(
        Facility,
        related_name="assets",
        on_delete=models.CASCADE,
    )
    name = models.CharField(max_length=160)
    asset_type = models.CharField(max_length=32, choices=AssetType.choices)
    status = models.CharField(max_length=24, choices=Status.choices, default=Status.RUNNING)
    manufacturer = models.CharField(max_length=120, blank=True)
    installed_at = models.DateField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["facility__name", "name"]
        indexes = [
            models.Index(fields=["facility", "asset_type"]),
            models.Index(fields=["facility", "status"]),
        ]
        constraints = [
            models.UniqueConstraint(
                fields=["facility", "name"],
                name="unique_asset_name_per_facility",
            )
        ]

    def __str__(self) -> str:
        return f"{self.facility.code} / {self.name}"


class SensorReading(models.Model):
    facility = models.ForeignKey(
        Facility,
        related_name="sensor_readings",
        on_delete=models.CASCADE,
    )
    asset = models.ForeignKey(
        Asset,
        related_name="sensor_readings",
        on_delete=models.CASCADE,
    )
    metric_name = models.CharField(max_length=80)
    value = models.FloatField()
    unit = models.CharField(max_length=32)
    timestamp = models.DateTimeField()
    quality = models.CharField(max_length=20, default="good")

    class Meta:
        ordering = ["-timestamp"]
        indexes = [
            models.Index(fields=["timestamp"]),
            models.Index(fields=["facility", "timestamp"]),
            models.Index(fields=["asset", "timestamp"]),
            models.Index(fields=["metric_name", "timestamp"]),
            models.Index(fields=["facility", "asset", "metric_name", "timestamp"]),
        ]

    def __str__(self) -> str:
        return f"{self.metric_name}={self.value} {self.unit} at {self.timestamp.isoformat()}"
