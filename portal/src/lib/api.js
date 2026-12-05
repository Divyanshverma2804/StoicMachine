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

export const submitBatch = (contentMd, uploadTime, privacy, voice, templateId, templateBId, series) => {
  const fd = new FormData()
  fd.append('content_md', contentMd)
  if (uploadTime) fd.append('upload_time', uploadTime)
  if (privacy) fd.append('privacy', privacy)
  if (voice) fd.append('voice', voice)
  if (templateId) fd.append('template_id', String(templateId))
  // version B: a template id, or 'default'
  if (templateBId) fd.append('template_b_id', String(templateBId))
  if (series) fd.append('series', series)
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

// Rendered mp4 for in-portal review. `v` (the render time) busts the browser
// cache after a re-render, so the new version plays instead of the old one.
export const jobVideoUrl = (id, v) => `/jobs/${id}/video${v ? `?v=${encodeURIComponent(v)}` : ''}`

export const jobThumbUrl = (id, v) => `/jobs/${id}/thumb${v ? `?v=${encodeURIComponent(v)}` : ''}`

// ── Templates (studio) ────────────────────────────────────
export const fetchTemplates = () => api.get('/templates').then(r => r.data)
export const fetchTemplateOptions = () => api.get('/templates/options').then(r => r.data)
export const fetchTemplate = (id) => api.get(`/templates/${id}`).then(r => r.data)
export const createTemplate = (body) => api.post('/templates', body).then(r => r.data)
export const updateTemplate = (id, body) => api.put(`/templates/${id}`, body).then(r => r.data)
export const deleteTemplate = (id) => api.delete(`/templates/${id}`).then(r => r.data)
export const makeDefaultTemplate = (id) => api.post(`/templates/${id}/default`).then(r => r.data)
export const templateAudioUrl = (path) => `/templates/audio?path=${encodeURIComponent(path)}`

// body: { template_id?: number|null, fresh_voice?: bool, fresh_background?: bool }
export const rerenderJob = (id, body) => api.post(`/jobs/${id}/rerender`, body).then(r => r.data)

// ── A/B versions ──────────────────────────────────────────
// body: { template_id: number|null }
export const addVariant = (id, body) => api.post(`/jobs/${id}/variant`, body).then(r => r.data)
export const fetchAbGroup = (group) => api.get(`/ab/${group}`).then(r => r.data)
export const pickWinner = (group, jobId) => api.post(`/ab/${group}/pick`, { job_id: jobId }).then(r => r.data)
export const fetchTemplateStats = () => api.get('/templates/stats').then(r => r.data)
export const fetchStarters = () => api.get('/templates/starters').then(r => r.data)
export const loadStarters = (names) => api.post('/templates/starters', { names }).then(r => r.data)

// ── Channel ───────────────────────────────────────────────
export const fetchChannelSettings = () => api.get('/channel/settings').then(r => r.data)
export const saveChannelSettings = (s) => api.put('/channel/settings', s).then(r => r.data)
export const previewChannel = (body) => api.post('/channel/preview', body).then(r => r.data)
export const fetchPulse = (refresh) => api.get('/channel/pulse', { params: refresh ? { refresh: true } : {} }).then(r => r.data)

// FastAPI error text for toasts
export const errorText = (e, fallback = 'something went wrong') =>
  e?.response?.data?.detail || e?.message || fallback

// mode: 'next_slot' | 'now' | 'at' (at = ISO string in UTC)
export const approveJob = (id, mode, at = '', privacy = '') => {
  const fd = new FormData()
  fd.append('mode', mode)
  if (at) fd.append('at', at)
  if (privacy) fd.append('privacy', privacy)
  return api.post(`/jobs/${id}/approve`, fd).then(r => r.data)
}

// ── Series ────────────────────────────────────────────────
export const fetchSeries = () => api.get('/series').then(r => r.data)
export const createSeries = (body) => api.post('/series', body).then(r => r.data)
export const updateSeries = (id, body) => api.put(`/series/${id}`, body).then(r => r.data)
export const deleteSeries = (id) => api.delete(`/series/${id}`).then(r => r.data)

// Weekly digest
export const fetchDigestLatest = () => api.get('/digest/latest').then(r => r.data)
export const fetchDigest = (id) => api.get(`/digest/${id}`).then(r => r.data)
export const runDigest = () => api.post('/digest/run').then(r => r.data)
export const saveDigestSettings = (body) => api.put('/digest/settings', body).then(r => r.data)

// Audience (viewer comments → reel ideas)
export const fetchAudience = () => api.get('/audience', { params: { limit: 1 } }).then(r => r.data)
export const fetchComments = ({ kind, status }) => api.get('/audience', { params: { kind, status } }).then(r => r.data)
export const fetchAudienceNow = () => api.post('/audience/fetch').then(r => r.data)
export const buildIdeas = () => api.post('/audience/ideas').then(r => r.data)
export const setCommentStatus = (id, status) => api.put(`/audience/comments/${encodeURIComponent(id)}`, { status }).then(r => r.data)
export const writeIdea = (idea) => api.post('/audience/write', { idea }).then(r => r.data)
export const draftIdea = (idea) => api.post('/audience/draft', { idea }).then(r => r.data)
