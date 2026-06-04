from collections import defaultdict
from datetime import timedelta

from django.db.models import Count, Max, Q
from django.utils import timezone
from django.utils.dateparse import parse_datetime
from rest_framework import generics
from rest_framework.exceptions import ValidationError
from rest_framework.response import Response
from rest_framework.views import APIView

from api.models import Asset, Facility, SensorReading
from api.serializers import (
    FacilityDetailSerializer,
    FacilityListSerializer,
    SensorReadingSerializer,
)


def parse_time_param(value: str | None, name: str):
    if not value:
        return None
    parsed = parse_datetime(value)
    if parsed is None:
        raise ValidationError({name: "Use an ISO 8601 datetime."})
    if timezone.is_naive(parsed):
        parsed = timezone.make_aware(parsed, timezone=timezone.utc)
    return parsed


class FacilityListView(generics.ListAPIView):
    serializer_class = FacilityListSerializer

    def get_queryset(self):
        return Facility.objects.annotate(asset_count=Count("assets")).order_by("name")


class FacilityDetailView(generics.RetrieveAPIView):
    serializer_class = FacilityDetailSerializer
    queryset = Facility.objects.prefetch_related("assets")


class SensorReadingListView(generics.ListAPIView):
    serializer_class = SensorReadingSerializer

    def get_queryset(self):
        params = self.request.query_params
        queryset = SensorReading.objects.select_related("facility", "asset")

        if facility_id := params.get("facility"):
            queryset = queryset.filter(facility_id=facility_id)
        if asset_id := params.get("asset"):
            queryset = queryset.filter(asset_id=asset_id)
        if metric := params.get("metric"):
            queryset = queryset.filter(metric_name=metric)

        start = parse_time_param(params.get("start"), "start")
        end = parse_time_param(params.get("end"), "end")
        if start:
            queryset = queryset.filter(timestamp__gte=start)
        if end:
            queryset = queryset.filter(timestamp__lte=end)

        limit = min(int(params.get("limit", 500)), 2000)
        return queryset.order_by("-timestamp")[:limit]


class DashboardSummaryView(APIView):
    METRIC_ROLLUPS = {
        "output_rate": ("total_output_rate", "units/hr"),
        "power_consumption": ("total_power_consumption", "kW"),
        "temperature": ("average_temperature", "C"),
        "relativehumidity": ("average_humidity", "%"),
        "humidity": ("average_humidity", "%"),
        "uptime": ("average_uptime", "%"),
        "pm1": ("average_pm1", "µg/m³"),
        "pm25": ("average_pm25", "µg/m³"),
        "pm10": ("average_pm10", "µg/m³"),
        "o3": ("average_o3", "ppm"),
        "no2": ("average_no2", "ppm"),
        "no": ("average_no", "ppm"),
        "so2": ("average_so2", "ppm"),
        "co": ("average_co", "ppm"),
    }

    def get(self, request):
        facility_id = request.query_params.get("facility")
        facilities = Facility.objects.all()
        if facility_id:
            facilities = facilities.filter(id=facility_id)

        facility = facilities.order_by("name").first()
        if not facility:
            raise ValidationError({"facility": "No matching facility found."})

        latest_by_metric_asset = (
            SensorReading.objects.filter(facility=facility)
            .values("asset_id", "metric_name")
            .annotate(latest_timestamp=Max("timestamp"))
        )

        latest_filter = Q()
        for item in latest_by_metric_asset:
            latest_filter |= Q(
                asset_id=item["asset_id"],
                metric_name=item["metric_name"],
                timestamp=item["latest_timestamp"],
            )

        latest_readings = []
        if latest_filter:
            latest_readings = list(
                SensorReading.objects.filter(latest_filter, facility=facility)
                .select_related("asset")
                .order_by("metric_name", "asset__name")
            )

        latest_metrics = defaultdict(dict)
        totals = defaultdict(float)
        counts = defaultdict(int)
        units = {}
        for reading in latest_readings:
            latest_metrics[reading.metric_name][str(reading.asset_id)] = {
                "asset_id": reading.asset_id,
                "asset_name": reading.asset.name,
                "value": round(reading.value, 2),
                "unit": reading.unit,
                "timestamp": reading.timestamp.isoformat(),
            }
            totals[reading.metric_name] += reading.value
            counts[reading.metric_name] += 1
            units[reading.metric_name] = reading.unit

        aggregates = {}
        for metric, total in totals.items():
            key, default_unit = self.METRIC_ROLLUPS.get(metric, (f"total_{metric}", units[metric]))
            value = total
            if key.startswith("average_"):
                value = total / counts[metric]
            aggregates[key] = {
                "value": round(value, 2),
                "unit": units.get(metric, default_unit),
                "metric_name": metric,
            }

        two_hours_ago = timezone.now() - timedelta(hours=2)
        trend = (
            SensorReading.objects.filter(
                facility=facility,
                metric_name="power_consumption",
                timestamp__gte=two_hours_ago,
            )
            .order_by("timestamp")
            .values("timestamp", "value", "unit", "asset__name")[:500]
        )

        status_counts = Asset.objects.filter(facility=facility).values("status").annotate(count=Count("id"))
        return Response(
            {
                "facility": FacilityDetailSerializer(facility).data,
                "asset_counts": {item["status"]: item["count"] for item in status_counts},
                "latest_metrics": latest_metrics,
                "aggregates": aggregates,
                "power_trend": list(trend),
                "generated_at": timezone.now().isoformat(),
            }
        )
