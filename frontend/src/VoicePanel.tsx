import { useEffect, useRef, useState } from 'react'
import { PhoneCall, ShieldCheck, Clock3 } from 'lucide-react'

import { apiRequest } from './api'
import { formatDate } from './opsApi'

import './VoicePanel.css'


interface VoiceSnapshot {
  state: string
  provider_status: string | null
  availability?: string
  can_enroll?: boolean
  created_at?: string | null
  claimed_at?: string | null
  updated_at?: string | null
}


interface VoicePanelProps {
  token: string
  conversationId: string
  allowEnrollment?: boolean
}


const states: Record<string, string> = {
  not_enrolled: 'Not authorized',
  enrolled: 'Awaiting unanswered reminder',
  claimed: 'Call attempt reserved',
  accepted: 'Accepted by provider',
  rejected: 'Call request rejected',
  uncertain: 'Needs verification',
  queued: 'Call queued',
  initiated: 'Call initiated',
  ringing: 'Phone ringing',
  'in-progress': 'Call in progress',
  completed: 'Call ended',
  busy: 'Recipient busy',
  'no-answer': 'No answer',
  failed: 'Call failed',
  canceled: 'Call canceled',
  unknown: 'Status unconfirmed'
}


function displayStatus(snapshot: VoiceSnapshot) {

  if (
    snapshot.state === 'accepted'
    && snapshot.provider_status
  ) {

    return states[snapshot.provider_status]
      ?? snapshot.provider_status
  }

  return states[snapshot.state] ?? snapshot.state
}


function statusColor(snapshot: VoiceSnapshot) {

  if (snapshot.provider_status === 'completed') {
    return 'success'
  }

  if (
    ['uncertain', 'claimed', 'rejected'].includes(
      snapshot.state
    )
    || ['failed', 'busy', 'no-answer'].includes(
      snapshot.provider_status ?? ''
    )
  ) {
    return 'warning'
  }

  return 'neutral'
}


export default function VoicePanel({

  token,
  conversationId,
  allowEnrollment = false

}: VoicePanelProps) {

  const [snapshot, setSnapshot] =
    useState<VoiceSnapshot | null>(null)

  const [consent, setConsent] = useState(false)
  const [busy, setBusy] = useState(false)

  const [loadError, setLoadError] = useState('')
  const [actionError, setActionError] = useState('')

  const inFlight = useRef(false)
  const mounted = useRef(true)

  const path =
    '/api/ops/conversations/'
    + encodeURIComponent(conversationId)
    + '/voice'


  useEffect(() => {

    mounted.current = true

    return () => {

      mounted.current = false
    }

  }, [])


  useEffect(() => {

    const controller = new AbortController()

    let pending = false

    async function refresh() {

      if (
        pending
        || inFlight.current
        || controller.signal.aborted
      ) {
        return
      }

      pending = true

      try {

        const result = await apiRequest<VoiceSnapshot>(
          path,
          {
            headers: {
              'X-Ops-Token': token
            },
            signal: controller.signal
          }
        )

        if (
          !controller.signal.aborted
          && !inFlight.current
        ) {

          setSnapshot(result)
          setLoadError('')
        }

      } catch (error) {

        if (!controller.signal.aborted) {

          setLoadError(
            error instanceof Error
              ? error.message
              : 'Unable to load voice status.'
          )
        }

      } finally {

        pending = false
      }
    }

    void refresh()

    const timer = window.setInterval(
      () => { void refresh() },
      5000
    )

    return () => {

      controller.abort()

      window.clearInterval(timer)
    }

  }, [path, token])


  async function authorize() {

    if (
      !allowEnrollment
      || !consent
      || !snapshot?.can_enroll
      || inFlight.current
    ) {
      return
    }

    inFlight.current = true

    setBusy(true)
    setActionError('')

    try {

      const result = await apiRequest<VoiceSnapshot>(
        path + '/enroll',
        {
          method: 'POST',
          headers: {
            'X-Ops-Token': token
          },
          body: JSON.stringify({
            consent: true
          })
        }
      )

      if (mounted.current) {

        setSnapshot({
          ...result,
          can_enroll: false
        })

        setConsent(false)
      }

    } catch (error) {

      if (mounted.current) {

        setActionError(
          error instanceof Error
            ? error.message
            : 'Voice authorization failed.'
        )
      }

    } finally {

      inFlight.current = false

      if (mounted.current) {
        setBusy(false)
      }
    }
  }


  return (

    <section
      className="voice-panel"
      aria-label="Voice follow-up"
    >

      <div className="voice-panel-header">

        <div className="voice-icon">
          <PhoneCall size={21} />
        </div>

        <div>

          <h3>Voice follow-up</h3>

          <p>Sandbox test recipient only</p>

        </div>

      </div>

      {loadError && (

        <div className="voice-error" role="alert">
          {loadError}
        </div>
      )}

      {!snapshot && !loadError && (

        <p className="voice-muted" role="status">
          Loading voice status…
        </p>
      )}

      {snapshot && (

        <>

          <div
            className={
              'voice-status ' + statusColor(snapshot)
            }
            role="status"
          >
            {displayStatus(snapshot)}
          </div>

          {snapshot.claimed_at && (

            <p className="voice-muted">

              <Clock3 size={14} />

              Attempt reserved:
              {' '}
              {formatDate(snapshot.claimed_at)}

            </p>
          )}

          {snapshot.state === 'enrolled' && (

            <p className="voice-description">
              One call may be initiated automatically
              after the unanswered reminder period.
            </p>
          )}

          {snapshot.state === 'uncertain' && (

            <p className="voice-description">
              Provider confirmation is uncertain.
              The application will not automatically
              repeat this call.
            </p>
          )}

          {snapshot.state === 'claimed' && (

            <p className="voice-description">
              An attempt is reserved.
              The provider response may still be pending.
              Reserved attempts are not automatically repeated.
            </p>
          )}

          {snapshot.provider_status === 'completed' && (

            <p className="voice-description">
              The provider recorded the call ending.
              This does not confirm a delivery resolution.
            </p>
          )}

          {allowEnrollment
            && snapshot.state === 'not_enrolled'
            && !snapshot.can_enroll && (

            <p className="voice-description">

              {snapshot.availability === 'disabled'

                ? 'Voice calling is currently disabled.'

                : snapshot.availability === 'not_configured'

                ? 'Voice provider configuration is incomplete.'

                : 'This conversation is not eligible for voice authorization.'}

            </p>
          )}

          {allowEnrollment
            && snapshot.state === 'not_enrolled'
            && snapshot.can_enroll && (

            <div className="voice-consent-box">

              <label className="voice-consent">

                <input
                  type="checkbox"
                  checked={consent}
                  disabled={busy}
                  onChange={event =>
                    setConsent(event.target.checked)
                  }
                />

                <span>
                  I own or have permission to call the
                  configured verified test phone number,
                  and authorize one automated test call.
                </span>

              </label>

              <button
                type="button"
                className="ops-button filled"
                disabled={!consent || busy}
                onClick={() => { void authorize() }}
              >

                <PhoneCall size={15} />

                {busy
                  ? 'Authorizing…'
                  : 'Authorize voice follow-up'}

              </button>

            </div>
          )}

          {actionError && (

            <p className="voice-error" role="alert">
              {actionError}
            </p>
          )}

        </>
      )}

      <div className="voice-safety">

        <ShieldCheck size={17} />

        <span>
          One reserved attempt per demo.
          Customer response, STOP and human takeover
          prevent new calls.
        </span>

      </div>

    </section>
  )
}