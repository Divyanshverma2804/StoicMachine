import axios from 'axios'

const api = axios.create({ baseURL: '', withCredentials: true })

// Any 401 → the app swaps to the login screen (session expired / logged out)
api.interceptors.response.use(
  (r) => r,
  (err) => {
    if (err?.response?.status === 401 && !err.config?.url?.startsWith('/auth/login')) {
      window.dispatchEvent(new Event('rf_unauthorized'))
    }
    return Promise.reject(err)
  },
)

// ── Auth ──────────────────────────────────────────────────
export const fetchMe = () => api.get('/auth/me').then(r => r.data)

export const login = (username, password) => {
  const fd = new FormData()
  fd.append('username', username)
  fd.append('password', password)
  return api.post('/auth/login', fd).then(r => r.data)
}

export const logout = () => api.post('/auth/logout').then(r => r.data)

// ── Push notifications ────────────────────────────────────
export const fetchPushKey = () => api.get('/push/key').then(r => r.data)
export const pushSubscribe = (sub) => api.post('/push/subscribe', sub).then(r => r.data)
export const pushUnsubscribe = (endpoint) => api.post('/push/unsubscribe', { endpoint }).then(r => r.data)
export const pushTest = () => api.post('/push/test').then(r => r.data)

// ── Jobs ──────────────────────────────────────────────────
export const fetchJobs = () =>
  api.get('/jobs').then(r => r.data)

export const submitBatch = (contentMd, uploadTime, privacy, voice) => {
  const fd = new FormData()
  fd.append('content_md', contentMd)
  if (uploadTime) fd.append('upload_time', uploadTime)
  if (privacy) fd.append('privacy', privacy)
  if (voice) fd.append('voice', voice)
  return api.post('/submit', fd).then(r => r.data)
}

export const retryJob = (id) =>
  api.post(`/jobs/${id}/retry`)

export const deleteJob = (id) =>
  api.delete(`/jobs/${id}`)

export const setUploadTime = (id, datetimeLocal) => {
  const fd = new FormData()
  fd.append('upload_time', datetimeLocal)
  return api.post(`/jobs/${id}/set_upload_time`, fd)
}

export const setJobPrivacy = (id, privacy) => {
  const fd = new FormData()
  fd.append('privacy', privacy)
  return api.post(`/jobs/${id}/set_privacy`, fd)
}

export const uploadNow = (id) =>
  api.post(`/jobs/${id}/upload_now`)

export const refreshStats = (id) =>
  api.post(`/jobs/${id}/refresh_stats`).then(r => r.data)

export const bulkSchedule = (jobIds, spanHrs, privacy) => {
  const fd = new FormData()
  fd.append('job_ids', jobIds.join(','))
  fd.append('span_hrs', String(spanHrs))
  fd.append('privacy', privacy)
  return api.post('/jobs/bulk_schedule', fd).then(r => r.data)
}

export const rescheduleJob = (id, newTime) => {
  const fd = new FormData()
  fd.append('new_time', newTime)
  return api.post(`/jobs/${id}/reschedule`, fd)
}

// ── Calendar ──────────────────────────────────────────────
export const fetchCalendarEvents = () =>
  api.get('/calendar/events').then(r => r.data)

// ── Diary ─────────────────────────────────────────────────
export const fetchDiary = () =>
  api.get('/diary').then(r => r.data)

export const createDiaryEntry = (title, content, tag = '') => {
  const fd = new FormData()
  fd.append('title', title)
  fd.append('content', content)
  fd.append('tag', tag)
  return api.post('/diary', fd).then(r => r.data)
}

export const updateDiaryEntry = (id, fields) => {
  const fd = new FormData()
  Object.entries(fields).forEach(([k, v]) => fd.append(k, v))
  return api.patch(`/diary/${id}`, fd).then(r => r.data)
}

export const deleteDiaryEntry = (id) =>
  api.delete(`/diary/${id}`)

// ── Analytics ─────────────────────────────────────────────
export const fetchAnalytics = () =>
  api.get('/analytics/categories').then(r => r.data)

// ── Autopilot ─────────────────────────────────────────────
export const fetchAutopilot = () =>
  api.get('/autopilot').then(r => r.data)

export const runAutopilot = () =>
  api.post('/autopilot/run').then(r => r.data)

// Rendered mp4 for in-portal review (same-origin, uses the portal's basic auth)
export const jobVideoUrl = (id) => `/jobs/${id}/video`

export const jobThumbUrl = (id) => `/jobs/${id}/thumb`

// mode: 'next_slot' | 'now' | 'at' (at = ISO string in UTC)
export const approveJob = (id, mode, at = '', privacy = '') => {
  const fd = new FormData()
  fd.append('mode', mode)
  if (at) fd.append('at', at)
  if (privacy) fd.append('privacy', privacy)
  return api.post(`/jobs/${id}/approve`, fd).then(r => r.data)
}
