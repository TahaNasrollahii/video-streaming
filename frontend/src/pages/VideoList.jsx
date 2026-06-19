import { useState, useEffect, useRef } from 'react'
import { useNavigate } from 'react-router-dom'
import { fetchVideos, uploadVideo } from '../api/client'

export default function VideoList() {
  const [videos, setVideos] = useState([])
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState(null)
  const [uploading, setUploading] = useState(false)
  const [title, setTitle] = useState('')
  const [file, setFile] = useState(null)
  const [uploadError, setUploadError] = useState(null)
  const navigate = useNavigate()
  const pollRef = useRef(null)

  const loadVideos = async () => {
    try {
      const data = await fetchVideos()
      setVideos(data.results || data)
      setError(null)
    } catch (err) {
      setError(err.message)
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => {
    loadVideos()
    return () => {
      if (pollRef.current) clearInterval(pollRef.current)
    }
  }, [])

  useEffect(() => {
    const hasProcessing = videos.some(
      (v) => v.status === 'pending' || v.status === 'processing'
    )
    if (hasProcessing && !pollRef.current) {
      pollRef.current = setInterval(loadVideos, 3000)
    } else if (!hasProcessing && pollRef.current) {
      clearInterval(pollRef.current)
      pollRef.current = null
    }
  }, [videos])

  const handleUpload = async (e) => {
    e.preventDefault()
    if (!title || !file) return

    setUploading(true)
    setUploadError(null)
    try {
      await uploadVideo(title, file)
      setTitle('')
      setFile(null)
      await loadVideos()
    } catch (err) {
      setUploadError(err.message)
    } finally {
      setUploading(false)
    }
  }

  if (loading) return <div className="loading">Loading videos...</div>

  return (
    <div>
      <div className="upload-section">
        <h2>Upload Video</h2>
        <form className="upload-form" onSubmit={handleUpload}>
          <div className="form-group">
            <label>Title</label>
            <input
              type="text"
              value={title}
              onChange={(e) => setTitle(e.target.value)}
              placeholder="My video"
              required
            />
          </div>
          <div className="form-group">
            <label>File</label>
            <input
              type="file"
              accept="video/*"
              onChange={(e) => setFile(e.target.files[0])}
              required
            />
          </div>
          <button
            type="submit"
            className="btn btn-primary"
            disabled={uploading}
          >
            {uploading ? 'Uploading...' : 'Upload'}
          </button>
        </form>
        {uploadError && <div className="error-msg">{uploadError}</div>}
      </div>

      {error && <div className="error-msg">{error}</div>}

      <div className="video-list-header">
        <h1>Videos</h1>
        <span style={{ color: 'var(--text-muted)' }}>
          {videos.length} video{videos.length !== 1 ? 's' : ''}
        </span>
      </div>

      {videos.length === 0 ? (
        <div className="empty-state">No videos uploaded yet.</div>
      ) : (
        <div className="video-grid">
          {videos.map((video) => (
            <div
              key={video.id}
              className="video-card"
              onClick={() => navigate(`/video/${video.id}`)}
            >
              <h3>{video.title}</h3>
              <div className="meta">
                <span className={`status status-${video.status}`}>
                  {video.status}
                </span>
                <span>
                  {video.duration
                    ? `${Math.floor(video.duration / 60)}m ${Math.round(video.duration % 60)}s`
                    : '—'}
                </span>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  )
}
