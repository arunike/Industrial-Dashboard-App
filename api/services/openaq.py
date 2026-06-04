import json
from dataclasses import dataclass
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

from django.utils import timezone
from django.utils.dateparse import parse_datetime

from api.models import Asset, Facility, SensorReading


class OpenAQError(RuntimeError):
    pass


CITY_COORDINATES = {
    "detroit": "42.3314,-83.0458",
    "reno": "39.5296,-119.8138",
    "los angeles": "34.0522,-118.2437",
    "new york": "40.7128,-74.0060",
    "chicago": "41.8781,-87.6298",
    "houston": "29.7604,-95.3698",
    "phoenix": "33.4484,-112.0740",
    "philadelphia": "39.9526,-75.1652",
    "san antonio": "29.4241,-98.4936",
    "san diego": "32.7157,-117.1611",
    "dallas": "32.7767,-96.7970",
    "san jose": "37.3382,-121.8863",
    "austin": "30.2672,-97.7431",
    "jacksonville": "30.3322,-81.6557",
    "fort worth": "32.7555,-97.3308",
    "columbus": "39.9612,-82.9988",
    "charlotte": "35.2271,-80.8431",
    "san francisco": "37.7749,-122.4194",
    "indianapolis": "39.7684,-86.1581",
    "seattle": "47.6062,-122.3321",
    "denver": "39.7392,-104.9903",
    "washington": "38.9072,-77.0369",
    "boston": "42.3601,-71.0589",
    "portland": "45.5152,-122.6784",
    "las vegas": "36.1699,-115.1398",
    "minneapolis": "44.9778,-93.2650",
    "atlanta": "33.7490,-84.3880",
    "miami": "25.7617,-80.1918",
}


@dataclass
class OpenAQClient:
    api_key: str
    base_url: str = "https://api.openaq.org/v3"

    def get_locations(self, city: str, country: str, limit: int, coordinates: str | None = None):
        params = {
            "iso": country,
            "limit": limit,
        }
        if coordinates:
            params["coordinates"] = coordinates
            params["radius"] = 25000
        return self._get("/locations", params).get("results", [])

    def get_sensor_measurements(self, sensor_id: int, limit: int):
        return self._get(f"/sensors/{sensor_id}/measurements", {"limit": limit}).get("results", [])

    def _get(self, path: str, params: dict[str, str | int]):
        url = f"{self.base_url}{path}?{urlencode(params)}"
        request = Request(url, headers={"X-API-Key": self.api_key})
        try:
            with urlopen(request, timeout=20) as response:
                return json.loads(response.read().decode("utf-8"))
        except HTTPError as exc:
            body = exc.read().decode("utf-8", errors="replace")
            raise OpenAQError(f"OpenAQ request failed: HTTP {exc.code} {body}") from exc
        except Exception as exc:
            raise OpenAQError(f"OpenAQ request failed: {exc}") from exc


class OpenAQImporter:
    def __init__(self, api_key: str, client=None):
        if not api_key:
            raise OpenAQError("OPENAQ_API_KEY is required.")
        self.client = client or OpenAQClient(api_key=api_key)

    def import_city(
        self,
        city: str,
        country: str = "US",
        limit: int = 5,
        measurements_per_sensor: int = 100,
        coordinates: str | None = None,
    ):
        facilities_seen = set()
        assets_seen = set()
        readings_created = 0

        coordinates = coordinates or CITY_COORDINATES.get(city.lower())
        for location in self.client.get_locations(
            city=city,
            country=country,
            limit=limit,
            coordinates=coordinates,
        ):
            facility = self._upsert_facility(location)
            facilities_seen.add(facility.id)

            for sensor in location.get("sensors", []):
                sensor_id = sensor.get("id")
                if not sensor_id:
                    continue
                asset = self._upsert_asset(facility, sensor)
                assets_seen.add(asset.id)
                readings_created += self._import_sensor_readings(
                    facility,
                    asset,
                    sensor_id=sensor_id,
                    limit=measurements_per_sensor,
                )

        return {
            "facilities": len(facilities_seen),
            "assets": len(assets_seen),
            "readings": readings_created,
        }

    def import_cities(
        self,
        cities: list[str],
        country: str = "US",
        limit: int = 5,
        measurements_per_sensor: int = 100,
    ):
        totals = {"facilities": 0, "assets": 0, "readings": 0}
        for city in cities:
            summary = self.import_city(
                city=city,
                country=country,
                limit=limit,
                measurements_per_sensor=measurements_per_sensor,
            )
            for key in totals:
                totals[key] += summary[key]
        return totals

    def _upsert_facility(self, location):
        location_id = location["id"]
        city = location.get("locality") or "Public monitoring network"
        country = (location.get("country") or {}).get("name") or ""
        facility, _ = Facility.objects.update_or_create(
            code=f"OAQ-{location_id}",
            defaults={
                "name": location.get("name") or f"OpenAQ Location {location_id}",
                "location": ", ".join(part for part in [city, country] if part),
                "status": Facility.Status.OPERATIONAL,
            },
        )
        return facility

    def _upsert_asset(self, facility, sensor):
        parameter = sensor.get("parameter") or {}
        sensor_name = sensor.get("name") or parameter.get("name") or f"Sensor {sensor['id']}"
        asset, _ = Asset.objects.update_or_create(
            facility=facility,
            name=sensor_name,
            defaults={
                "asset_type": Asset.AssetType.ENVIRONMENTAL_SENSOR,
                "status": Asset.Status.RUNNING,
                "manufacturer": "OpenAQ public sensor network",
            },
        )
        return asset

    def _import_sensor_readings(self, facility, asset, sensor_id: int, limit: int):
        created = 0
        for measurement in self.client.get_sensor_measurements(sensor_id=sensor_id, limit=limit):
            timestamp = self._measurement_timestamp(measurement)
            if timestamp is None:
                continue
            parameter = measurement.get("parameter") or {}
            metric_name = parameter.get("name") or measurement.get("parameterName")
            value = measurement.get("value")
            if metric_name is None or value is None:
                continue

            _, was_created = SensorReading.objects.get_or_create(
                facility=facility,
                asset=asset,
                metric_name=metric_name,
                timestamp=timestamp,
                defaults={
                    "value": float(value),
                    "unit": parameter.get("units") or measurement.get("unit") or "",
                    "quality": "public",
                },
            )
            if was_created:
                created += 1
        return created

    def _measurement_timestamp(self, measurement):
        candidates = [
            ((measurement.get("period") or {}).get("datetimeFrom") or {}).get("utc"),
            (measurement.get("date") or {}).get("utc"),
            measurement.get("datetime"),
        ]
        for candidate in candidates:
            if not candidate:
                continue
            parsed = parse_datetime(candidate)
            if parsed is None:
                continue
            if timezone.is_naive(parsed):
                parsed = timezone.make_aware(parsed, timezone=timezone.utc)
            return parsed
        return None
