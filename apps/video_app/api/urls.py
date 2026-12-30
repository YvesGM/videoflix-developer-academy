"""Documented video routes; manifest intentionally has no trailing slash."""
from django.urls import path

from .views import ManifestView, SegmentView, VideoListView

urlpatterns = [
    path("video/", VideoListView.as_view(), name="video-list"),
    path("video/<int:movie_id>/<str:resolution>/index.m3u8",
         ManifestView.as_view(), name="video-manifest"),
    path("video/<int:movie_id>/<str:resolution>/<str:segment>/",
         SegmentView.as_view(), name="video-segment"),
]
