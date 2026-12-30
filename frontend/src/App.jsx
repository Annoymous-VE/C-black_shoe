import { useEffect, useRef, useState } from 'react'

const STEPS = [
  { key: 'search', label: 'Search', hint: 'Map data' },
  { key: 'dedupe', label: 'Skip repeats', hint: 'Already in sheet' },
  { key: 'qualify', label: 'Suitable?', hint: 'Weak website' },
  { key: 'verify', label: 'Verify phone', hint: 'Google Maps' },
  { key: 'save', label: 'Save', hint: 'Lead sheet' },
]

const fmtPhone = p => {
  const m = /^\+1(\d{3})(\d{3})(\d{4})$/.exec(p || '')
  return m ? `(${m[1]}) ${m[2]}-${m[3]}` : p
}
const shortUrl = u => (u || '').replace(/^https?:\/\/(www\.)?/, '').replace(/\/$/, '')

// Backend address: empty when the UI is served by the backend itself (same origin),
// or the backend's URL (VITE_API_URL) when the UI is deployed on its own.
const API = (import.meta.env.VITE_API_URL || '').replace(/\/$/, '')

async function getJSON(path) {
  const url = API + path
  const r = await fetch(url)
  if (!r.ok) throw new Error(`${url}: ${r.status}`)
  return r.json()
}

export default function App() {
  const [groups, setGroups] = useState({})
  const [trade, setTrade] = useState('Roofer')
  const [city, setCity] = useState('Orlando, FL')
  const [want, setWant] = useState(5)

  const [running, setRunning] = useState(false)
  const [step, setStep] = useState(-1) // index into STEPS; 5 = finished
  const [stats, setStats] = useState(null)
  const [log, setLog] = useState([])
  const [rows, setRows] = useState([])
  const [error, setError] = useState('')

  const [tab, setTab] = useState('run')
  const [sheet, setSheet] = useState([])
  const [history, setHistory] = useState([])
  const esRef = useRef(null)

  const refresh = () => {
    getJSON('/leads').then(setSheet).catch(() => {})
    getJSON('/history').then(setHistory).catch(() => {})
  }
  useEffect(() => {
    getJSON('/trade-groups').then(setGroups).catch(e => setError(`Can't reach the server (${e.message}). Is it running?`))
    refresh()
    return () => esRef.current?.close()
  }, [])

  function start(e) {
    e.preventDefault()
    if (running) return
    setRunning(true); setError(''); setRows([]); setLog([]); setTab('run')
    setStats({ found: 0, duplicates: 0, rejected: 0, saved: 0 }); setStep(0)
    const q = new URLSearchParams({ trade, city, want })
    const es = new EventSource(`${API}/run?${q}`)
    esRef.current = es
    const addLog = (text, kind = '') => setLog(l => [...l, { text, kind }])

    es.onmessage = m => {
      const ev = JSON.parse(m.data)
      if (ev.type === 'log') {
        addLog(ev.msg)
        if (ev.msg.startsWith('Found')) {
          const n = Number(ev.msg.match(/\d+/)?.[0] || 0)
          setStats(s => ({ ...s, found: n })); setStep(1)
        }
        if (ev.msg.startsWith('Skipped')) {
          const [a = 0, b = 0] = (ev.msg.match(/\d+/g) || []).map(Number)
          setStats(s => ({ ...s, duplicates: a + b })); setStep(2)
        }
      } else if (ev.type === 'skip') {
        addLog(`Skipped ${ev.name}: ${ev.why}`, 'muted')
        setStats(s => ({ ...s, rejected: s.rejected + 1 })); setStep(3)
      } else if (ev.type === 'lead') {
        addLog(`Saved ${ev.row.Business}`, 'good')
        setRows(r => [...r, ev.row])
        setStats(s => ({ ...s, saved: s.saved + 1 })); setStep(4)
      } else if (ev.type === 'done') {
        setStats(ev.stats); setStep(5); finish()
      } else if (ev.type === 'error') {
        setError(ev.msg); finish()
      }
    }
    es.onerror = () => { setError('Lost connection to the server.'); finish() }
    function finish() { es.close(); setRunning(false); refresh() }
  }

  const reuse = h => { setTrade(h.trade); setCity(h.city); window.scrollTo({ top: 0, behavior: 'smooth' }) }

  return (
    <div className="page">
      <header>
        <h1>Lead Finder</h1>
        <p>Finds local trade businesses with a weak or missing website, verifies their phone number, and adds only new ones to the lead sheet.</p>
      </header>

      <form className="card form" onSubmit={start}>
        <label>
          <span>Trade</span>
          <select value={trade} onChange={e => setTrade(e.target.value)} disabled={running}>
            {Object.entries(groups).map(([g, trades]) => (
              <optgroup key={g} label={g}>
                {trades.map(t => <option key={t} value={t}>{t}</option>)}
              </optgroup>
            ))}
          </select>
        </label>
        <label className="grow">
          <span>City</span>
          <input value={city} onChange={e => setCity(e.target.value)} placeholder="e.g. Orlando, FL" required disabled={running} />
        </label>
        <label className="narrow">
          <span>New leads</span>
          <input type="number" min="1" max="50" value={want} onChange={e => setWant(e.target.value)} disabled={running} />
        </label>
        <button type="submit" disabled={running || !Object.keys(groups).length}>
          {running ? <><span className="spinner" /> Running…</> : 'Find leads'}
        </button>
      </form>

      {error && <div className="alert">{error}</div>}

      {step >= 0 && (
        <section className="card">
          <ol className="steps">
            {STEPS.map((s, i) => {
              const state = step === 5 || i < step ? 'done' : i === step ? 'active' : ''
              return (
                <li key={s.key} className={state}>
                  <span className="dot">{state === 'done' ? '✓' : i + 1}</span>
                  <b>{s.label}</b><small>{s.hint}</small>
                </li>
              )
            })}
          </ol>
          <div className="stats">
            <Stat n={stats?.found} label="Businesses found" />
            <Stat n={stats?.duplicates} label="Skipped: repeats" />
            <Stat n={stats?.rejected} label="Not suitable" />
            <Stat n={stats?.saved} label="New leads saved" accent />
          </div>
          {log.length > 0 && (
            <details className="log">
              <summary>Activity ({log.length})</summary>
              <ul>{log.map((l, i) => <li key={i} className={l.kind}>{l.text}</li>)}</ul>
            </details>
          )}
        </section>
      )}

      <nav className="tabs">
        <button className={tab === 'run' ? 'on' : ''} onClick={() => setTab('run')}>This run <em>{rows.length}</em></button>
        <button className={tab === 'sheet' ? 'on' : ''} onClick={() => setTab('sheet')}>Lead sheet <em>{sheet.length}</em></button>
        <button className={tab === 'history' ? 'on' : ''} onClick={() => setTab('history')}>Search history <em>{history.length}</em></button>
        <a className="download" href={`${API}/leads.csv`}>Download sheet (CSV)</a>
      </nav>

      <section className="card flush">
        {tab === 'run' && <LeadTable rows={rows} empty={running ? 'Looking for leads…' : 'Run a search to see new leads here.'} />}
        {tab === 'sheet' && <LeadTable rows={sheet} showTrade empty="The sheet is empty." />}
        {tab === 'history' && <History rows={history} onReuse={reuse} />}
      </section>
    </div>
  )
}

function Stat({ n, label, accent }) {
  return <div className={`stat ${accent ? 'accent' : ''}`}><b>{n ?? '–'}</b><span>{label}</span></div>
}

function StatusPill({ status }) {
  const ok = status.startsWith('Verified')
  const m = /^([^(;]+)\s*(?:\((.*)\))?/.exec(status)
  return (
    <>
      <span className={`pill ${ok ? 'ok' : 'warn'}`}>{(m?.[1] || status).trim()}</span>
      {m?.[2] && <small className="note">{m[2]}</small>}
    </>
  )
}

function LeadTable({ rows, showTrade, empty }) {
  if (!rows.length) return <p className="empty">{empty}</p>
  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Business</th>{showTrade && <th>Trade</th>}<th>City</th><th>Phone</th>
            <th>Phone status</th><th>Website</th><th>Why chosen</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((r, i) => (
            <tr key={`${r.Phone}-${i}`}>
              <td className="strong">{r.Business}</td>
              {showTrade && <td>{r.Trade}</td>}
              <td>{r.City}</td>
              <td className="mono">
                <a href={`tel:${r.Phone}`}>{fmtPhone(r.Phone)}</a>
                {r['Other Phone'] && <small className="note">other: {fmtPhone(r['Other Phone'])}</small>}
              </td>
              <td><StatusPill status={r['Phone Status'] || ''} /></td>
              <td>{r.Website ? <a href={r.Website} target="_blank" rel="noreferrer">{shortUrl(r.Website)}</a> : <span className="dim">—</span>}</td>
              <td>{r['Why Chosen']}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}

function History({ rows, onReuse }) {
  if (!rows.length) return <p className="empty">No searches yet.</p>
  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr><th>Trade</th><th>City</th><th>Runs</th><th>Leads saved</th><th>Left to check</th><th>Last run</th><th /></tr>
        </thead>
        <tbody>
          {rows.map(h => (
            <tr key={`${h.trade}|${h.city}`}>
              <td className="strong">{h.trade}</td>
              <td>{h.city}</td>
              <td>{h.runs}</td>
              <td>{h.saved}</td>
              <td>{h.remaining > 0 ? h.remaining : <span className="pill warn">Used up</span>}</td>
              <td className="dim">{h.last_run}</td>
              <td>{h.remaining > 0 && <button className="link" onClick={() => onReuse(h)}>Run again</button>}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  )
}
