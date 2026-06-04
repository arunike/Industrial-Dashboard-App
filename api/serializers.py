from rest_framework import serializers

from api.models import Asset, Facility, SensorReading


class AssetSerializer(serializers.ModelSerializer):
    class Meta:
        model = Asset
        fields = [
            "id",
            "facility",
            "name",
            "asset_type",
            "status",
            "manufacturer",
            "installed_at",
        ]


class FacilityListSerializer(serializers.ModelSerializer):
    asset_count = serializers.IntegerField(read_only=True)
    data_source = serializers.SerializerMethodField()

    class Meta:
        model = Facility
        fields = ["id", "name", "code", "location", "status", "asset_count", "data_source"]

    def get_data_source(self, obj):
        return facility_data_source(obj)


class FacilityDetailSerializer(serializers.ModelSerializer):
    assets = AssetSerializer(many=True, read_only=True)
    data_source = serializers.SerializerMethodField()

    class Meta:
        model = Facility
        fields = ["id", "name", "code", "location", "status", "data_source", "assets"]

    def get_data_source(self, obj):
        return facility_data_source(obj)


def facility_data_source(facility):
    return "real_public" if facility.code.startswith("OAQ-") else "mock"


class SensorReadingSerializer(serializers.ModelSerializer):
    asset_name = serializers.CharField(source="asset.name", read_only=True)
    facility_name = serializers.CharField(source="facility.name", read_only=True)

    class Meta:
        model = SensorReading
        fields = [
            "id",
            "facility",
            "facility_name",
            "asset",
            "asset_name",
            "metric_name",
            "value",
            "unit",
            "timestamp",
            "quality",
        ]
