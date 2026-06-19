import { BrowserRouter, Routes, Route } from 'react-router-dom'
import VideoList from './pages/VideoList'
import VideoPlayer from './pages/VideoPlayer'

export default function App() {
  return (
    <BrowserRouter>
      <div className="app">
        <header className="app-header">
          <a href="/" className="logo">StreamForge</a>
          <span className="tagline">HLS Video Platform</span>
        </header>
        <main>
          <Routes>
            <Route path="/" element={<VideoList />} />
            <Route path="/video/:id" element={<VideoPlayer />} />
          </Routes>
        </main>
      </div>
    </BrowserRouter>
  )
}
