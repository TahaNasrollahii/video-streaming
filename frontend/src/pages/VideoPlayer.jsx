import { useState, useEffect, useRef } from 'react'
import { useParams, Link } from 'react-router-dom'
import Hls from 'hls.js'
import { fetchVideo, checkVideoStatus } from '../api/client'

export default function VideoPlayer() {
  const { id } = useParams()
  const [video, setVideo] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const videoRef = useRef(null)
  const hlsRef = useRef(null)

  useEffect(() => {
    let cancelled = false

    async function load() {
      try {
        const data = await fetchVideo(id)
        if (!cancelled) {
          setVideo(data)
          setLoading(false)
        }
      } catch (err) {
        if (!cancelled) {
          setError(err.message)
          setLoading(false)
        }
      }
    }

    load()
    return () => { cancelled = true }
  }, [id])

  useEffect(() => {
    if (!video || video.status !== 'ready' || !video.hls_master_url) return

    const videoEl = videoRef.current
    if (!videoEl) return

    if (hlsRef.current) {
      hlsRef.current.destroy()
    }

    const hls = new Hls({
      maxBufferLength: 30,
      maxMaxBufferLength: 60,
      startFragPrefetch: true,
    })
    hlsRef.current = hls

    if (Hls.isSupported()) {
      hls.loadSource(video.hls_master_url)
      hls.attachMedia(videoEl)
      hls.on(Hls.Events.MANIFEST_PARSED, () => {
        videoEl.play().catch(() => {})
      })
      hls.on(Hls.Events.ERROR, (event, data) => {
        if (data.fatal) {
          console.error('HLS fatal error:', data)
          hls.destroy()
        }
      })
    } else if (videoEl.canPlayType('application/vnd.apple.mpegurl')) {
      videoEl.src = video.hls_master_url
      videoEl.addEventListener('loadedmetadata', () => {
        videoEl.play().catch(() => {})
      })
    }

    return () => {
      if (hlsRef.current) {
        hlsRef.current.destroy()
        hlsRef.current = null
      }
    }
  }, [video])

  useEffect(() => {
    if (!video) return
    if (video.status !== 'pending' && video.status !== 'processing') return

    const interval = setInterval(async () => {
      try {
        const updated = await checkVideoStatus(video.id)
        setVideo((prev) => ({
          ...prev,
          status: updated.status,
          hls_master_url: updated.hls_master_url || prev.hls_master_url,
        }))
      } catch {
        // ignore polling errors
      }
    }, 3000)

    return () => clearInterval(interval)
  }, [video?.status])

  if (loading) return <div className="loading">Loading video...</div>
  if (error) return <div className="error-msg">{error}</div>
  if (!video) return <div className="error-msg">Video not found</div>

  return (
    <div className="player-page">
      <Link to="/" className="back-link">&larr; Back to videos</Link>
      <h1>{video.title}</h1>

      <div className="player-container">
        {video.status === 'ready' && video.hls_master_url ? (
          <video ref={videoRef} controls playsInline />
        ) : (
          <div className="processing-overlay">
            <div className="spinner"></div>
            <div>
              {video.status === 'pending' && 'Queued for processing...'}
              {video.status === 'processing' && 'Processing video...'}
              {video.status === 'failed' && (
                <div>
                  <div style={{ color: 'var(--error)', marginBottom: 8 }}>
                    Processing failed
                  </div>
                  {video.error_message && (
                    <div style={{ fontSize: '0.8rem', maxWidth: 400 }}>
                      {video.error_message}
                    </div>
                  )}
                </div>
              )}
            </div>
          </div>
        )}
      </div>

      <div className="player-info">
        <span className={`status status-${video.status}`}>{video.status}</span>
        {video.duration && (
          <span>Duration: {Math.floor(video.duration / 60)}m {Math.round(video.duration % 60)}s</span>
        )}
      </div>
    </div>
  )
}
