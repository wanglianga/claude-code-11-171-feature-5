// 轻量 fetch 封装：令牌存 localStorage，401 时抛错由界面统一处理
import type {
  Community, MemberRow, PostDetail, ShareView, Reply, ReviewItem, Report,
  Notification, SearchHit, AuditEvent, ReadEvent, User,
} from './types'

const TOKEN_KEY = 'cs_token'

export function getToken(): string | null {
  return localStorage.getItem(TOKEN_KEY)
}
export function setToken(token: string) {
  localStorage.setItem(TOKEN_KEY, token)
}
export function clearToken() {
  localStorage.removeItem(TOKEN_KEY)
}

export class ApiError extends Error {
  status: number
  constructor(status: number, message: string) {
    super(message)
    this.status = status
  }
}

async function request<T>(method: string, path: string, body?: unknown): Promise<T> {
  const headers: Record<string, string> = { 'Content-Type': 'application/json' }
  const token = getToken()
  if (token) headers.Authorization = `Bearer ${token}`
  const res = await fetch(path, {
    method,
    headers,
    body: body === undefined ? undefined : JSON.stringify(body),
  })
  const text = await res.text()
  const data = text ? JSON.parse(text) : null
  if (!res.ok) {
    throw new ApiError(res.status, data?.detail ?? `请求失败（${res.status}）`)
  }
  return data as T
}

export const api = {
  get: <T,>(p: string) => request<T>('GET', p),
  post: <T,>(p: string, b?: unknown) => request<T>('POST', p, b ?? {}),
}

// ---- 具名接口 ----
export const endpoints = {
  login: (username: string, password: string) =>
    api.post<{ token: string; user: User }>('/api/auth/login', { username, password }),
  logout: () => api.post('/api/auth/logout'),
  me: () => api.get<User>('/api/auth/me'),
  calendar: () => api.get<{ current_day: number }>('/api/calendar'),
  advance: (days: number) => api.post<{ current_day: number }>('/api/calendar/advance', { days }),

  communities: () => api.get<Community[]>('/api/communities'),
  community: (id: number) => api.get<Community>(`/api/communities/${id}`),
  apply: (id: number) => api.post(`/api/communities/${id}/apply`, {}),
  decide: (id: number, user_id: number, approve: boolean, reason?: string) =>
    api.post(`/api/communities/${id}/membership-decision`, { user_id, approve, reason }),
  setModerator: (id: number, user_id: number, make_mod: boolean) =>
    api.post(`/api/communities/${id}/moderator`, { user_id, make_mod }),
  removeMembership: (id: number, user_id: number, reason: string) =>
    api.post(`/api/communities/${id}/remove-membership`, { user_id, reason }),
  members: (id: number) => api.get<MemberRow[]>(`/api/communities/${id}/members`),
  communityAudit: (id: number) => api.get<AuditEvent[]>(`/api/communities/${id}/audit`),
  communityShares: (id: number) => api.get<ShareView[]>(`/api/communities/${id}/shares`),
  reviewQueue: (id: number) => api.get<ReviewItem[]>(`/api/communities/${id}/review-queue`),
  reports: (id: number) => api.get<Report[]>(`/api/communities/${id}/reports`),
  createReport: (id: number, payload: unknown) =>
    api.post<Report>(`/api/communities/${id}/reports`, payload),

  createPost: (payload: unknown) => api.post<PostDetail>('/api/posts', payload),
  myPosts: () => api.get<PostDetail[]>('/api/posts'),
  post: (id: number) => api.get<PostDetail>(`/api/posts/${id}`),
  shareExisting: (id: number, community_id: number) =>
    api.post(`/api/posts/${id}/share`, { community_id }),
  revision: (id: number, payload: unknown) =>
    api.post(`/api/posts/${id}/revisions`, payload),
  deletePost: (id: number, reason: string) =>
    api.post(`/api/posts/${id}/delete`, { reason }),
  readTrace: (id: number) =>
    api.get<{ day: number; reader: User; community_name: string; version_no: number }[]>(
      `/api/posts/${id}/read-trace`),

  share: (id: number) => api.get<ShareView>(`/api/shares/${id}`),
  withdrawShare: (id: number) => api.post(`/api/shares/${id}/withdraw`, {}),
  replies: (id: number) => api.get<Reply[]>(`/api/shares/${id}/replies`),
  createReply: (id: number, body: string, source_reply_id?: number) =>
    api.post<Reply>(`/api/shares/${id}/replies`, { body, source_reply_id }),
  withdrawReply: (id: number) => api.post<Reply>(`/api/replies/${id}/withdraw`),
  modRemoveReply: (id: number, reason: string) =>
    api.post<Reply>(`/api/replies/${id}/moderator-remove`, { reason }),

  reviewDecision: (id: number, approve: boolean, reason?: string) =>
    api.post<ReviewItem>(`/api/review-items/${id}/decision`, { approve, reason }),
  resolveReport: (id: number, outcome: string, mod_note: string) =>
    api.post<Report>(`/api/reports/${id}/resolve`, { outcome, mod_note }),

  search: (keyword: string) => api.post<SearchHit[]>('/api/search', { keyword }),
  notifications: () => api.get<Notification[]>('/api/notifications'),
  markRead: (id: number) => api.post(`/api/notifications/${id}/read`),
  markAllRead: () => api.post('/api/notifications/read-all'),
  readEvents: () => api.get<ReadEvent[]>('/api/read-events'),
  globalAudit: () => api.get<AuditEvent[]>('/api/audit'),
}
