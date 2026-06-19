import subprocess
import shutil
import os
import logging

from django.conf import settings

logger = logging.getLogger(__name__)


def get_video_duration(filepath):
    """Get video duration in seconds using ffprobe."""
    cmd = [
        'ffprobe', '-v', 'error',
        '-show_entries', 'format=duration',
        '-of', 'default=noprint_wrappers=1:nokey=1',
        str(filepath),
    ]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        return float(result.stdout.strip())
    except Exception:
        return None


def get_video_height(filepath):
    """Get video height in pixels."""
    cmd = [
        'ffprobe', '-v', 'error',
        '-select_streams', 'v:0',
        '-show_entries', 'stream=height',
        '-of', 'default=noprint_wrappers=1:nokey=1',
        str(filepath),
    ]
    try:
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
        return int(result.stdout.strip())
    except Exception:
        return None


def build_hls_variants(input_path, output_dir, qualities):
    """
    Build HLS variants for each quality level.
    Returns a list of (quality_name, playlist_path) tuples.
    """
    input_path = str(input_path)
    output_dir = str(output_dir)
    variants = []

    for quality_name, config in qualities.items():
        quality_dir = os.path.join(output_dir, quality_name)
        os.makedirs(quality_dir, exist_ok=True)

        playlist_path = os.path.join(quality_dir, f'{quality_name}.m3u8')
        segment_pattern = os.path.join(quality_dir, 'segment_%03d.ts')

        cmd = [
            'ffmpeg', '-y',
            '-i', input_path,
            '-vf', f'scale=-2:{config["height"]}',
            '-c:v', 'libx264',
            '-preset', 'fast',
            '-b:v', config['video_bitrate'],
            '-maxrate', config['maxrate'],
            '-bufsize', config['bufsize'],
            '-c:a', 'aac',
            '-b:a', config['audio_bitrate'],
            '-ac', '2',
            '-hls_time', '6',
            '-hls_playlist_type', 'vod',
            '-hls_segment_filename', segment_pattern,
            '-f', 'hls',
            playlist_path,
        ]

        logger.info(f'Running FFmpeg for {quality_name}: {" ".join(cmd)}')
        result = subprocess.run(cmd, capture_output=True, text=True, timeout=600)

        if result.returncode != 0:
            logger.error(f'FFmpeg failed for {quality_name}: {result.stderr}')
            raise RuntimeError(f'FFmpeg encoding failed for {quality_name}')

        variants.append((quality_name, playlist_path))

    return variants


def build_master_playlist(variants, output_dir):
    """Create the master.m3u8 file with all quality variants."""
    master_path = os.path.join(output_dir, 'master.m3u8')

    lines = ['#EXTM3U']

    for quality_name, playlist_path in variants:
        config = settings.HLS_QUALITIES[quality_name]
        lines.append(
            f'#EXT-X-STREAM-INF:BANDWIDTH={int(config["video_bitrate"].rstrip("k")) * 1000},'
            f'RESOLUTION=1280x{config["height"]},'
            f'NAME="{quality_name}"'
        )
        lines.append(f'{quality_name}/{quality_name}.m3u8')

    with open(master_path, 'w') as f:
        f.write('\n'.join(lines) + '\n')

    return master_path


def process_video(video):
    """
    Full FFmpeg processing pipeline:
    1. Probe input
    2. Encode HLS variants
    3. Build master playlist
    """
    from .models import Video

    video_id = str(video.id)
    output_dir = os.path.join(settings.MEDIA_ROOT, 'hls', video_id)

    if os.path.exists(output_dir):
        shutil.rmtree(output_dir)
    os.makedirs(output_dir, exist_ok=True)

    input_path = video.original_file.path

    duration = get_video_duration(input_path)
    if duration is not None:
        video.duration = round(duration, 2)
        video.save(update_fields=['duration'])

    source_height = get_video_height(input_path)
    if source_height is not None:
        active_qualities = {
            name: cfg for name, cfg in settings.HLS_QUALITIES.items()
            if cfg['height'] <= source_height
        }
        if not active_qualities:
            active_qualities = {'360p': settings.HLS_QUALITIES['360p']}
    else:
        active_qualities = settings.HLS_QUALITIES

    variants = build_hls_variants(input_path, output_dir, active_qualities)
    build_master_playlist(variants, output_dir)

    video.hls_path = f'/media/hls/{video_id}'
    video.status = Video.Status.READY
    video.save(update_fields=['hls_path', 'status', 'duration'])
