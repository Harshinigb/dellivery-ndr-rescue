import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'

import {
  CheckCircle2,
  ChevronRight,
  LogOut,
  RefreshCw,
  RotateCcw,
  Save,
  Search,
  ShieldCheck,
  SlidersHorizontal
} from 'lucide-react'

import { apiRequest } from './api'
import './BrandSettings.css'


type Tone = 'neutral' | 'warm' | 'formal'

type Action =
  | 'reattempt'
  | 'address'
  | 'payment-mode'
  | 'rto'

type Language = 'en' | 'hinglish' | 'hi' | 'ta'


interface BrandConfig {
  brand: string
  tone: Tone
  allowed_actions: Action[]
  languages: Language[]
}


const actionOptions: {
  value: Action
  label: string
  description: string
}[] = [
  {
    value: 'reattempt',
    label: 'Reschedule delivery',
    description: 'Collect and confirm another delivery slot.'
  },
  {
    value: 'address',
    label: 'Correct delivery address',
    description: 'Validate the pincode and update the address.'
  },
  {
    value: 'payment-mode',
    label: 'Request prepaid payment',
    description: 'Change COD to prepaid pending customer payment.'
  },
  {
    value: 'rto',
    label: 'Confirm return to origin',
    description: 'Confirm that the customer no longer wants the order.'
  }
]


const languageOptions: {
  value: Language
  label: string
}[] = [
  { value: 'en', label: 'English' },
  { value: 'hinglish', label: 'Hinglish' },
  { value: 'hi', label: 'Hindi · हिन्दी' },
  { value: 'ta', label: 'Tamil · தமிழ்' }
]


const toneOptions: {
  value: Tone
  label: string
  description: string
}[] = [
  {
    value: 'neutral',
    label: 'Neutral',
    description: 'Clear and direct'
  },
  {
    value: 'warm',
    label: 'Warm',
    description: 'Friendly and reassuring'
  },
  {
    value: 'formal',
    label: 'Formal',
    description: 'Professional and respectful'
  }
]


function defaultConfig(brand: string): BrandConfig {
  return {
    brand,
    tone: 'neutral',
    allowed_actions: actionOptions.map(option => option.value),
    languages: languageOptions.map(option => option.value)
  }
}


function errorText(error: unknown) {
  return error instanceof Error
    ? error.message
    : 'Unable to reach the delivery service.'
}


export default function BrandSettings({
  token,
  onLogout
}: {
  token: string
  onLogout: () => void
}) {

  const [brands, setBrands] = useState<BrandConfig[]>([])
  const [draft, setDraft] = useState<BrandConfig | null>(null)
  const [search, setSearch] = useState('')
  const [revision, setRevision] = useState(0)
  const [loading, setLoading] = useState(true)
  const [saving, setSaving] = useState(false)
  const [error, setError] = useState('')
  const [notice, setNotice] = useState('')

  const saved = brands.find(
    brand => brand.brand === draft?.brand
  )

  const dirty =
    !!draft &&
    JSON.stringify(draft) !== JSON.stringify(saved)

  const visible = brands.filter(
    brand => brand.brand.toLowerCase().includes(
      search.trim().toLowerCase()
    )
  )


  useEffect(() => {

    const controller = new AbortController()

    setLoading(true)
    setError('')
    setNotice('')

    apiRequest<{ data: BrandConfig[] }>(
      '/api/ops/brand-configs',
      {
        headers: {
          'X-Ops-Token': token
        },
        signal: controller.signal
      }
    )
      .then(result => {

        if (controller.signal.aborted) return

        setBrands(result.data)

        setDraft(previous =>
          result.data.find(
            brand => brand.brand === previous?.brand
          ) ?? result.data[0] ?? null
        )
      })
      .catch(error => {

        if (!controller.signal.aborted) {
          setError(errorText(error))
        }
      })
      .finally(() => {

        if (!controller.signal.aborted) {
          setLoading(false)
        }
      })

    return () => controller.abort()

  }, [token, revision])


  useEffect(() => {

    if (!dirty) return

    function warn(event: BeforeUnloadEvent) {
      event.preventDefault()
      event.returnValue = ''
    }

    window.addEventListener('beforeunload', warn)

    return () => {
      window.removeEventListener('beforeunload', warn)
    }

  }, [dirty])


  function discardOkay() {

    return !dirty ||
      window.confirm('Discard unsaved brand settings?')
  }


  function selectBrand(brand: BrandConfig) {

    if (
      saving ||
      loading ||
      brand.brand === draft?.brand ||
      !discardOkay()
    ) return

    setDraft(brand)
    setNotice('')
    setError('')
  }


  function update(values: Partial<BrandConfig>) {

    setDraft(previous =>
      previous
        ? { ...previous, ...values }
        : null
    )

    setNotice('')
    setError('')
  }


  function toggleAction(action: Action) {

    if (!draft) return

    const values = draft.allowed_actions.includes(action)
      ? draft.allowed_actions.filter(value => value !== action)
      : [...draft.allowed_actions, action]

    update({ allowed_actions: values })
  }


  function toggleLanguage(language: Language) {

    if (!draft) return

    const values = draft.languages.includes(language)
      ? draft.languages.filter(value => value !== language)
      : [...draft.languages, language]

    if (values.length > 0) {
      update({ languages: values })
    }
  }


  function setFallback(language: Language) {

    if (
      !draft ||
      !draft.languages.includes(language)
    ) return

    update({
      languages: [
        language,
        ...draft.languages.filter(value => value !== language)
      ]
    })
  }


  async function save(event: FormEvent<HTMLFormElement>) {

    event.preventDefault()

    if (
      !draft ||
      !dirty ||
      saving ||
      loading ||
      !draft.languages.length
    ) return

    if (!window.confirm(
      'Apply these settings to ' + draft.brand +
      '? The agent will enforce the new policy on future actions.'
    )) return

    setSaving(true)
    setError('')
    setNotice('')

    try {

      const result = await apiRequest<BrandConfig>(
        '/api/ops/brand-configs/' +
        encodeURIComponent(draft.brand),
        {
          method: 'PUT',
          headers: {
            'X-Ops-Token': token
          },
          body: JSON.stringify({
            tone: draft.tone,
            allowed_actions: draft.allowed_actions,
            languages: draft.languages
          })
        }
      )

      setBrands(previous =>
        previous.map(brand =>
          brand.brand === result.brand
            ? result
            : brand
        )
      )

      setDraft(result)
      setNotice('Settings saved for ' + result.brand + '.')

    } catch (error) {

      setError(errorText(error))

    } finally {

      setSaving(false)
    }
  }


  return (
    <main className="ops-main brand-settings">

      <div className="ops-heading">

        <div>
          <div className="ops-eyebrow">
            <SlidersHorizontal size={16} />
            Agent configuration
          </div>

          <h1>Brand settings</h1>

          <p>Manage the conversation policy for each brand.</p>
        </div>

        <div className="ops-heading-actions">

          <button
            type="button"
            className="ops-button"
            disabled={loading || saving}
            onClick={() => {
              if (discardOkay()) {
                setRevision(value => value + 1)
              }
            }}
          >
            <RefreshCw size={16} />
            Reload
          </button>

          <button
            type="button"
            className="ops-icon-button"
            disabled={saving}
            aria-label="Sign out"
            title="Sign out"
            onClick={() => {
              if (discardOkay()) onLogout()
            }}
          >
            <LogOut size={18} />
          </button>

        </div>

      </div>

      {error && (
        <div className="ops-error" role="alert">
          {error}
        </div>
      )}

      <div className="brand-layout">

        <aside className="brand-panel brand-list">

          <div className="brand-list-heading">
            <h2>Brands</h2>
            <span>{brands.length}</span>
          </div>

          <label className="brand-search">

            <Search size={16} />

            <input
              aria-label="Search brands"
              value={search}
              placeholder="Search brands"
              onChange={event => setSearch(event.target.value)}
            />

          </label>

          <div
            className="brand-list-items"
            aria-busy={loading}
          >

            {loading ? (
              <p className="brand-empty">Loading brands…</p>

            ) : visible.length === 0 ? (

              <p className="brand-empty">
                {brands.length
                  ? 'No matching brands.'
                  : 'No brands yet. Import shipments through the TMS poller first.'}
              </p>

            ) : visible.map(brand => (

              <button
                type="button"
                key={brand.brand}
                className={
                  'brand-item' +
                  (brand.brand === draft?.brand ? ' selected' : '')
                }
                aria-pressed={brand.brand === draft?.brand}
                disabled={saving}
                onClick={() => selectBrand(brand)}
              >

                <span className="brand-avatar">
                  {brand.brand.slice(0, 2).toUpperCase()}
                </span>

                <span className="brand-item-text">

                  <strong>{brand.brand}</strong>

                  <small>
                    {brand.allowed_actions.length} actions ·{' '}
                    {brand.languages.length} languages
                  </small>

                </span>

                <ChevronRight size={16} />

              </button>

            ))}

          </div>

        </aside>

        {draft && !loading ? (

          <form
            className="brand-panel brand-editor"
            onSubmit={save}
          >

            <div className="brand-editor-heading">

              <div>
                <h2>{draft.brand}</h2>
                <p>Conversation policy</p>
              </div>

              <span className={
                'brand-state' + (dirty ? ' dirty' : '')
              }>
                {dirty ? 'Unsaved changes' : 'Saved policy'}
              </span>

            </div>

            <fieldset disabled={saving}>

              <legend>Agent tone</legend>

              <div className="brand-tones">

                {toneOptions.map(option => (

                  <label
                    key={option.value}
                    className={
                      'brand-tone' +
                      (draft.tone === option.value ? ' active' : '')
                    }
                  >

                    <input
                      type="radio"
                      name="tone"
                      checked={draft.tone === option.value}
                      onChange={() => update({
                        tone: option.value
                      })}
                    />

                    <span>
                      <strong>{option.label}</strong>
                      <small>{option.description}</small>
                    </span>

                  </label>

                ))}

              </div>

            </fieldset>

            <fieldset disabled={saving}>

              <legend>Allowed actions</legend>

              <p className="brand-hint">
                The agent cannot offer or write back disabled actions.
              </p>

              <div className="brand-action-list">

                {actionOptions.map(option => (

                  <label
                    className="brand-choice"
                    key={option.value}
                  >

                    <span>
                      <strong>{option.label}</strong>
                      <small>{option.description}</small>
                    </span>

                    <input
                      type="checkbox"
                      checked={
                        draft.allowed_actions.includes(option.value)
                      }
                      onChange={() => toggleAction(option.value)}
                    />

                  </label>

                ))}

              </div>

              {draft.allowed_actions.length === 0 && (
                <p className="brand-warning">
                  No automated delivery actions are enabled.
                  Customers will be directed to support.
                </p>
              )}

            </fieldset>

            <fieldset disabled={saving}>

              <legend>Supported languages</legend>

              <p className="brand-hint">
                Choose at least one language for automated replies.
              </p>

              <div className="brand-languages">

                {languageOptions.map(option => (

                  <label
                    className="brand-language"
                    key={option.value}
                  >

                    <input
                      type="checkbox"
                      checked={draft.languages.includes(option.value)}
                      disabled={
                        draft.languages.length === 1 &&
                        draft.languages.includes(option.value)
                      }
                      onChange={() => toggleLanguage(option.value)}
                    />

                    {option.label}

                  </label>

                ))}

              </div>

              <label className="brand-fallback">

                <span>Fallback language</span>

                <select
                  value={draft.languages[0]}
                  onChange={event =>
                    setFallback(event.target.value as Language)
                  }
                >

                  {draft.languages.map(value => (

                    <option key={value} value={value}>

                      {languageOptions.find(
                        option => option.value === value
                      )?.label}

                    </option>

                  ))}

                </select>

              </label>

              <p className="brand-hint">
                Used if the customer's preferred or detected
                language is not enabled.
              </p>

            </fieldset>

            <div className="brand-safety">

              <ShieldCheck size={22} />

              <div>
                <strong>Safety rules always active</strong>

                <p>
                  STOP opt-out, explicit confirmation before delivery
                  changes, and no promises of refunds or discounts
                  cannot be disabled.
                </p>
              </div>

            </div>

            {notice && (

              <div className="brand-success" role="status">
                <CheckCircle2 size={17} />
                {notice}
              </div>

            )}

            <div className="brand-footer">

              <button
                type="button"
                className="ops-button"
                disabled={saving}
                onClick={() => {
                  setDraft(defaultConfig(draft.brand))
                  setNotice('')
                  setError('')
                }}
              >

                <RotateCcw size={15} />
                Restore defaults

              </button>

              <div>

                <button
                  className="ops-button"
                  type="button"
                  disabled={!dirty || saving}
                  onClick={() => {
                    if (saved) setDraft(saved)
                    setError('')
                    setNotice('')
                  }}
                >
                  Discard
                </button>

                <button
                  className="ops-button filled"
                  type="submit"
                  disabled={!dirty || saving}
                >

                  <Save size={16} />
                  {saving ? 'Saving…' : 'Save settings'}

                </button>

              </div>

            </div>

          </form>

        ) : (

          <section className="brand-panel brand-empty brand-empty-editor">
            {loading
              ? 'Loading brand configuration…'
              : 'Select a brand to configure its agent.'}
          </section>

        )}

      </div>

    </main>
  )
}