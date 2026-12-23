import { useRef, useState } from 'react'
import type { FormEvent } from 'react'

import {
  ArrowRight,
  CheckCircle2,
  ExternalLink,
  FlaskConical,
  LogOut,
  Package,
  ShieldCheck
} from 'lucide-react'

import { apiRequest } from './api'
import VoicePanel from './VoicePanel'
import './DemoCreator.css'

const scenarios = [
  {
    code: 'CUSTOMER_NOT_REACHABLE',
    label: 'Customer unreachable',
    description: 'Collect a new delivery day and time slot.'
  },
  {
    code: 'ADDRESS_ISSUE',
    label: 'Incorrect address',
    description: 'Collect a corrected address and validate its pincode.'
  },
  {
    code: 'COD_NOT_READY',
    label: 'COD not ready',
    description: 'Confirm prepaid conversion or reschedule delivery.'
  },
  {
    code: 'CUSTOMER_REFUSED',
    label: 'Customer refused',
    description: 'Confirm whether the customer wants to return the order.'
  },
  {
    code: 'FUTURE_DELIVERY_REQUESTED',
    label: 'Future delivery requested',
    description: 'Validate the requested date and available slot.'
  }
]

const languages = [
  { code: 'en', label: 'English' },
  { code: 'hi', label: 'Hindi · हिन्दी' },
  { code: 'hinglish', label: 'Hinglish' },
  { code: 'ta', label: 'Tamil · தமிழ்' }
]

interface DemoRequest {
  request_id: string
  reason_code: string
  language: string
}

interface DemoResult {
  awb: string
  conversation_id: string
  status: 'ready'
}

const STORAGE_KEY = 'ndr-demo-request-v1'

function restoreRequest(): DemoRequest | null {

  try {

    const saved = JSON.parse(
      sessionStorage.getItem(STORAGE_KEY) ?? 'null'
    )

    if (
      saved &&
      typeof saved.request_id === 'string' &&
      /^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$/i.test(
        saved.request_id
      ) &&
      scenarios.some(
        item => item.code === saved.reason_code
      ) &&
      languages.some(
        item => item.code === saved.language
      )
    ) {
      return saved
    }

  } catch {
    // Browser storage may be unavailable.
  }

  return null
}

export default function DemoCreator({
  token,
  onLogout
}: {
  token: string
  onLogout: () => void
}) {

  const [request, setRequest] =
    useState<DemoRequest | null>(restoreRequest)

  const [reason, setReason] =
    useState(request?.reason_code ?? scenarios[0].code)

  const [language, setLanguage] =
    useState(request?.language ?? 'en')

  const [result, setResult] =
    useState<DemoResult | null>(null)

  const [busy, setBusy] = useState(false)

  const [error, setError] = useState('')

  const [storageWarning, setStorageWarning] =
    useState('')

  const inFlight = useRef(false)

  async function createDemo(
    event: FormEvent<HTMLFormElement>
  ) {

    event.preventDefault()

    if (inFlight.current || result) return

    inFlight.current = true

    setBusy(true)
    setError('')

    try {

      const payload = request ?? {
        request_id: crypto.randomUUID(),
        reason_code: reason,
        language
      }

      setRequest(payload)

      try {

        sessionStorage.setItem(
          STORAGE_KEY,
          JSON.stringify(payload)
        )

      } catch {

        setStorageWarning(
          'Browser storage is unavailable. Keep this page open until the request is resolved.'
        )
      }

      const response = await apiRequest<DemoResult>(
        '/api/ops/demo',
        {
          method: 'POST',

          headers: {
            'X-Ops-Token': token
          },

          body: JSON.stringify(payload)
        }
      )

      if (
        response.status !== 'ready' ||
        typeof response.awb !== 'string' ||
        !/^[a-f0-9]{32}$/i.test(
          response.conversation_id
        )
      ) {

        throw new Error(
          'The demo response could not be verified.'
        )
      }

      setResult(response)

    } catch (failure) {

      setError(
        failure instanceof Error
          ? failure.message
          : 'Demo creation could not be confirmed.'
      )

    } finally {

      inFlight.current = false

      setBusy(false)
    }
  }

  function reset() {

    if (inFlight.current) return

    if (
      request &&
      !result &&
      !window.confirm(
        'The previous shipment may already exist. Only continue after checking the operations queue. Start a separate demo?'
      )
    ) return

    try {

      sessionStorage.removeItem(STORAGE_KEY)

    } catch {
      // Browser storage may be unavailable.
    }

    setRequest(null)
    setResult(null)
    setError('')
    setStorageWarning('')
  }

  const scenario = scenarios.find(
    item => item.code === reason
  )

  return (

    <main className="ops-main demo-page">

      <header className="ops-heading">
        <div>
          <h1>Demo workspace</h1>

          <p>
            Create synthetic delivery exceptions
            and test the rescue agent.
          </p>
        </div>

        <div className="ops-heading-actions">

          <a className="ops-button" href="#/ops">
            Operations
          </a>

          <button
            className="ops-icon-button"
            onClick={onLogout}
            disabled={busy}
            aria-label="Sign out"
            title="Sign out"
          >
            <LogOut size={18} />
          </button>

        </div>
      </header>

      <div className="demo-layout">

        <section className="demo-panel">

          <div className="demo-icon">
            <FlaskConical size={24} />
          </div>

          <h2>Create a demo shipment</h2>

          <form
            onSubmit={createDemo}
            className="demo-form"
          >

            <label htmlFor="demo-reason">
              Delivery failure scenario
            </label>

            <select
              id="demo-reason"
              value={reason}
              disabled={!!request || busy}
              onChange={event =>
                setReason(event.target.value)
              }
            >

              {scenarios.map(item => (

                <option
                  key={item.code}
                  value={item.code}
                >
                  {item.label}
                </option>

              ))}

            </select>

            <p className="demo-muted">
              {scenario?.description}
            </p>

            <label htmlFor="demo-language">
              Customer language
            </label>

            <select
              id="demo-language"
              value={language}
              disabled={!!request || busy}
              onChange={event =>
                setLanguage(event.target.value)
              }
            >

              {languages.map(item => (

                <option
                  key={item.code}
                  value={item.code}
                >
                  {item.label}
                </option>

              ))}

            </select>

            {!result && (

              <button
                type="submit"
                className="primary-button"
                disabled={busy}
              >

                {busy
                  ? 'Creating or recovering demo…'
                  : request
                    ? 'Retry same request'
                    : 'Create demo conversation'}

                {!busy && (
                  <ArrowRight size={17} />
                )}

              </button>

            )}

            {busy && (

              <p className="demo-muted" role="status">
                Waiting for the sandbox.
                Please keep this page open.
              </p>

            )}

            {error && (

              <div className="ops-error" role="alert">
                {error}
              </div>

            )}

            {storageWarning && (

              <p className="demo-muted" role="status">
                {storageWarning}
              </p>

            )}

            {request && (

              <p className="demo-request-id">
                Request ID: {request.request_id}
              </p>

            )}

            {request && !busy && (

              <button
                type="button"
                className="secondary-button"
                onClick={reset}
              >

                {result
                  ? 'Create another demo'
                  : 'Start a different request'}

              </button>

            )}

          </form>
        </section>

        <div className="demo-side">

          {result ? (

            <section
              className="demo-panel demo-success"
              role="status"
            >

              <div className="demo-icon">
                <CheckCircle2 size={24} />
              </div>

              <h2>Demo conversation ready</h2>

              <p className="demo-muted">
                A synthetic NDR exists in the TMS sandbox.
              </p>

              <dl>

                <div>
                  <dt>AWB</dt>
                  <dd>{result.awb}</dd>
                </div>

                <div>
                  <dt>Scenario</dt>
                  <dd>{scenario?.label}</dd>
                </div>

                <div>
                  <dt>Requested language</dt>
                  <dd>
                    {languages.find(
                      item => item.code === language
                    )?.label}
                  </dd>
                </div>

              </dl>

              <a
                className="primary-button"
                href={'#/chat/' + result.conversation_id}
                target="_blank"
                rel="noopener noreferrer"
              >
                Open customer chat
                <ExternalLink size={17} />
              </a>

              <VoicePanel
                key={result.conversation_id}
                token={token}
                conversationId={result.conversation_id}
                allowEnrollment
              />

              <a
                className="secondary-button demo-queue-link"
                href="#/ops"
              >
                View operations queue
                <Package size={16} />
              </a>

            </section>

          ) : (

            <section className="demo-panel">

              <h2>Demonstrate the workflow</h2>

              <ol className="demo-steps">

                <li>
                  Choose a delivery failure and language.
                </li>

                <li>
                  Create one synthetic sandbox shipment.
                </li>

                <li>
                  Open the customer chat and respond
                  as the customer.
                </li>

                <li>
                  Confirm the proposed action.
                </li>

                <li>
                  Review the recorded outcome in Operations.
                </li>

              </ol>

            </section>

          )}

          <section className="demo-panel demo-safety">

            <h2>
              <ShieldCheck size={19} />
              Sandbox safeguards
            </h2>

            <ul>
              <li>Authenticated operators only.</li>

              <li>
                Creates synthetic records,
                not real customer orders.
              </li>

              <li>
                Retries reuse the same request ID.
              </li>

              <li>
                Up to 10 new demo requests per hour.
              </li>
            </ul>

          </section>

        </div>
      </div>
    </main>
  )
}