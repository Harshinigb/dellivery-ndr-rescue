import { useEffect, useRef, useState } from 'react'
import type { FormEvent } from 'react'
import {
  ArrowLeft, Bot, Clock3, Loader2, LockKeyhole, MessageCircle,
  Package, Send, ShieldCheck, Truck, UserRound,
} from 'lucide-react'
import { apiRequest } from './api'
import type { ChatSnapshot, SendChatResponse } from './api'

const statusLabels: Record<string, string> = {
  awaiting_reply: 'Awaiting your reply',
  collecting: 'In progress',
  awaiting_confirmation: 'Awaiting confirmation',
  executing: 'Processing request',
  uncertain: 'Verifying request',
  resolved: 'Resolved',
  closed: 'Conversation closed',
  opted_out: 'Opted out',
  human_review: 'Human support',
  review_pending: 'Awaiting your reply',
}

const languageLabels: Record<string, string> = {
  en: 'English', hi: 'Hindi', hinglish: 'Hinglish', ta: 'Tamil',
}

function timestamp(value: string): string {
  const normalized = value.includes('T') ? value : value.replace(' ', 'T') + 'Z'
  const date = new Date(normalized)
  if (Number.isNaN(date.getTime())) return ''
  return new Intl.DateTimeFormat('en-IN', {
    hour: '2-digit', minute: '2-digit',
  }).format(date)
}

interface Props {
  conversationId: string
  onBack: () => void
}

export default function CustomerChat({ conversationId, onBack }: Props) {
  const [snapshot, setSnapshot] = useState<ChatSnapshot | null>(null)
  const [draft, setDraft] = useState('')
  const [busy, setBusy] = useState(false)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const busyRef = useRef(false)
  const version = useRef(0)
  const overrides = useRef(new Map<number, string>())
  const thread = useRef<HTMLDivElement | null>(null)
  const path = '/api/chat/conversations/' + conversationId

  // Keep original messages visible only in the currently open customer session.
  // The backend retains a redacted transcript for operations and refreshes.
  function withLocalText(data: ChatSnapshot): ChatSnapshot {
    return {
      ...data,
      messages: data.messages.map(message => ({
        ...message,
        text: overrides.current.get(message.id) ?? message.text,
      })),
    }
  }

  useEffect(() => {
    let mounted = true
    let fetching = false
    const controller = new AbortController()

    async function refresh() {
      if (fetching || busyRef.current) return
      fetching = true
      const requestVersion = version.current
      try {
        const data = await apiRequest<ChatSnapshot>(path, { signal: controller.signal })
        if (mounted && requestVersion === version.current && !busyRef.current) {
          setSnapshot(withLocalText(data))
          setError('')
        }
      } catch (err) {
        if (mounted && !controller.signal.aborted && requestVersion === version.current) {
          setError(err instanceof Error ? err.message : 'Could not load the conversation.')
        }
      } finally {
        fetching = false
        if (mounted) setLoading(false)
      }
    }

    void refresh()
    const timer = window.setInterval(() => void refresh(), 4000)
    return () => {
      mounted = false
      window.clearInterval(timer)
      controller.abort()
    }
  }, [path])

  useEffect(() => {
    if (thread.current) thread.current.scrollTop = thread.current.scrollHeight
  }, [snapshot?.messages.length, busy])

  const closed = !!snapshot && (
    snapshot.opted_out || ['resolved', 'closed', 'opted_out'].includes(snapshot.status)
  )

  async function send(text: string) {
    const clean = text.trim()
    if (!clean || !snapshot || busyRef.current || snapshot.opted_out) return
    if (closed && clean.toUpperCase() !== 'STOP') return

    const previousIds = new Set(snapshot.messages.map(message => message.id))
    busyRef.current = true
    version.current += 1
    setBusy(true)
    setError('')
    setDraft('')

    try {
      const response = await apiRequest<SendChatResponse>(path + '/messages', {
        method: 'POST',
        body: JSON.stringify({ text: clean }),
      })

      const newRows = response.conversation.messages.filter(message => !previousIds.has(message.id))
      const customerRow = newRows.find(message => message.sender === 'customer')
      if (customerRow) overrides.current.set(customerRow.id, clean)

      // Use immediate customer-only replies to restore private address confirmations
      // in the browser session, without persisting them in client storage.
      const agentRows = newRows.filter(message => message.sender === 'agent')
      const direct = response.messages
      const matchingRows = agentRows.slice(Math.max(0, agentRows.length - direct.length))
      direct.forEach((reply, index) => {
        const row = matchingRows[index]
        if (row) overrides.current.set(row.id, reply.text)
      })

      setSnapshot(withLocalText(response.conversation))
    } catch (err) {
      setDraft(clean)
      setError((err instanceof Error ? err.message : 'Message delivery could not be verified.') +
        ' Please check the conversation before retrying.')
    } finally {
      busyRef.current = false
      setBusy(false)
    }
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    void send(draft)
  }

  if (loading && !snapshot) {
    return (
      <main className="chat-page">
        <div className="loading-state"><Loader2 className="spinner" /> Loading your conversation…</div>
      </main>
    )
  }

  if (!snapshot) {
    return (
      <main className="chat-page">
        <section className="access-card error-card">
          <MessageCircle size={32} />
          <h1>Conversation unavailable</h1>
          <p role="alert">{error || 'Check your private chat link and try again.'}</p>
          <button className="secondary-button" onClick={onBack}><ArrowLeft size={17} /> Return to chat access</button>
        </section>
      </main>
    )
  }

  const status = statusLabels[snapshot.status] ?? snapshot.status.replace(/_/g, ' ')
  const human = snapshot.mode === 'human'

  return (
    <main className="chat-page">
      <div className="page-heading">
        <button className="back-button" onClick={onBack}><ArrowLeft size={17} /> Back</button>
        <h1>Delivery support</h1>
        <p>Resolve your delivery through a private conversation.</p>
      </div>

      <div className="chat-layout">
        <section className="chat-room" aria-label="Delivery conversation">
          <div className="chat-header">
            <span className="assistant-avatar">{human ? <UserRound size={24} /> : <Bot size={25} />}</span>
            <div className="chat-identity">
              <h2>{human ? 'Dellivery support team' : 'Dellivery assistant'}</h2>
              <span><span className="presence-dot" /> {human ? 'Human support' : 'Automated delivery support'}</span>
            </div>
            <span className={closed ? 'chat-state closed' : 'chat-state'}>{status}</span>
          </div>

          <div className="chat-thread" ref={thread} role="log" aria-live="polite">
            <div className="thread-date"><LockKeyhole size={13} /> Private delivery support conversation</div>
            {snapshot.messages.map(message => (
              <div className={'message-row ' + (message.sender === 'customer' ? 'outgoing' : 'incoming')} key={message.id}>
                {message.sender !== 'customer' && (
                  <span className="message-avatar">
                    {message.sender === 'human' ? <UserRound size={15} /> : <Bot size={15} />}
                  </span>
                )}
                <div className="message-bubble">
                  {message.sender !== 'customer' && (
                    <span className="message-sender">{message.sender === 'human' ? 'Support team' : 'Dellivery'}</span>
                  )}
                  <p>{message.text}</p>
                  <span className="message-time">{timestamp(message.created_at)}</span>
                </div>
              </div>
            ))}
            {busy && (
              <div className="message-row incoming">
                <span className="message-avatar"><Bot size={15} /></span>
                <div className="typing-bubble" role="status"><span /><span /><span /><span className="sr-only">Processing message</span></div>
              </div>
            )}
          </div>

          {error && <div className="chat-error" role="alert">{error}</div>}

          {closed ? (
            <div className="closed-notice"><ShieldCheck size={18} />
              {snapshot.opted_out ? 'You have opted out. No further automated messages will be sent.' : 'This conversation is complete.'}
            </div>
          ) : (
            <form className="composer" onSubmit={submit}>
              <label className="sr-only" htmlFor="message-input">Your message</label>
              <input id="message-input" value={draft} onChange={event => setDraft(event.target.value)}
                placeholder="Type your message…" maxLength={5000} autoComplete="off" disabled={busy} />
              <button className="send-button" type="submit" disabled={busy || !draft.trim()} aria-label="Send message">
                {busy ? <Loader2 className="spinner" size={20} /> : <Send size={20} />}
              </button>
            </form>
          )}
        </section>

        <aside className="chat-sidebar">
          <section className="detail-card">
            <div className="detail-icon"><Package size={23} /></div>
            <h2>Shipment details</h2>
            <dl>
              <div><dt>Air waybill (AWB)</dt><dd className="awb">{snapshot.awb}</dd></div>
              <div><dt>Status</dt><dd className="sidebar-status">{status}</dd></div>
              <div><dt>Language</dt><dd>{languageLabels[snapshot.language] ?? snapshot.language}</dd></div>
              <div><dt>Assistance</dt><dd>{human ? 'Human agent' : 'Automated assistant'}</dd></div>
            </dl>
          </section>

          <section className="detail-card compact">
            <h2><Truck size={19} /> Delivery options</h2>
            <p>Schedule another attempt, correct your address, or request prepaid payment.</p>
            <div className="info-line"><Clock3 size={17} /> Available slots: morning, afternoon and evening.</div>
          </section>

          <section className="detail-card compact">
            <h2><ShieldCheck size={19} /> Communication preferences</h2>
            <p>{snapshot.opted_out ? 'Your opt-out has been recorded.' : 'You can stop receiving automated messages at any time.'}</p>
            {!snapshot.opted_out && (
              <button className="text-button" onClick={() => void send('STOP')} disabled={busy}>Stop messages</button>
            )}
          </section>
        </aside>
      </div>
    </main>
  )
}

