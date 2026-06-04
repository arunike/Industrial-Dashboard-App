from django.urls import path

from api.views import DashboardSummaryView, FacilityDetailView, FacilityListView, SensorReadingListView

urlpatterns = [
    path("facilities/", FacilityListView.as_view(), name="facility-list"),
    path("facilities/<int:pk>/", FacilityDetailView.as_view(), name="facility-detail"),
    path("readings/", SensorReadingListView.as_view(), name="sensor-reading-list"),
    path("dashboard/summary/", DashboardSummaryView.as_view(), name="dashboard-summary"),
]
