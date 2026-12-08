// 后端 API 类型定义（与 backend/app/serializers.py 对齐）
export interface User {
  id: number
  username: string
  display_name: string
  is_platform_admin: boolean
}

export interface MembershipInfo {
  status: 'pending' | 'approved' | 'rejected' | 'removed'
  role: 'member' | 'moderator'
  applied_day: number
  decided_day: number | null
  decision_reason: string | null
}

export interface Community {
  id: number
  slug: string
  name: string
  description: string
  rules: string
  owner_id: number
  is_private: boolean
  created_day: number
  my_membership: MembershipInfo | null
  my_role: string | null
}

export interface MemberRow {
  membership_id: number
  user: User
  role: 'member' | 'moderator'
  status: string
  applied_day: number
  decided_day: number | null
  decision_reason: string | null
  is_owner: boolean
}

export interface Version {
  id: number
  version_no: number
  title: string
  body: string
  author_note: string | null
  supersedes_error: boolean
  created_day: number
}

export interface ShareSummary {
  share_id: number
  community_id: number
  community_name: string
  community_is_private: boolean
  post_id: number
  status: string
  status_day: number
  status_note: string | null
  own_approved_version_no: number | null
  current_commit_version_no: number | null
  pending_version_no: number | null
  can_view: boolean
}

export interface PostDetail {
  id: number
  author: User
  title: string
  created_day: number
  source_status: 'active' | 'deleted'
  deleted_day: number | null
  delete_reason: string | null
  error_notice_active: boolean
  error_notice_text: string | null
  error_notice_day: number | null
  fix_version_no: number | null
  latest_version_no: number
  current_commit_version_no: number | null
  is_mine: boolean
  versions: Version[] | null
  shares: ShareSummary[]
}

export interface ErrorNotice {
  text: string
  marked_day: number
  fix_version_no: number
  shown_version_no: number
}

export interface ShareView {
  share_id: number
  community_id: number
  community_name: string
  community_is_private: boolean
  post_id: number
  author_id: number
  status: string
  status_day: number
  status_note: string | null
  source_status: string
  deleted_day: number | null
  delete_reason: string | null
  own_approved_version: number | null
  current_commit_version: number | null
  pending_version_no: number | null
  display_mode: 'hidden' | 'full' | 'error_notice' | 'readonly_snapshot'
  title: string | null
  body: string | null
  error_notice: ErrorNotice | null
  placeholder: string | null
  approved_version?: number
  post: { id: number; author: User; is_mine: boolean; source_status: string }
  day: number
}

export interface QuoteView {
  source_reply_id: number
  source_community_id: number
  source_community_name: string
  source_community_is_private: boolean
  has_access: boolean
  body: string | null
  source_status: string
  hint: string | null
}

export interface Reply {
  id: number
  share_id: number
  community_id: number
  author: User
  body: string | null
  created_day: number
  status: 'active' | 'withdrawn' | 'removed'
  status_day: number | null
  reason: string | null
  is_mine: boolean
  quote: QuoteView | null
}

export interface ReviewItem {
  id: number
  share_id: number
  community_id: number
  version_id: number
  version_no: number
  status: 'pending' | 'approved' | 'rejected' | 'superseded' | 'cancelled'
  submitted_day: number
  decided_day: number | null
  decided_by: User | null
  reason: string | null
  snapshot_title: string
  snapshot_body: string
  snapshot_matches_version: boolean
  post_id: number
  author: User
  is_self_post: boolean
}

export interface Report {
  id: number
  community_id: number
  target_type: 'share' | 'reply'
  target_id: number
  reason: string
  detail: string | null
  created_day: number
  status: 'open' | 'resolved' | 'dismissed'
  handled_day: number | null
  mod_note: string | null
  reporter?: User
  handled_by?: User | null
}

export interface Notification {
  id: number
  type: string
  text: string
  community_id: number | null
  ref_type: string | null
  ref_id: number | null
  created_day: number
  is_read: boolean
}

export interface SearchHit {
  kind: 'post' | 'reply'
  community_id: number
  community_name: string
  share_id: number
  post_id?: number
  reply_id?: number
  title: string
  version_no: number | null
  snippet: string
}

export interface AuditEvent {
  id: number
  day: number
  action: string
  actor: User | null
  community_id: number | null
  post_id: number | null
  share_id: number | null
  details: Record<string, unknown>
}

export interface ReadEvent {
  id: number
  day: number
  community_name: string
  share_id: number
  post_id: number
  post_title: string | null
  version_no: number | null
}
