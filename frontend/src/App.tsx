import { useEffect, useState } from 'react'
import type { FormEvent } from 'react'

import {
  ArrowRight,
  BarChart3,
  FlaskConical,
  LayoutDashboard,
  LockKeyhole,
  MessageCircle,
  Settings,
  Truck
} from 'lucide-react'

import CustomerChat from './CustomerChat'
import OpsDashboard from './OpsDashboard'
import BrandSettings from './BrandSettings'
import AnalyticsDashboard from './AnalyticsDashboard'
import DemoCreator from './DemoCreator'

import './App.css'

function App() {

  const [hash, setHash] =
    useState(window.location.hash)

  const [link, setLink] = useState('')

  const [error, setError] = useState('')

  const [token, setToken] = useState('')

  const conversationId = hash.match(
    /^#\/chat\/([a-f0-9]{32})$/i
  )?.[1]?.toLowerCase() ?? ''

  const settingsPage = hash === '#/brands'

  const analyticsPage = hash === '#/analytics'

  const demoPage = hash === '#/demo'

  const customerPage =
    hash === '#/customer' ||
    hash.startsWith('#/chat')

  useEffect(() => {

    const handleHash = () =>
      setHash(window.location.hash)

    window.addEventListener(
      'hashchange',
      handleHash
    )

    return () =>
      window.removeEventListener(
        'hashchange',
        handleHash
      )

  }, [])

  function openConversation(
    event: FormEvent<HTMLFormElement>
  ) {

    event.preventDefault()

    const match = link.trim().match(
      /(?:^|\/chat\/)([a-f0-9]{32})$/i
    )

    if (!match) {

      setError(
        'Enter a valid private conversation ID or chat link.'
      )

      return
    }

    setError('')

    window.location.hash =
      '#/chat/' + match[1].toLowerCase()
  }

  return (

    <div className="app-shell">

      <header className={
        'site-header' +
        (conversationId ? '' : ' with-navigation')
      }>

        <a
          className="brand"
          href={customerPage ? '#/customer' : '#/ops'}
          aria-label="Dellivery Rescue home"
        >

          <span className="brand-mark">
            <Truck size={24} strokeWidth={2.3} />
          </span>

          <span>

            <span className="brand-name">
              dellivery<span>.</span>
            </span>

            <span className="brand-subtitle">
              NDR RESCUE
            </span>

          </span>

        </a>

        {conversationId ? (

          <div className="header-section">

            <MessageCircle size={17} />
            Customer support

          </div>

        ) : (

          <nav
            className="rescue-nav"
            aria-label="Main navigation"
          >

            <a
              className={
                !customerPage &&
                !settingsPage &&
                !analyticsPage &&
                !demoPage
                  ? 'active'
                  : ''
              }
              href="#/ops"
            >
              <LayoutDashboard size={16} />
              Operations
            </a>

            <a
              className={analyticsPage ? 'active' : ''}
              href="#/analytics"
            >
              <BarChart3 size={16} />
              Analytics
            </a>

            <a
              className={demoPage ? 'active' : ''}
              href="#/demo"
            >
              <FlaskConical size={16} />
              Demo
            </a>

            <a
              className={settingsPage ? 'active' : ''}
              href="#/brands"
            >
              <Settings size={16} />
              Brand settings
            </a>

            <a
              className={customerPage ? 'active' : ''}
              href="#/customer"
            >
              <MessageCircle size={16} />
              Customer chat
            </a>

          </nav>

        )}

      </header>

      {conversationId ? (

        <CustomerChat
          key={conversationId}
          conversationId={conversationId}
          onBack={() => {
            window.location.hash = '#/customer'
          }}
        />

      ) : customerPage ? (

        <main className="access-page">

          <section className="access-card">

            <div className="access-icon">
              <MessageCircle size={30} />
            </div>

            <h1>
              Let's get your delivery back on track.
            </h1>

            <p>
              Open the private conversation link from
              your delivery notification to reschedule,
              correct your address or get support.
            </p>

            <form
              className="access-form"
              onSubmit={openConversation}
            >

              <label htmlFor="conversation-link">
                Conversation ID or chat link
              </label>

              <input
                id="conversation-link"
                value={link}
                onChange={event =>
                  setLink(event.target.value)
                }
                placeholder="Paste your private link"
                autoComplete="off"
                required
              />

              {error && (

                <p className="inline-error" role="alert">
                  {error}
                </p>

              )}

              <button
                type="submit"
                className="primary-button"
              >
                Open conversation
                <ArrowRight size={18} />
              </button>

            </form>

            <div className="privacy-note">

              <LockKeyhole size={15} />
              Keep your private conversation link secure.

            </div>

          </section>

        </main>

      ) : demoPage && token ? (

        <DemoCreator
          token={token}
          onLogout={() => setToken('')}
        />

      ) : analyticsPage && token ? (

        <AnalyticsDashboard
          token={token}
          onLogout={() => setToken('')}
        />

      ) : settingsPage && token ? (

        <BrandSettings
          token={token}
          onLogout={() => setToken('')}
        />

      ) : (

        <OpsDashboard
          token={token}
          onToken={setToken}
        />

      )}

    </div>
  )
}

export default App