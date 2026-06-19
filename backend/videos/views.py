import logging
import threading

from rest_framework import viewsets, status, mixins
from rest_framework.decorators import action
from rest_framework.response import Response

from .models import Video
from .serializers import (
    VideoListSerializer,
    VideoDetailSerializer,
    VideoUploadSerializer,
)

logger = logging.getLogger(__name__)


class VideoViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.CreateModelMixin,
    viewsets.GenericViewSet,
):
    queryset = Video.objects.all()
    lookup_field = 'pk'

    def get_serializer_class(self):
        if self.action == 'list':
            return VideoListSerializer
        if self.action == 'retrieve':
            return VideoDetailSerializer
        return VideoUploadSerializer

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        video = serializer.save()

        self._dispatch_processing(video)

        return Response(
            VideoDetailSerializer(video).data,
            status=status.HTTP_201_CREATED,
        )

    def _dispatch_processing(self, video):
        """
        Try Celery first; fall back to a daemon thread.
        """
        try:
            from .tasks import process_video_task
            process_video_task.delay(str(video.id))
            logger.info(f'Dispatched Celery task for video {video.id}')
        except Exception:
            logger.warning(
                'Celery unavailable — falling back to background thread'
            )
            thread = threading.Thread(
                target=self._threaded_process,
                args=(video.id,),
                daemon=True,
            )
            thread.start()

    @staticmethod
    def _threaded_process(video_id):
        from .processor import process_video
        from .models import Video

        try:
            video = Video.objects.get(id=video_id)
            video.status = Video.Status.PROCESSING
            video.save(update_fields=['status'])
            process_video(video)
        except Exception as exc:
            logger.error(f'Threaded processing failed for {video_id}: {exc}')
            try:
                video = Video.objects.get(id=video_id)
                video.status = Video.Status.FAILED
                video.error_message = str(exc)
                video.save(update_fields=['status', 'error_message'])
            except Video.DoesNotExist:
                pass

    @action(detail=True, methods=['get'])
    def status_check(self, request, pk=None):
        """GET /api/videos/<id>/status_check/"""
        video = self.get_object()
        return Response({
            'id': str(video.id),
            'status': video.status,
            'hls_master_url': video.hls_master_url,
        })
