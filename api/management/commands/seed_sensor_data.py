import math
import random
from datetime import timedelta

from django.core.management.base import BaseCommand
from django.utils import timezone

from api.models import Asset, Facility, SensorReading


class Command(BaseCommand):
    help = "Create facilities, assets, and synthetic timestamped sensor readings."

    def add_arguments(self, parser):
        parser.add_argument("--hours", type=int, default=8, help="Hours of historical readings to generate.")
        parser.add_argument("--interval", type=int, default=5, help="Minutes between readings.")
        parser.add_argument("--clear", action="store_true", help="Delete existing dashboard data before seeding.")

    def handle(self, *args, **options):
        if options["clear"]:
            SensorReading.objects.all().delete()
            Asset.objects.all().delete()
            Facility.objects.all().delete()

        facilities = self.create_facilities()
        assets = self.create_assets(facilities)
        created = self.create_readings(assets, options["hours"], options["interval"])

        self.stdout.write(
            self.style.SUCCESS(
                f"Seeded {len(facilities)} facilities, {len(assets)} assets, and {created} sensor readings."
            )
        )

    def create_facilities(self):
        specs = [
            ("North Assembly Plant", "NAP-01", "Detroit, MI", Facility.Status.OPERATIONAL),
            ("West Packaging Plant", "WPP-02", "Reno, NV", Facility.Status.WARNING),
        ]
        facilities = []
        for name, code, location, status in specs:
            facility, _ = Facility.objects.update_or_create(
                code=code,
                defaults={"name": name, "location": location, "status": status},
            )
            facilities.append(facility)
        return facilities

    def create_assets(self, facilities):
        specs = {
            "NAP-01": [
                ("Press Line 1", Asset.AssetType.PRODUCTION_LINE, Asset.Status.RUNNING, "Kawata Systems"),
                ("CNC Robot Cell", Asset.AssetType.ROBOT, Asset.Status.RUNNING, "Fanuc"),
                ("Compressor A", Asset.AssetType.UTILITY, Asset.Status.RUNNING, "Atlas Copco"),
                ("QA Vision Gate", Asset.AssetType.QUALITY, Asset.Status.IDLE, "Cognex"),
            ],
            "WPP-02": [
                ("Packaging Line 3", Asset.AssetType.PRODUCTION_LINE, Asset.Status.RUNNING, "Bosch"),
                ("Palletizer", Asset.AssetType.ROBOT, Asset.Status.MAINTENANCE, "ABB"),
                ("Cold Storage", Asset.AssetType.STORAGE, Asset.Status.RUNNING, "Trane"),
            ],
        }
        assets = []
        by_code = {facility.code: facility for facility in facilities}
        for facility_code, asset_specs in specs.items():
            for name, asset_type, status, manufacturer in asset_specs:
                asset, _ = Asset.objects.update_or_create(
                    facility=by_code[facility_code],
                    name=name,
                    defaults={
                        "asset_type": asset_type,
                        "status": status,
                        "manufacturer": manufacturer,
                    },
                )
                assets.append(asset)
        return assets

    def create_readings(self, assets, hours, interval):
        start = timezone.now() - timedelta(hours=hours)
        steps = int((hours * 60) / interval) + 1
        metric_specs = [
            ("power_consumption", "kW", 32, 14),
            ("output_rate", "units/hr", 90, 38),
            ("temperature", "C", 64, 8),
            ("uptime", "%", 96, 2),
        ]
        readings = []
        random.seed(42)

        for step in range(steps):
            timestamp = start + timedelta(minutes=step * interval)
            wave = math.sin(step / 7)
            for asset in assets:
                for metric_name, unit, base, variance in metric_specs:
                    if metric_name == "output_rate" and asset.asset_type not in (
                        Asset.AssetType.PRODUCTION_LINE,
                        Asset.AssetType.ROBOT,
                    ):
                        continue
                    if metric_name == "uptime" and asset.status == Asset.Status.MAINTENANCE:
                        value = 82 + random.random() * 5
                    else:
                        value = base + (variance * wave) + random.uniform(-variance / 3, variance / 3)
                    if metric_name == "temperature":
                        value += 6 if asset.asset_type == Asset.AssetType.UTILITY else 0
                    readings.append(
                        SensorReading(
                            facility=asset.facility,
                            asset=asset,
                            metric_name=metric_name,
                            value=round(max(value, 0), 2),
                            unit=unit,
                            timestamp=timestamp,
                            quality="good",
                        )
                    )

        SensorReading.objects.bulk_create(readings, batch_size=1000)
        return len(readings)
