"""Exact Academy catalogue response metadata."""
from django.utils.html import escape
from rest_framework import serializers

from ..models import Video


class VideoSerializer(serializers.ModelSerializer):
    """Serialize only the documented catalogue fields."""

    thumbnail_url = serializers.ImageField(source="thumbnail", read_only=True)
    title = serializers.SerializerMethodField()
    description = serializers.SerializerMethodField()

    class Meta:
        """Expose the required flat video representation."""

        model = Video
        fields = (
            "id", "created_at", "title", "description",
            "thumbnail_url", "category",
        )

    def get_title(self, obj):
        """Safely represent the text consumed using frontend innerHTML."""
        return str(escape(obj.title))

    def get_description(self, obj):
        """Safely represent the description consumed using innerHTML."""
        return str(escape(obj.description))
