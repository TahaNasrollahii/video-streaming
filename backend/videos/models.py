import uuid
import os

from django.db import models


def video_upload_path(instance, filename):
    ext = filename.rsplit('.', 1)[-1]
    return f'uploads/{instance.id}/{uuid.uuid4().hex}.{ext}'


class Video(models.Model):
    class Status(models.TextChoices):
        PENDING = 'pending', 'Pending'
        PROCESSING = 'processing', 'Processing'
        READY = 'ready', 'Ready'
        FAILED = 'failed', 'Failed'

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    title = models.CharField(max_length=255)
    original_file = models.FileField(upload_to=video_upload_path)
    hls_path = models.CharField(max_length=512, blank=True, default='')
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PENDING,
    )
    error_message = models.TextField(blank=True, default='')
    duration = models.FloatField(null=True, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return self.title

    @property
    def hls_master_url(self):
        if self.hls_path:
            return f'{self.hls_path}/master.m3u8'
        return ''
