from rest_framework import serializers
from .models import Video


class VideoListSerializer(serializers.ModelSerializer):
    class Meta:
        model = Video
        fields = ['id', 'title', 'status', 'duration', 'created_at', 'updated_at']


class VideoDetailSerializer(serializers.ModelSerializer):
    hls_master_url = serializers.CharField(read_only=True)

    class Meta:
        model = Video
        fields = [
            'id', 'title', 'original_file', 'hls_path',
            'hls_master_url', 'status', 'error_message',
            'duration', 'created_at', 'updated_at',
        ]


class VideoUploadSerializer(serializers.ModelSerializer):
    class Meta:
        model = Video
        fields = ['id', 'title', 'original_file']

    def create(self, validated_data):
        video = Video.objects.create(**validated_data)
        return video
