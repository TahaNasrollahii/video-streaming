import logging
from celery import shared_task

from .models import Video

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=2)
def process_video_task(self, video_id):
    """
    Celery task to process an uploaded video into HLS format.
    """
    from .processor import process_video

    try:
        video = Video.objects.get(id=video_id)
    except Video.DoesNotExist:
        logger.error(f'Video {video_id} not found')
        return

    video.status = Video.Status.PROCESSING
    video.save(update_fields=['status'])

    try:
        process_video(video)
        logger.info(f'Video {video_id} processed successfully')
    except Exception as exc:
        logger.error(f'Video processing failed for {video_id}: {exc}')
        video.status = Video.Status.FAILED
        video.error_message = str(exc)
        video.save(update_fields=['status', 'error_message'])
        raise self.retry(exc=exc, countdown=30)
