# Video Streaming Platform (HLS)

Production-like video streaming architecture using Django, React, FFmpeg, and HTTP Live Streaming (HLS).

## Architecture Overview

```
┌─────────────┐     ┌──────────────┐     ┌─────────┐
│  React App  │────▶│  Django API  │────▶│  Redis  │
│  (Vite)     │     │  + Celery    │     │         │
└─────────────┘     └──────┬───────┘     └─────────┘
                           │
                    ┌──────▼───────┐
                    │   FFmpeg     │
                    │  (Celery     │
                    │   Worker)    │
                    └──────┬───────┘
                           │
                    ┌──────▼───────┐
                    │  /media/hls/ │
                    │  master.m3u8 │
                    │  360p/*.ts   │
                    │  480p/*.ts   │
                    │  720p/*.ts   │
                    └──────────────┘
```

## Why These Design Decisions?

### HLS Instead of MP4 Streaming

| Concern | MP4 Streaming | HLS |
|---------|--------------|-----|
| Adaptive bitrate | No | Yes — client switches quality automatically |
| Chunk-based delivery | Single range request | 6s segments, CDN-cacheable |
| Live support | No | Yes |
| Browser support | Good | Universal (Safari native, others via hls.js) |
| CDN efficiency | Large files, poor caching | Small `.ts` chunks, perfect cache hit ratio |

HLS splits video into 6-second `.ts` segments with an `.m3u8` playlist. The player downloads segments on demand, enabling adaptive streaming and progressive playback without downloading the full file.

### FFmpeg for Segmentation

FFmpeg is the industry-standard tool for:
- **Transcoding**: Re-encoding video at multiple bitrates/ resolutions
- **Segmentation**: Splitting video into transport stream (`.ts`) chunks
- **Playlist generation**: Creating valid `.m3u8` manifests

The pipeline produces:
```
media/hls/<video_id>/
├── master.m3u8          # Top-level playlist (quality selector)
├── 360p/
│   ├── 360p.m3u8        # Quality-specific playlist
│   ├── segment_000.ts
│   ├── segment_001.ts
│   └── ...
├── 480p/
│   ├── 480p.m3u8
│   └── ...
└── 720p/
    ├── 720p.m3u8
    └── ...
```

### Why Django Should NOT Serve Video Directly

1. **Performance**: Django/WSGI holds a worker process per request. Video serving ties up workers for seconds/minutes.
2. **Memory**: Each request loads into Python process memory — catastrophic at scale.
3. **Range requests**: MP4/HLS needs proper HTTP range request handling — Django's `FileResponse` is not optimized for this.
4. **CDN compatibility**: CDN servers (Nginx, CloudFront, etc.) serve static files orders of magnitude faster.
5. **Concurrency**: Nginx handles thousands of concurrent static file connections with minimal resources.

The architecture serves HLS files through Nginx (or any static file server) while Django only handles API logic.

### Scalability Path

```
Dev:          Django dev server + Nginx static
Stage:        Gunicorn + Nginx + Redis/Celery
Production:   Gunicorn + Nginx + Redis/Celery + CDN (CloudFront/Cloudflare)
```

- **Horizontal scaling**: Add more Celery workers to process videos in parallel
- **CDN**: HLS segments are immutable once written — perfect for edge caching
- **Storage**: Media storage can be swapped to S3/GCS with a Django storage backend
- **Database**: Swap SQLite for PostgreSQL in production

---

## Project Structure

```
video-streaming/
├── backend/
│   ├── config/            # Django settings, URLs, Celery
│   ├── videos/            # App: models, views, processor, tasks
│   ├── manage.py
│   ├── requirements.txt
│   └── Dockerfile
├── frontend/
│   ├── src/
│   │   ├── api/           # API client
│   │   ├── pages/         # VideoList, VideoPlayer
│   │   ├── App.jsx
│   │   └── index.css
│   ├── package.json
│   ├── vite.config.js
│   └── Dockerfile
├── nginx.conf             # Reverse proxy + static file serving
├── docker-compose.yml
└── README.md
```

---

## Quick Start

### Option A: Docker (Recommended)

```bash
docker compose up --build
```

This starts:
- **Backend** at `http://localhost:8000`
- **Frontend** at `http://localhost:3000`
- **Redis** at `localhost:6379`
- **Celery worker** for background FFmpeg processing

### Option B: Local Development

**Prerequisites**: Python 3.11+, Node.js 20+, FFmpeg, Redis

**Backend:**
```bash
cd backend
python -m venv venv
source venv/bin/activate  # Windows: venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver 8000
```

In a second terminal, start the Celery worker:
```bash
cd backend
source venv/bin/activate
celery -A config worker -l info
```

**Frontend:**
```bash
cd frontend
npm install
npm run dev
```

---

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `GET` | `/api/videos/` | List all videos |
| `POST` | `/api/videos/upload/` | Upload a video (multipart/form-data) |
| `GET` | `/api/videos/<id>/` | Get video details |
| `GET` | `/api/videos/<id>/status_check/` | Poll processing status |

**Upload request:**
```
POST /api/videos/
Content-Type: multipart/form-data

title: "My Video"
original_file: <video file>
```

---

## Testing Guide

### 1. Run the Application

```bash
# Docker
docker compose up --build

# Or local (see above)
```

### 2. Upload a Video

```bash
# Via API
curl -X POST http://localhost:8000/api/videos/ \
  -F "title=Test Video" \
  -F "original_file=@/path/to/video.mp4"

# Or use the web UI at http://localhost:3000 (Docker)
# Or http://localhost:5173 (local dev)
```

### 3. Verify FFmpeg Processing

The Celery worker (or background thread) will process the video. Check logs:

```bash
# Docker
docker compose logs celery-worker -f

# Look for:
# "Running FFmpeg for 360p: ..."
# "Running FFmpeg for 480p: ..."
# "Running FFmpeg for 720p: ..."
# "Video <id> processed successfully"
```

### 4. Verify HLS Output Files

```bash
# Docker (inside backend container)
docker compose exec backend ls -la /app/media/hls/<video_id>/

# Or local
ls -la backend/media/hls/<video_id>/

# Expected output:
# master.m3u8
# 360p/
#   360p.m3u8
#   segment_000.ts
#   segment_001.ts
#   ...
# 480p/
# 720p/
```

### 5. Play the Stream

Open `http://localhost:3000` (Docker) or `http://localhost:5173` (local), click a video, and it should play.

Direct stream URL: `http://localhost:8000/media/hls/<video_id>/master.m3u8`

### 6. Common Issues & Debugging

#### CORS Problems

**Symptom**: `Access-Control-Allow-Origin` errors in browser console.

**Fix**: Ensure `CORS_ALLOWED_ORIGINS` includes your frontend URL:
- Docker: `http://localhost:3000`
- Local dev: `http://localhost:5173`

Check `backend/config/settings.py` — both origins should be listed.

#### Missing .m3u8 or .ts Files

**Symptom**: Video shows "processing" forever, no HLS files in `media/hls/`.

**Debug steps**:
1. Check video status: `GET /api/videos/<id>/` — is it `processing` or `failed`?
2. Check Celery worker logs for FFmpeg errors
3. Verify FFmpeg is installed: `ffmpeg -version`
4. Check disk space and file permissions

#### 404 Errors on Segments

**Symptom**: Player loads `master.m3u8` but can't load `.ts` segments.

**Debug steps**:
1. Verify files exist on disk in `media/hls/<id>/360p/`
2. Check Nginx config: `/media/` should alias to the correct path
3. If using Django dev server, ensure `DEBUG=True` (serves media in dev)
4. Check browser Network tab for actual 404 URLs

#### Video Not Playing in hls.js

**Symptom**: Player shows spinner but never plays.

**Debug steps**:
1. Open browser DevTools → Console for HLS.js errors
2. Check `Network` tab: is `master.m3u8` loading successfully?
3. Verify `Content-Type` headers (`.m3u8` should be `application/x-mpegURL`)
4. Try opening `master.m3u8` URL directly in browser

---

## Processing Fallback (Without Celery)

If Redis/Celery is not available, the system falls back to a **daemon thread** approach.

**Tradeoffs**:

| Aspect | Celery + Redis | Thread Fallback |
|--------|---------------|-----------------|
| Reliability | Tasks survive restarts | Lost on process crash |
| Concurrency | Workers scale independently | Limited by Django process |
| Monitoring | Flower dashboard, retries | Basic logging only |
| Memory | Isolated worker processes | Shares Django process memory |
| Production use | Yes | No |

The thread fallback is sufficient for development and testing. For production, use Celery with Redis or RabbitMQ.

---

## Bonus Features

- **Processing status polling**: Frontend auto-polls every 3s while videos are processing
- **Status UI**: Visual badges (pending/processing/ready/failed) with spinner during processing
- **Quality auto-selection**: FFmpeg only generates qualities below the source video resolution
- **Error recovery**: Failed processing shows error message in the UI
- **Celery retry**: Tasks retry once on failure with 30s delay
