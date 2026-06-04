from datetime import timedelta

from django.test import TestCase
from django.utils import timezone

from api.management.commands.import_openaq_data import Command as ImportOpenAQCommand
from api.models import Asset, Facility, SensorReading
from api.services.openaq import OpenAQImporter


class IndustrialDashboardApiTests(TestCase):
    def setUp(self):
        self.facility = Facility.objects.create(
            name="North Assembly Plant",
            code="NAP-01",
            location="Detroit, MI",
            status=Facility.Status.OPERATIONAL,
        )
        self.other_facility = Facility.objects.create(
            name="West Packaging Plant",
            code="WPP-02",
            location="Reno, NV",
            status=Facility.Status.WARNING,
        )
        self.line = Asset.objects.create(
            facility=self.facility,
            name="Line 1 Press",
            asset_type=Asset.AssetType.PRODUCTION_LINE,
            status=Asset.Status.RUNNING,
        )
        self.compressor = Asset.objects.create(
            facility=self.facility,
            name="Compressor A",
            asset_type=Asset.AssetType.UTILITY,
            status=Asset.Status.RUNNING,
        )
        self.other_asset = Asset.objects.create(
            facility=self.other_facility,
            name="Packaging Cell",
            asset_type=Asset.AssetType.PRODUCTION_LINE,
            status=Asset.Status.IDLE,
        )
        now = timezone.now()
        SensorReading.objects.bulk_create(
            [
                SensorReading(
                    facility=self.facility,
                    asset=self.line,
                    metric_name="output_rate",
                    value=120,
                    unit="units/hr",
                    timestamp=now - timedelta(minutes=10),
                ),
                SensorReading(
                    facility=self.facility,
                    asset=self.line,
                    metric_name="output_rate",
                    value=130,
                    unit="units/hr",
                    timestamp=now,
                ),
                SensorReading(
                    facility=self.facility,
                    asset=self.compressor,
                    metric_name="power_consumption",
                    value=45,
                    unit="kW",
                    timestamp=now,
                ),
                SensorReading(
                    facility=self.other_facility,
                    asset=self.other_asset,
                    metric_name="power_consumption",
                    value=20,
                    unit="kW",
                    timestamp=now,
                ),
            ]
        )

    def test_facility_detail_includes_assets(self):
        response = self.client.get(f"/api/facilities/{self.facility.id}/")

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["name"], "North Assembly Plant")
        self.assertEqual(payload["data_source"], "mock")
        self.assertEqual(len(payload["assets"]), 2)
        self.assertEqual(payload["assets"][0]["facility"], self.facility.id)

    def test_facility_list_marks_openaq_facilities_as_real_public_data(self):
        Facility.objects.create(
            name="Allen Park",
            code="OAQ-868",
            location="Allen Park, United States",
            status=Facility.Status.OPERATIONAL,
        )

        response = self.client.get("/api/facilities/")

        self.assertEqual(response.status_code, 200)
        by_code = {facility["code"]: facility for facility in response.json()}
        self.assertEqual(by_code["NAP-01"]["data_source"], "mock")
        self.assertEqual(by_code["OAQ-868"]["data_source"], "real_public")

    def test_readings_filter_by_facility_asset_metric_and_time_range(self):
        start = (timezone.now() - timedelta(minutes=5)).isoformat()

        response = self.client.get(
            "/api/readings/",
            {
                "facility": self.facility.id,
                "asset": self.line.id,
                "metric": "output_rate",
                "start": start,
            },
        )

        self.assertEqual(response.status_code, 200)
        readings = response.json()
        self.assertEqual(len(readings), 1)
        self.assertEqual(readings[0]["value"], 130.0)
        self.assertEqual(readings[0]["metric_name"], "output_rate")

    def test_dashboard_summary_returns_latest_and_aggregates_for_facility(self):
        response = self.client.get(
            "/api/dashboard/summary/",
            {"facility": self.facility.id},
        )

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["facility"]["id"], self.facility.id)
        self.assertEqual(payload["asset_counts"]["running"], 2)
        self.assertEqual(payload["aggregates"]["total_output_rate"]["value"], 130.0)
        self.assertEqual(payload["aggregates"]["total_power_consumption"]["value"], 45.0)
        self.assertEqual(
            payload["latest_metrics"]["output_rate"][str(self.line.id)]["value"],
            130.0,
        )

    def test_dashboard_summary_averages_environmental_metrics(self):
        environmental_asset = Asset.objects.create(
            facility=self.facility,
            name="PM Monitor",
            asset_type=Asset.AssetType.ENVIRONMENTAL_SENSOR,
            status=Asset.Status.RUNNING,
        )
        now = timezone.now()
        SensorReading.objects.bulk_create(
            [
                SensorReading(
                    facility=self.facility,
                    asset=environmental_asset,
                    metric_name="pm25",
                    value=8,
                    unit="µg/m³",
                    timestamp=now,
                ),
                SensorReading(
                    facility=self.facility,
                    asset=self.compressor,
                    metric_name="pm25",
                    value=12,
                    unit="µg/m³",
                    timestamp=now,
                ),
            ]
        )

        response = self.client.get("/api/dashboard/summary/", {"facility": self.facility.id})

        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["aggregates"]["average_pm25"]["value"], 10.0)


class OpenAQImporterTests(TestCase):
    def test_importer_maps_openaq_measurements_to_facility_assets_and_readings(self):
        importer = OpenAQImporter(
            api_key="test-key",
            client=FakeOpenAQClient(
                locations=[
                    {
                        "id": 111,
                        "name": "Detroit Near-Road",
                        "locality": "Detroit",
                        "country": {"name": "United States"},
                        "sensors": [
                            {
                                "id": 3917,
                                "name": "PM2.5 sensor",
                                "parameter": {"name": "pm25", "units": "µg/m³"},
                            }
                        ],
                    }
                ],
                measurements=[
                    {
                        "value": 8.4,
                        "parameter": {"name": "pm25", "units": "µg/m³"},
                        "period": {"datetimeFrom": {"utc": "2026-06-03T20:00:00Z"}},
                    }
                ],
            ),
        )

        summary = importer.import_city(city="Detroit", country="US", limit=1)

        self.assertEqual(summary["facilities"], 1)
        self.assertEqual(summary["assets"], 1)
        self.assertEqual(summary["readings"], 1)
        facility = Facility.objects.get(code="OAQ-111")
        asset = Asset.objects.get(facility=facility, name="PM2.5 sensor")
        reading = SensorReading.objects.get(asset=asset)
        self.assertEqual(asset.asset_type, Asset.AssetType.ENVIRONMENTAL_SENSOR)
        self.assertEqual(reading.metric_name, "pm25")
        self.assertEqual(reading.value, 8.4)
        self.assertEqual(reading.unit, "µg/m³")

    def test_importer_does_not_duplicate_existing_readings(self):
        client = FakeOpenAQClient(
            locations=[
                {
                    "id": 222,
                    "name": "Reno Monitor",
                    "locality": "Reno",
                    "country": {"name": "United States"},
                    "sensors": [
                        {
                            "id": 5001,
                            "name": "Ozone",
                            "parameter": {"name": "o3", "units": "ppm"},
                        }
                    ],
                }
            ],
            measurements=[
                {
                    "value": 0.034,
                    "parameter": {"name": "o3", "units": "ppm"},
                    "period": {"datetimeFrom": {"utc": "2026-06-03T21:00:00Z"}},
                }
            ],
        )
        importer = OpenAQImporter(api_key="test-key", client=client)

        importer.import_city(city="Reno", country="US", limit=1)
        importer.import_city(city="Reno", country="US", limit=1)

        self.assertEqual(SensorReading.objects.filter(metric_name="o3").count(), 1)

    def test_importer_imports_multiple_cities(self):
        importer = OpenAQImporter(
            api_key="test-key",
            client=FakeOpenAQClient(
                locations_by_city={
                    "Detroit": [
                        {
                            "id": 111,
                            "name": "Detroit Monitor",
                            "locality": "Detroit",
                            "country": {"name": "United States"},
                            "sensors": [
                                {
                                    "id": 3917,
                                    "name": "PM2.5 sensor",
                                    "parameter": {"name": "pm25", "units": "µg/m³"},
                                }
                            ],
                        }
                    ],
                    "Chicago": [
                        {
                            "id": 333,
                            "name": "Chicago Monitor",
                            "locality": "Chicago",
                            "country": {"name": "United States"},
                            "sensors": [
                                {
                                    "id": 3918,
                                    "name": "Ozone sensor",
                                    "parameter": {"name": "o3", "units": "ppm"},
                                }
                            ],
                        }
                    ],
                },
                measurements=[
                    {
                        "value": 5,
                        "parameter": {"name": "pm25", "units": "µg/m³"},
                        "period": {"datetimeFrom": {"utc": "2026-06-03T20:00:00Z"}},
                    }
                ],
            ),
        )

        summary = importer.import_cities(["Detroit", "Chicago"], country="US", limit=1)

        self.assertEqual(summary["facilities"], 2)
        self.assertEqual(summary["assets"], 2)

    def test_import_command_accepts_unquoted_cities_with_spaces(self):
        command = ImportOpenAQCommand()

        cities = command._parse_cities(
            {
                "cities": [
                    "Detroit,Chicago,Houston,Los",
                    "Angeles,New",
                    "York,San",
                    "Antonio",
                ],
                "city": None,
            }
        )

        self.assertEqual(cities, ["Detroit", "Chicago", "Houston", "Los Angeles", "New York", "San Antonio"])


class FakeOpenAQClient:
    def __init__(self, locations=None, measurements=None, locations_by_city=None):
        self.locations = locations or []
        self.measurements = measurements
        self.locations_by_city = locations_by_city or {}

    def get_locations(self, city, country, limit, coordinates=None):
        return self.locations_by_city.get(city, self.locations)[:limit]

    def get_sensor_measurements(self, sensor_id, limit):
        return self.measurements[:limit]
