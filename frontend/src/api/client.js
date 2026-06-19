const API_BASE = '/api';

async function request(path, options = {}) {
  const url = `${API_BASE}${path}`;
  const res = await fetch(url, {
    headers: {
      'Content-Type': 'application/json',
      ...options.headers,
    },
    ...options,
  });

  if (!res.ok) {
    const body = await res.text();
    throw new Error(`API error ${res.status}: ${body}`);
  }

  return res.json();
}

export function fetchVideos() {
  return request('/videos/');
}

export function fetchVideo(id) {
  return request(`/videos/${id}/`);
}

export function checkVideoStatus(id) {
  return request(`/videos/${id}/status_check/`);
}

export async function uploadVideo(title, file) {
  const formData = new FormData();
  formData.append('title', title);
  formData.append('original_file', file);

  const res = await fetch(`${API_BASE}/videos/`, {
    method: 'POST',
    body: formData,
  });

  if (!res.ok) {
    const body = await res.text();
    throw new Error(`Upload failed ${res.status}: ${body}`);
  }

  return res.json();
}
