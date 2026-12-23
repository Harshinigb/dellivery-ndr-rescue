import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import { Activity, ArrowUpRight, Bot, CheckCircle2, ChevronLeft, ChevronRight, Clock3, ExternalLink, Filter, LockKeyhole, LogOut, MessageCircle, PackageCheck, RefreshCw, Search, Send, ShieldCheck, Truck, UserRound, Users, X } from 'lucide-react'
import type { ConversationDetail, Filters, Metrics, ShipmentPage } from './opsApi'
import { emptyFilters, formatDate, getDetail, getMetrics, getShipments, humanAction, label, statusTone, terminal } from './opsApi'
import VoicePanel from './VoicePanel'
import { PhoneCall } from 'lucide-react'
import './OpsDashboard.css'

const number = (value: number) => value.toLocaleString('en-IN')
const errorText = (error: unknown) => error instanceof Error ? error.message : 'Unable to reach the delivery service.'

function StatusBadge({ value }: { value: string }) {
  return <span className={'ops-status ' + statusTone(value)}><i />{label(value)}</span>
}

function Login({ onToken }: { onToken: (token: string) => void }) {
  const [input, setInput] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')

  async function login(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    if (!input.trim() || busy) return
    setBusy(true)
    setError('')
    try {
      await getMetrics(input.trim())
      onToken(input.trim())
      setInput('')
    } catch (error) {
      setError(errorText(error))
    } finally {
      setBusy(false)
    }
  }

  return (
    <main className="access-page">
      <section className="access-card">
        <div className="access-icon"><LockKeyhole size={28} /></div>
        <h1>Operations console</h1>
        <p>Sign in with your authorized operations token to review delivery exceptions and assist customers.</p>
        <form className="access-form" onSubmit={login}>
          <label htmlFor="ops-token">Operations token</label>
          <input id="ops-token" type="password" value={input} onChange={event => setInput(event.target.value)}
            placeholder="Enter operations token" autoComplete="off" required />
          {error && <p className="inline-error" role="alert">{error}</p>}
          <button type="submit" className="primary-button" disabled={busy}>{busy ? 'Verifying…' : 'Open dashboard'} <ArrowUpRight size={18} /></button>
        </form>
        <div className="privacy-note"><ShieldCheck size={15} /> Token stays in browser memory for this session.</div>
      </section>
    </main>
  )
}

function MetricsCards({ metrics }: { metrics: Metrics | null }) {
  const cards = [
    { name: 'Contacted', value: metrics ? number(metrics.contacted) : '—', sub: 'Conversations initiated', Icon: Users, color: 'green' },
    { name: 'Resolved', value: metrics ? number(metrics.resolved) : '—', sub: 'Completed resolutions', Icon: CheckCircle2, color: 'blue' },
    { name: 'Rescued', value: metrics ? metrics.rescued_percent.toFixed(2) + '%' : '—', sub: metrics ? number(metrics.rescued) + ' rescue outcomes recorded' : 'Rescue outcomes recorded', Icon: PackageCheck, color: 'green' },
    { name: 'Median time to resolve', value: metrics?.median_resolution_minutes == null ? '—' : metrics.median_resolution_minutes.toFixed(2) + ' min', sub: 'Conversation resolution time', Icon: Clock3, color: 'amber' },
  ]
  return <section className="ops-kpis" aria-label="Operational metrics">
    {cards.map(({ name, value, sub, Icon, color }) => (
      <article className="ops-kpi" key={name}>
        <div className="ops-kpi-head"><span>{name}</span><span className={'ops-kpi-icon ' + color}><Icon size={19} /></span></div>
        <strong>{value}</strong><small>{sub}</small>
      </article>
    ))}
  </section>
}

const chartColors = ['#24745b', '#b8d4c4', '#be8b3c', '#668caa', '#a4aeb2', '#836a9f', '#cf9c85']
function StatusOverview({ metrics }: { metrics: Metrics | null }) {
  const items = Object.entries(metrics?.status_counts ?? {}).filter(([, count]) => count > 0)
  const total = items.reduce((sum, [, count]) => sum + count, 0)
  return (
    <section className="ops-overview">
      <div className="ops-overview-title"><div><h2>Conversation status</h2><p>{metrics ? number(metrics.total_conversations) + ' total conversations' : 'Waiting for metrics'}</p></div><Activity size={21} /></div>
      {total > 0 ? <>
        <div className="ops-distribution" aria-label="Conversation status distribution">
          {items.map(([name, count], i) => <span key={name} style={{ flexGrow: count, background: chartColors[i % chartColors.length] }} title={label(name) + ': ' + number(count)} />)}
        </div>
        <div className="ops-legend">{items.map(([name, count], i) => (
          <div key={name}><i style={{ background: chartColors[i % chartColors.length] }} />{label(name)} <strong>{number(count)}</strong></div>
        ))}</div>
      </> : <p className="ops-muted">No conversations to display yet.</p>}
      <small className="ops-metric-note">Rescue outcomes are actions recorded, not confirmed deliveries.</small>
    </section>
  )
}

function DetailDrawer({ token, id, onClose, onChange }: { token: string; id: string; onClose: () => void; onChange: () => void }) {
  const [detail, setDetail] = useState<ConversationDetail | null>(null)
  const [tab, setTab] = useState<'chat' | 'timeline' | 'voice'>('chat')
  const [error, setError] = useState('')
  const [message, setMessage] = useState('')
  const [busy, setBusy] = useState(false)
  const [revision, setRevision] = useState(0)
  const actionBusy = useRef(false)
  const alive = useRef(true)
  const closeButton = useRef<HTMLButtonElement>(null)
  const drawer = useRef<HTMLElement>(null)

  useEffect(() => {
    alive.current = true
    const previousFocus = document.activeElement as HTMLElement | null
    closeButton.current?.focus()
    function handleKey(event: KeyboardEvent) {
      if (event.key === 'Escape' && !actionBusy.current) onClose()
      if (event.key === 'Tab') {
        const nodes = drawer.current?.querySelectorAll<HTMLElement>('a[href],button:not([disabled]),input:not([disabled]),textarea:not([disabled])')
        if (!nodes?.length) return
        const first = nodes[0]
        const last = nodes[nodes.length - 1]
        if (event.shiftKey && document.activeElement === first) { event.preventDefault(); last.focus() }
        if (!event.shiftKey && document.activeElement === last) { event.preventDefault(); first.focus() }
      }
    }
    document.addEventListener('keydown', handleKey)
    const previousOverflow = document.body.style.overflow
    document.body.style.overflow = 'hidden'
    return () => {
      alive.current = false
      document.removeEventListener('keydown', handleKey)
      document.body.style.overflow = previousOverflow
      previousFocus?.focus()
    }
  }, [onClose])

  useEffect(() => {
    const controller = new AbortController()
    let pending = false
    async function load() {
      if (pending || actionBusy.current || controller.signal.aborted) return
      pending = true
      try {
        const result = await getDetail(token, id, controller.signal)
        if (!controller.signal.aborted && !actionBusy.current) {
          setDetail(result)
          setError('')
        }
      } catch (error) {
        if (!controller.signal.aborted) setError(errorText(error))
      } finally { pending = false }
    }
    void load()
    const timer = window.setInterval(() => { void load() }, 5000)
    return () => { controller.abort(); window.clearInterval(timer) }
  }, [token, id, revision])

  async function act(action: 'takeover' | 'resume' | 'messages') {
    if (!detail || actionBusy.current || terminal(detail.conversation.status)) return
    if (action === 'messages' && !message.trim()) return
    if (action === 'resume' && !window.confirm('Resume automated assistance? Any pending proposal may need to be confirmed again.')) return
    actionBusy.current = true
    setBusy(true)
    setError('')
    try {
      await humanAction(token, id, action, message.trim())
      if (action === 'messages' && alive.current) setMessage('')
      if (alive.current) {
        const result = await getDetail(token, id)
        if (alive.current) setDetail(result)
      }
      onChange()
    } catch (error) {
      if (alive.current) setError(errorText(error))
    } finally {
      actionBusy.current = false
      if (alive.current) setBusy(false)
    }
  }

  const conversation = detail?.conversation
  const ended = conversation ? terminal(conversation.status) : true
  return (
    <div className="ops-overlay" onMouseDown={event => { if (event.target === event.currentTarget && !busy) onClose() }}>
      <aside ref={drawer} className="ops-drawer" role="dialog" aria-modal="true" aria-labelledby="ops-drawer-title">
        <div className="ops-drawer-head">
          <div><span className="ops-muted">Shipment details</span><h2 id="ops-drawer-title">{conversation?.awb ?? 'Loading shipment…'}</h2></div>
          <button ref={closeButton} className="ops-icon-button" type="button" disabled={busy} onClick={onClose} aria-label="Close shipment details"><X size={21} /></button>
        </div>
        {error && <div className="ops-error" role="alert">{error} <button className="ops-link" onClick={() => setRevision(value => value + 1)}>Refresh details</button></div>}
        {!conversation || !detail ? <div className="ops-empty">Loading shipment and conversation…</div> : <>
          <section className="ops-drawer-summary">
            <div className="ops-badge-row"><StatusBadge value={conversation.status} /><span className="ops-mode">{conversation.mode === 'human' ? <UserRound size={14} /> : <Bot size={14} />}{label(conversation.mode)}</span></div>
            <dl>
              <div><dt>Brand</dt><dd>{conversation.brand || '—'}</dd></div>
              <div><dt>Failure reason</dt><dd>{label(conversation.reason_code)}</dd></div>
              <div><dt>TMS status</dt><dd>{label(conversation.shipment_status)}</dd></div>
              <div><dt>Language</dt><dd>{label(conversation.language)}</dd></div>
              <div><dt>Reminder sent</dt><dd>{conversation.reminder_sent ? 'Yes' : 'No'}</dd></div>
              <div><dt>Last update (IST)</dt><dd>{formatDate(conversation.updated_at)}</dd></div>
            </dl>
            <div className="ops-actions">
              <a className="ops-button" href={'#/chat/' + encodeURIComponent(id)} target="_blank" rel="noopener noreferrer"><ExternalLink size={15} /> Open customer chat</a>
              {!ended && (conversation.mode === 'human'
                ? <button className="ops-button filled" disabled={busy || ['uncertain', 'executing'].includes(conversation.status)} onClick={() => { void act('resume') }}><Bot size={16} /> Resume AI</button>
                : <button className="ops-button filled" disabled={busy} onClick={() => { void act('takeover') }}><UserRound size={16} /> Take over</button>)}
            </div>
          </section>
          <div className="ops-tabs" role="group" aria-label="Shipment activity">
            <button className={tab === 'chat' ? 'selected' : ''} onClick={() => setTab('chat')}><MessageCircle size={16} /> Conversation <span>{detail.messages.length}</span></button>
            <button className={tab === 'timeline' ? 'selected' : ''} onClick={() => setTab('timeline')}><Activity size={16} /> Timeline <span>{detail.timeline.length}</span></button>

            <button
              className={tab === 'voice' ? 'selected' : ''}
              onClick={() => setTab('voice')}
            >
              <PhoneCall size={16} /> Voice
            </button>
          </div>

          {tab === 'voice' ? (
            <div className="ops-activity" aria-label="Voice activity">
              <VoicePanel
                key={id}
                token={token}
                conversationId={id}
              />
            </div>
          ) : tab === 'chat' ? (
            <div className="ops-activity" aria-label="Conversation history">
              {detail.messages.length === 0 && <p className="ops-muted">No messages yet.</p>}
              {detail.messages.map((item, index) => (
                <div key={String(item.id) + '-' + index} className={'ops-message ' + (item.sender === 'customer' ? 'customer' : '')}>
                  <div className="ops-message-meta"><strong>{label(item.sender)}</strong><time>{formatDate(item.created_at)}</time></div>
                  <p>{item.text}</p>
                </div>
              ))}
            </div>
          ) : (
            <div className="ops-activity ops-timeline" aria-label="Shipment timeline">
              {detail.timeline.length === 0 && <p className="ops-muted">No timeline events yet.</p>}
              {detail.timeline.map((item, index) => (
                <div className="ops-event" key={String(item.id) + '-' + index}>
                  <span className="ops-event-dot" />
                  <div><strong>{label(item.event_type)}</strong><time>{formatDate(item.created_at)}</time>
                    {item.details != null && <pre>{typeof item.details === 'string' ? item.details : JSON.stringify(item.details, null, 2)}</pre>}
                  </div>
                </div>
              ))}
            </div>
          )}
          <div className="ops-drawer-footer">
            {ended ? <div className="ops-notice"><CheckCircle2 size={16} /> Conversation completed. History is read-only.</div>
              : conversation.mode === 'human' ? <form className="ops-human-form" onSubmit={event => { event.preventDefault(); void act('messages') }}>
                <label htmlFor="human-reply">Human reply · AI paused</label>
                <textarea id="human-reply" value={message} onChange={event => setMessage(event.target.value)} placeholder="Write a message to the customer" rows={2} maxLength={2000} required />
                <button className="ops-button filled" disabled={busy || !message.trim()}><Send size={15} /> {busy ? 'Working…' : 'Send message'}</button>
              </form> : <div className="ops-notice"><Bot size={16} /> {conversation.status === 'review_pending'
                ? 'No reply after one reminder. The agent will resume if the customer responds. Take over to assist now.'
                : 'AI is handling this conversation. Take over to reply manually.'}</div>}
          </div>
        </>}
      </aside>
    </div>
  )
}

function Console({ token, onLogout }: { token: string; onLogout: () => void }) {
  const [metrics, setMetrics] = useState<Metrics | null>(null)
  const [shipments, setShipments] = useState<ShipmentPage | null>(null)
  const [filters, setFilters] = useState<Filters>(emptyFilters)
  const [search, setSearch] = useState('')
  const [page, setPage] = useState(1)
  const [revision, setRevision] = useState(0)
  const [updatedAt, setUpdatedAt] = useState('')
  const [error, setError] = useState('')
  const [loading, setLoading] = useState(true)
  const [selected, setSelected] = useState('')
  const closeDrawer = useRef(() => setSelected('')).current
  const refresh = useRef(() => setRevision(value => value + 1)).current

  useEffect(() => {
    const timer = window.setTimeout(() => {
      setFilters(previous => previous.search === search ? previous : { ...previous, search })
      setPage(1)
    }, 350)
    return () => window.clearTimeout(timer)
  }, [search])

  useEffect(() => {
    const controller = new AbortController()
    let pending = false
    async function load(initial = false) {
      if (pending || controller.signal.aborted) return
      pending = true
      if (initial) setLoading(true)
      try {
        const [metricResult, pageResult] = await Promise.all([
          getMetrics(token, controller.signal), getShipments(token, filters, page, controller.signal),
        ])
        if (!controller.signal.aborted) {
          setMetrics(metricResult)
          setShipments(pageResult)
          setUpdatedAt(new Date().toLocaleTimeString('en-IN', { timeZone: 'Asia/Kolkata', hour: '2-digit', minute: '2-digit', second: '2-digit' }))
          setError('')
        }
      } catch (error) {
        if (!controller.signal.aborted) setError(errorText(error))
      } finally {
        pending = false
        if (!controller.signal.aborted) setLoading(false)
      }
    }
    void load(true)
    const timer = window.setInterval(() => { void load() }, 7000)
    return () => { controller.abort(); window.clearInterval(timer) }
  }, [token, filters, page, revision])

  function changeFilter(name: keyof Filters, value: string) {
    setPage(1)
    setFilters(previous => ({ ...previous, [name]: value }))
  }

  const statuses = Array.from(new Set(['awaiting_reply', 'awaiting_confirmation', 'awaiting_details', 'review_pending', 'human_review', 'resolved', 'closed', 'opted_out', ...Object.keys(metrics?.status_counts ?? {})]))
  const pages = Math.max(1, shipments?.total_pages ?? 1)
  return (
    <main className="ops-main">
      <div className="ops-heading">
        <div><div className="ops-eyebrow"><Truck size={16} /> Delivery exception management</div><h1>Rescue operations</h1><p>Monitor failed deliveries, review conversations and handle exceptions.</p></div>
        <div className="ops-heading-actions">
          <span className="ops-live" title={updatedAt ? 'Last updated: ' + updatedAt + ' IST' : 'Waiting for first update'}><i className={error || !updatedAt ? 'inactive' : ''} />{error ? 'Refresh failed' : updatedAt ? 'Live · ' + updatedAt : 'Connecting…'}</span>
          <button className="ops-button" onClick={refresh} disabled={loading}><RefreshCw size={16} /> Refresh</button>
          <button className="ops-icon-button" onClick={onLogout} aria-label="Sign out" title="Sign out"><LogOut size={18} /></button>
        </div>
      </div>
      {error && <div className="ops-error" role="alert">{error} <button className="ops-link" onClick={refresh}>Retry</button></div>}
      <MetricsCards metrics={metrics} />
      <StatusOverview metrics={metrics} />
      <section className="ops-queue">
        <div className="ops-queue-heading"><div><h2>Shipment queue</h2><p>{shipments ? number(shipments.total) + ' matching shipments' : 'Loading shipments'}</p></div><div className="ops-muted"><Filter size={15} /> Filters</div></div>
        <div className="ops-filters">
          <label className="ops-search"><span>Search</span><span className="ops-input-wrap"><Search size={16} /><input value={search} onChange={event => setSearch(event.target.value)} placeholder="AWB or brand" /></span></label>
          <label>Status<select value={filters.status} onChange={event => changeFilter('status', event.target.value)}><option value="">All statuses</option>{statuses.map(value => <option key={value} value={value}>{label(value)}</option>)}</select></label>
          <label>Language<select value={filters.language} onChange={event => changeFilter('language', event.target.value)}><option value="">All languages</option>{['en', 'hi', 'hinglish', 'ta'].map(value => <option key={value} value={value}>{label(value)}</option>)}</select></label>
          <label>Failure reason<select value={filters.reason} onChange={event => changeFilter('reason', event.target.value)}><option value="">All reasons</option>{['CUSTOMER_NOT_REACHABLE', 'ADDRESS_ISSUE', 'FUTURE_DELIVERY_REQUESTED', 'CUSTOMER_REFUSED', 'COD_NOT_READY', 'NOT_ORDERED'].map(value => <option key={value} value={value}>{label(value)}</option>)}</select></label>
          <label>Assistance<select value={filters.mode} onChange={event => changeFilter('mode', event.target.value)}><option value="">All modes</option><option value="agent">AI agent</option><option value="human">Human</option></select></label>
          <label>Brand<select value={filters.brand} onChange={event => changeFilter('brand', event.target.value)}><option value="">All brands</option>{['Bewakoof', 'boAt', 'Bombay Shaving Co', 'Lenskart Lite', 'Mamaearth', 'Plum', 'Snitch', 'Sugar Cosmetics', 'The Souled Store', 'Wakefit'].map(value => <option key={value} value={value}>{value}</option>)}</select></label>
          <button className="ops-clear" onClick={() => { setSearch(''); setFilters(emptyFilters); setPage(1) }}>Reset filters</button>
        </div>
        <div className="ops-table-wrap" aria-busy={loading}>
          <table className="ops-table">
            <thead><tr><th>AWB / Brand</th><th>Failure reason</th><th>Language</th><th>Conversation status</th><th>Assistance</th><th>Updated (IST)</th><th><span className="sr-only">Details</span></th></tr></thead>
            <tbody>
              {!loading && shipments?.data.length === 0 && <tr><td colSpan={7} className="ops-empty">No matching shipments. Try changing the filters.</td></tr>}
              {loading && <tr><td colSpan={7} className="ops-empty">Loading shipments…</td></tr>}
              {!loading && shipments?.data.map(item => (
                <tr key={item.conversation_id || item.awb}>
                  <td><button className="ops-awb" onClick={() => setSelected(item.conversation_id)} disabled={!item.conversation_id}>{item.awb}</button><small>{item.brand || '—'}</small></td>
                  <td>{label(item.reason_code)}</td><td>{label(item.language)}</td>
                  <td><StatusBadge value={item.status} /></td>
                  <td><span className="ops-mode">{item.mode === 'human' ? <UserRound size={15} /> : <Bot size={15} />}{label(item.mode)}</span></td>
                  <td className="ops-date">{formatDate(item.updated_at)}</td>
                  <td><button className="ops-icon-button" onClick={() => setSelected(item.conversation_id)} disabled={!item.conversation_id} aria-label={'View shipment ' + item.awb}><ChevronRight size={17} /></button></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
        <div className="ops-pagination"><span>Page {page} of {pages}</span><div>
          <button className="ops-button" disabled={loading || page <= 1} onClick={() => setPage(value => value - 1)}><ChevronLeft size={15} /> Previous</button>
          <button className="ops-button" disabled={loading || page >= pages} onClick={() => setPage(value => value + 1)}>Next <ChevronRight size={15} /></button>
        </div></div>
      </section>
      {selected && <DetailDrawer key={selected} token={token} id={selected} onClose={closeDrawer} onChange={refresh} />}
    </main>
  )
}

export default function OpsDashboard({ token, onToken }: { token: string; onToken: (token: string) => void }) {
  return token ? <Console token={token} onLogout={() => onToken('')} /> : <Login onToken={onToken} />
}
