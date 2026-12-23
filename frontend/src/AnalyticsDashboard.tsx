import { useEffect, useState } from 'react'
import {
  Activity, BarChart3, Bot, CheckCircle2,
  IndianRupee, LogOut, MessageCircle, Package,
  RefreshCw, Users
} from 'lucide-react'

import { apiRequest } from './api'
import { label } from './opsApi'
import './AnalyticsDashboard.css'

type Counts = Record<string, number>

interface Evaluation {
  available: true
  total: number
  outcome_passed: number
  strict_passed: number
  outcome_accuracy_percent: number
  strict_accuracy_percent: number
  correct_rescue_actions: number
  lost_write_response_injected: boolean
  by_language: Record<string, {
    total: number
    outcome_accuracy_percent: number
    strict_accuracy_percent: number
  }>
}

interface Analytics {
  live: {
    contacted_shipments: number
    responded_shipments: number
    response_rate_percent: number
    rescue_action_shipments: number
    rescue_action_rate_percent: number
    conversation_statuses: Counts
    languages: Counts
    reminded_conversations: number
    human_takeover_shipments: number
    late_reply_recovered_shipments: number
    current_human_conversations: number
    successful_operations: Counts
    operation_statuses: Counts
  }

  llm: {
    recorded_fallback_attempts: number
    classified: number
    unknown: number
    unavailable: number
    prompt_tokens: number
    completion_tokens: number
    total_reported_tokens: number
  }

  business_impact: {
    scenario_rescue_shipments: number
    rto_cost_low_inr: number
    rto_cost_high_inr: number
    potential_avoided_cost_low_inr: number
    potential_avoided_cost_high_inr: number
  }

  offline_evaluation: Evaluation | { available: false }
}

const number = (value: number) =>
  value.toLocaleString('en-IN')

const money = (value: number) =>
  '₹' + number(value)

const percent = (value: number) =>
  value.toFixed(2) + '%'

const actionLabels: Record<string, string> = {
  reattempt: 'Delivery re-attempt',
  address: 'Address correction',
  'payment-mode': 'Prepaid request',
  rto: 'Return confirmed',
  'opt-out': 'Opt-out recorded',
}

function Bars({ values, names = {} }: {
  values: Counts
  names?: Record<string, string>
}) {
  const items = Object.entries(values)

  const max = Math.max(
    1,
    ...items.map(([, count]) => count)
  )

  if (!items.length) {
    return (
      <p className="analytics-muted">
        No activity yet.
      </p>
    )
  }

  return (
    <div className="analytics-bars">
      {items.map(([key, count]) => (
        <div key={key}>
          <div className="analytics-bar-label">
            <span>{names[key] ?? label(key)}</span>
            <strong>{number(count)}</strong>
          </div>

          <div className="analytics-track">
            <div style={{
              width: (count / max * 100) + '%'
            }} />
          </div>
        </div>
      ))}
    </div>
  )
}

export default function AnalyticsDashboard({
  token, onLogout
}: {
  token: string
  onLogout: () => void
}) {
  const [data, setData] = useState<Analytics | null>(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [updated, setUpdated] = useState('')
  const [revision, setRevision] = useState(0)

  useEffect(() => {
    const controller = new AbortController()

    setLoading(true)
    setError('')

    apiRequest<Analytics>('/api/ops/analytics', {
      headers: { 'X-Ops-Token': token },
      signal: controller.signal
    }).then(result => {
      if (controller.signal.aborted) return

      setData(result)

      setUpdated(
        new Date().toLocaleString('en-IN', {
          timeZone: 'Asia/Kolkata'
        })
      )
    }).catch((failure: unknown) => {
      if (!controller.signal.aborted) {
        setError(
          failure instanceof Error
            ? failure.message
            : 'Could not load analytics.'
        )
      }
    }).finally(() => {
      if (!controller.signal.aborted) {
        setLoading(false)
      }
    })

    return () => controller.abort()
  }, [token, revision])

  const refresh = () =>
    setRevision(value => value + 1)

  return (
    <main className="ops-main analytics-page">
      <header className="ops-heading">
        <div>
          <h1>Rescue intelligence</h1>
          <p>
            Monitor operational outcomes, AI usage
            and evaluation quality.
          </p>
        </div>

        <div className="ops-heading-actions">
          <button
            className="ops-button"
            onClick={refresh}
            disabled={loading}
          >
            <RefreshCw size={16} /> Refresh
          </button>

          <button
            className="ops-icon-button"
            onClick={onLogout}
            aria-label="Sign out"
            title="Sign out"
          >
            <LogOut size={18} />
          </button>
        </div>
      </header>

      {updated && (
        <p className="analytics-updated">
          Last refreshed: {updated} IST
          {loading
            ? ' · Refreshing'
            : error ? ' · Refresh failed' : ''}
        </p>
      )}

      {error && (
        <div className="ops-error" role="alert">
          {error}
          {data && ' Showing the last successful snapshot.'}
          <button className="ops-link" onClick={refresh}>
            Retry
          </button>
        </div>
      )}

      {!data && loading && (
        <div className="loading-state" role="status">
          Loading analytics…
        </div>
      )}

      {data && <>
        <div className="analytics-section-heading">
          <h2>Sandbox operations</h2>
          <span>
            All recorded shipments · Not production deliveries
          </span>
        </div>

        <section className="analytics-kpis">
          {[
            {
              title: 'Contacted',
              amount: number(data.live.contacted_shipments),
              description: 'Conversations initiated',
              icon: Users
            },
            {
              title: 'Customer response rate',
              amount: percent(data.live.response_rate_percent),
              description:
                number(data.live.responded_shipments) +
                ' shipments with replies',
              icon: MessageCircle
            },
            {
              title: 'Rescue action rate',
              amount: percent(data.live.rescue_action_rate_percent),
              description:
                number(data.live.rescue_action_shipments) +
                ' distinct shipments',
              icon: Package
            },
            {
              title: 'Successful TMS writes',
              amount: number(
                data.live.operation_statuses.succeeded ?? 0
              ),
              description: 'Recorded successful operations',
              icon: CheckCircle2
            }
          ].map(item => (
            <article
              className="analytics-card analytics-kpi"
              key={item.title}
            >
              <div>
                <span>{item.title}</span>
                <item.icon size={20} />
              </div>
              <strong>{item.amount}</strong>
              <small>{item.description}</small>
            </article>
          ))}
        </section>

        <section className="analytics-grid">

          <article className="analytics-card">
            <h2>Successful TMS actions</h2>
            <p className="analytics-muted">
              Recorded write-back operations
            </p>

            <Bars
              values={data.live.successful_operations}
              names={actionLabels}
            />
          </article>

          <article className="analytics-card analytics-impact">
            <IndianRupee size={24} />

            <h2>Potential RTO cost avoidance</h2>

            <strong className="analytics-impact-value">
              {money(
                data.business_impact.potential_avoided_cost_low_inr
              )}
              {' – '}
              {money(
                data.business_impact.potential_avoided_cost_high_inr
              )}
            </strong>

            <p>
              {number(data.business_impact.scenario_rescue_shipments)}
              {' shipments × '}
              {money(data.business_impact.rto_cost_low_inr)}
              {'–'}
              {money(data.business_impact.rto_cost_high_inr)}
              {' per avoided RTO'}
            </p>

            <div className="analytics-impact-note">
              Hypothetical scenario if every recorded rescue
              action prevents one RTO. Actual deliveries and
              savings have not been verified.
            </div>
          </article>

          <article className="analytics-card">
            <h2>Conversation status</h2>
            <p className="analytics-muted">
              Current status of all conversations
            </p>
            <Bars values={data.live.conversation_statuses} />
          </article>

          <article className="analytics-card">
            <h2>TMS operation reliability</h2>
            <p className="analytics-muted">
              Latest recorded status per operation
            </p>

            <Bars values={{
              succeeded: data.live.operation_statuses.succeeded ?? 0,
              failed: data.live.operation_statuses.failed ?? 0,
              uncertain: data.live.operation_statuses.uncertain ?? 0,
              pending: data.live.operation_statuses.pending ?? 0
            }} />

            <p className="analytics-note">
              Uncertain writes are not counted as successful.
              This is not the raw HTTP request success rate.
            </p>
          </article>

          <article className="analytics-card">
            <h2><Bot size={19} /> LLM fallback</h2>
            <p className="analytics-muted">
              Logged classifications and token usage
            </p>

            <div className="analytics-mini-grid">
              <div>
                <span>Fallback attempts</span>
                <strong>{number(data.llm.recorded_fallback_attempts)}</strong>
              </div>

              <div>
                <span>Classified</span>
                <strong>{number(data.llm.classified)}</strong>
              </div>

              <div>
                <span>Unknown</span>
                <strong>{number(data.llm.unknown)}</strong>
              </div>

              <div>
                <span>Unavailable</span>
                <strong>{number(data.llm.unavailable)}</strong>
              </div>
            </div>

            <dl className="analytics-detail-list">
              <div>
                <dt>Input tokens</dt>
                <dd>{number(data.llm.prompt_tokens)}</dd>
              </div>

              <div>
                <dt>Output tokens</dt>
                <dd>{number(data.llm.completion_tokens)}</dd>
              </div>

              <div>
                <dt>Total reported tokens</dt>
                <dd>{number(data.llm.total_reported_tokens)}</dd>
              </div>
            </dl>

            <p className="analytics-note">
              Token counts are recorded usage, not a billing statement.
            </p>
          </article>

          <article className="analytics-card">
            <h2><Activity size={19} /> Human assistance</h2>
            <p className="analytics-muted">
              Reminders, review and autonomous recovery
            </p>

            <dl className="analytics-detail-list">
              <div>
                <dt>Reminded conversations</dt>
                <dd>{number(data.live.reminded_conversations)}</dd>
              </div>

              <div>
                <dt>Awaiting review</dt>
                <dd>
                  {number(
                    data.live.conversation_statuses.review_pending ?? 0
                  )}
                </dd>
              </div>

              <div>
                <dt>Shipments with manual takeover</dt>
                <dd>{number(data.live.human_takeover_shipments)}</dd>
              </div>

              <div>
                <dt>Currently human-assisted</dt>
                <dd>{number(data.live.current_human_conversations)}</dd>
              </div>

              <div>
                <dt>Recovered after late reply</dt>
                <dd>{number(data.live.late_reply_recovered_shipments)}</dd>
              </div>
            </dl>

            <p className="analytics-note">
              Awaiting review does not mean the AI is paused.
            </p>
          </article>
        </section>

        <div className="analytics-section-heading offline-heading">
          <h2>
            <BarChart3 size={20} /> Offline evaluation
          </h2>
          <span>
            Sample conversations · Mock TMS · LLM disabled
          </span>
        </div>

        {data.offline_evaluation.available ? (
          <EvaluationResults
            evaluation={data.offline_evaluation}
          />
        ) : (
          <article className="analytics-card">
            <p>
              No valid evaluation report is available.
              Run the outcome evaluation harness.
            </p>
          </article>
        )}
      </>}
    </main>
  )
}

function EvaluationResults({
  evaluation
}: {
  evaluation: Evaluation
}) {
  return (
    <section className="analytics-card analytics-eval">

      <div className="analytics-eval-summary">
        <div>
          <span>Outcome accuracy</span>
          <strong>
            {percent(evaluation.outcome_accuracy_percent)}
          </strong>
          <small>
            {number(evaluation.outcome_passed)} /{' '}
            {number(evaluation.total)} cases
          </small>
        </div>

        <div>
          <span>Strict behavior accuracy</span>
          <strong>
            {percent(evaluation.strict_accuracy_percent)}
          </strong>
          <small>
            {number(evaluation.strict_passed)} /{' '}
            {number(evaluation.total)} cases
          </small>
        </div>

        <div>
          <span>Correct rescue actions</span>
          <strong>{number(evaluation.correct_rescue_actions)}</strong>
          <small>Offline cases, not actual deliveries</small>
        </div>
      </div>

      <div className="analytics-table-wrapper">
        <table className="analytics-table">
          <thead>
            <tr>
              <th>Language</th>
              <th>Samples</th>
              <th>Outcome accuracy</th>
              <th>Strict accuracy</th>
            </tr>
          </thead>

          <tbody>
            {Object.entries(evaluation.by_language).map(
              ([lang, result]) => (
                <tr key={lang}>
                  <td>{label(lang)}</td>
                  <td>{number(result.total)}</td>
                  <td>{percent(result.outcome_accuracy_percent)}</td>
                  <td>{percent(result.strict_accuracy_percent)}</td>
                </tr>
              )
            )}
          </tbody>
        </table>
      </div>

      <p className="analytics-note">
        Lost-write-response fault injection:{' '}
        {evaluation.lost_write_response_injected
          ? 'enabled'
          : 'disabled'}.
        Results apply to the supplied evaluation set,
        not unseen conversations or production accuracy.
      </p>
    </section>
  )
}