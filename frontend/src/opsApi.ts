import { apiRequest } from './api'

export interface Metrics {
  contacted: number
  resolved: number
  rescued: number
  rescued_percent: number
  median_resolution_minutes: number | null
  total_conversations: number
  status_counts: Record<string, number>
}

export interface Shipment {
  awb: string
  brand: string
  reason_code: string
  shipment_status: string
  conversation_id: string
  language: string
  status: string
  mode: string
  reminder_sent: boolean
  created_at: string
  updated_at: string
  resolved_at: string | null
}

export interface ShipmentPage {
  data: Shipment[]
  page: number
  limit: number
  total: number
  total_pages: number
}

export interface ConversationDetail {
  conversation: Omit<Shipment, 'conversation_id'> & { id: string }
  messages: { id: number | string; sender: string; text: string; created_at: string }[]
  timeline: { id: number | string; event_type: string; details: unknown; created_at: string }[]
}

export interface Filters {
  search: string
  status: string
  language: string
  reason: string
  mode: string
  brand: string
}

export const emptyFilters: Filters = {
  search: '', status: '', language: '', reason: '', mode: '', brand: '',
}

const labels: Record<string, string> = {
  voice_enrolled: 'Voice test authorized',
  voice_attempt_claimed: 'Voice attempt reserved',
  voice_attempt_result: 'Voice call result',
  voice_status_updated: 'Voice call status updated',
  awaiting_reply: 'Awaiting reply',
  awaiting_confirmation: 'Awaiting confirmation',
  awaiting_details: 'Awaiting details',
  human_review: 'Human review',
  review_pending: 'Awaiting review',
  resolved: 'Resolved',
  closed: 'Closed',
  opted_out: 'Opted out',
  executing: 'Action in progress',
  uncertain: 'Needs verification',
  CUSTOMER_NOT_REACHABLE: 'Customer unreachable',
  ADDRESS_ISSUE: 'Address issue',
  FUTURE_DELIVERY_REQUESTED: 'Future delivery requested',
  CUSTOMER_REFUSED: 'Customer refused',
  COD_NOT_READY: 'COD not ready',
  NOT_ORDERED: 'Not ordered',
  en: 'English', hi: 'Hindi', hinglish: 'Hinglish', ta: 'Tamil',
  agent: 'AI agent', human: 'Human', customer: 'Customer', system: 'System',
}

export function label(value: string | null | undefined) {
  if (!value) return '—'
  return labels[value] ?? value.replace(/_/g, ' ').toLowerCase().replace(/^./, c => c.toUpperCase())
}

export function statusTone(value: string) {
  if (['resolved', 'REATTEMPT_SCHEDULED', 'ADDRESS_UPDATED'].includes(value)) return 'success'
  if (['human_review', 'review_pending', 'uncertain', 'executing'].includes(value)) return 'warning'
  if (['closed', 'opted_out', 'RTO_CONFIRMED'].includes(value)) return 'neutral'
  return 'pending'
}

export function terminal(status: string) {
  return ['resolved', 'closed', 'opted_out'].includes(status.toLowerCase())
}

export function formatDate(value: string | null | undefined) {
  if (!value) return '—'
  const normalized = value.replace(' ', 'T')
  const date = new Date(/(?:Z|[+-]\d{2}:?\d{2})$/i.test(normalized) ? normalized : normalized + 'Z')
  if (Number.isNaN(date.getTime())) return value
  return date.toLocaleString('en-IN', {
    timeZone: 'Asia/Kolkata', day: 'numeric', month: 'short', hour: '2-digit', minute: '2-digit',
  })
}

export function shipmentPath(filters: Filters, page: number) {
  const params = new URLSearchParams({ page: String(page), limit: '25' })
  Object.entries(filters).forEach(([key, value]) => {
    if (value.trim()) params.set(key, value.trim())
  })
  return '/api/ops/shipments?' + params.toString()
}

function auth(token: string) {
  return { 'X-Ops-Token': token }
}

export function getMetrics(token: string, signal?: AbortSignal) {
  return apiRequest<Metrics>('/api/ops/metrics', { headers: auth(token), signal })
}

export function getShipments(token: string, filters: Filters, page: number, signal?: AbortSignal) {
  return apiRequest<ShipmentPage>(shipmentPath(filters, page), { headers: auth(token), signal })
}

export function getDetail(token: string, id: string, signal?: AbortSignal) {
  return apiRequest<ConversationDetail>('/api/ops/conversations/' + encodeURIComponent(id), { headers: auth(token), signal })
}

export function humanAction(token: string, id: string, action: 'takeover' | 'resume' | 'messages', message?: string) {
  return apiRequest<unknown>('/api/ops/conversations/' + encodeURIComponent(id) + '/' + action, {
    method: 'POST', headers: auth(token),
    ...(action === 'messages' ? { body: JSON.stringify({ text: message }) } : {}),
  })
}
