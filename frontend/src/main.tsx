import React, { createContext, useCallback, useContext, useEffect, useState } from 'react'
import { createRoot } from 'react-dom/client'
import { BrowserRouter, Link, NavLink, Route, Routes, useLocation, useNavigate, useParams } from 'react-router-dom'
import { Activity, ArrowDownToLine, ArrowLeft, ArrowRight, BarChart3, Check, CheckCircle2, ChevronRight, CircleAlert, ClipboardList, Clock3, FileText, FolderKanban, Globe2, LayoutDashboard, Menu, Moon, Play, Plus, Radio, RefreshCw, Sun, TestTubeDiagonal, X, XCircle } from 'lucide-react'
import { api, dateTime, errorMessage, Project, reportUrl, Run, RunEvent, socketUrl } from './api'
import './style.css'

type Workspace = { projects: Project[]; runs: Run[]; error: string; connected: boolean; refresh: () => Promise<void> }
const WorkspaceContext = createContext<Workspace>(null!)
const useWorkspace = () => useContext(WorkspaceContext)

function WorkspaceProvider({ children }: { children: React.ReactNode }) {
  const [projects, setProjects] = useState<Project[]>([])
  const [runs, setRuns] = useState<Run[]>([])
  const [error, setError] = useState('')
  const [connected, setConnected] = useState(false)
  const refresh = useCallback(async () => {
    try {
      const [p, r] = await Promise.all([api.get<Project[]>('/projects'), api.get<Run[]>('/test-runs')])
      setProjects(p.data); setRuns(r.data); setError(''); setConnected(true)
    } catch (e) { setError(errorMessage(e)); setConnected(false) }
  }, [])
  useEffect(() => { void refresh() }, [refresh])
  return <WorkspaceContext.Provider value={{ projects, runs, error, connected, refresh }}>{children}</WorkspaceContext.Provider>
}

const navigation = [
  { to: '/', label: 'Dashboard', icon: LayoutDashboard },
  { to: '/new', label: 'New test run', icon: Play },
  { to: '/runs', label: 'Run history', icon: ClipboardList },
  { to: '/projects', label: 'Projects', icon: FolderKanban },
  { to: '/reports', label: 'Reports', icon: FileText },
]

function Brand() {
  return <div className="brand"><div className="brand-mark"><Activity size={23} strokeWidth={2.5}/></div><div><strong>TestPilot <span>AI</span></strong><small>QA workspace</small></div></div>
}
function Layout() {
  const { connected, error, refresh } = useWorkspace()
  const [dark, setDark] = useState(() => localStorage.getItem('theme') === 'dark')
  const [menu, setMenu] = useState(false)
  const location = useLocation()
  const current = navigation.find(n => n.to === location.pathname)?.label || 'Run details'
  useEffect(() => { document.documentElement.dataset.theme = dark ? 'dark' : 'light'; localStorage.setItem('theme', dark ? 'dark' : 'light') }, [dark])
  useEffect(() => { setMenu(false) }, [location.pathname])
  return <div className="shell">
    {menu && <button className="scrim" aria-label="Close navigation" onClick={() => setMenu(false)}/>}
    <aside className={`sidebar ${menu ? 'open' : ''}`}>
      <Brand/>
      <div className="nav-caption">WORKSPACE</div>
      <nav>{navigation.map(({ to, label, icon: Icon }) => <NavLink key={to} to={to} end={to === '/'} className={({ isActive }) => `nav-item ${isActive ? 'active' : ''}`}><Icon size={19}/><span>{label}</span></NavLink>)}</nav>
      <div className="sidebar-bottom"><div className="workspace-icon"><TestTubeDiagonal size={19}/></div><div><b>QA workspace</b><small>Local environment</small></div></div>
    </aside>
    <div className="main"><header className="topbar"><div className="crumb"><button className="icon-button mobile" onClick={() => setMenu(true)} aria-label="Open navigation"><Menu size={20}/></button><span>Workspace</span><ChevronRight size={15}/><b>{current}</b></div>
      <div className="header-actions"><span className={`connection ${connected ? 'online' : ''}`}><i/>{connected ? 'API connected' : 'API offline'}</span><button className="icon-button" onClick={() => setDark(!dark)} aria-label="Toggle color theme">{dark ? <Sun size={19}/> : <Moon size={19}/>}</button></div></header>
      <main className="content">{error && <div className="alert"><CircleAlert size={18}/><span>{error}</span><button onClick={() => void refresh()}>Retry</button></div>}
        <Routes><Route path="/" element={<Dashboard/>}/><Route path="/new" element={<NewRun/>}/><Route path="/runs" element={<History/>}/><Route path="/runs/:id" element={<RunDetail/>}/><Route path="/projects" element={<Projects/>}/><Route path="/reports" element={<Reports/>}/><Route path="*" element={<Empty title="Page not found" text="Return to the dashboard to continue."/>}/></Routes>
      </main></div></div>
}

function PageTitle({ eyebrow, title, text, action }: { eyebrow?: string; title: string; text: string; action?: React.ReactNode }) {
  return <div className="page-title"><div>{eyebrow && <div className="eyebrow">{eyebrow}</div>}<h1>{title}</h1><p>{text}</p></div>{action}</div>
}
function NewButton() { return <Link className="button primary" to="/new"><Plus size={17}/> New test run</Link> }
function Empty({ title, text, action }: { title: string; text: string; action?: React.ReactNode }) {
  return <div className="empty"><div className="empty-icon"><ClipboardList size={24}/></div><h3>{title}</h3><p>{text}</p>{action}</div>
}
function Badge({ status }: { status: string }) {
  const s = status.toLowerCase()
  return <span className={`badge ${['completed', 'passed'].includes(s) ? 'good' : ['failed', 'error'].includes(s) ? 'bad' : ['running', 'queued'].includes(s) ? 'working' : 'neutral'}`}><i/>{status}</span>
}
function RunTable({ runs }: { runs: Run[] }) {
  const { projects } = useWorkspace()
  if (!runs.length) return <Empty title="No test runs yet" text="Start a test run to see execution results here." action={<NewButton/>}/>
  return <div className="table-scroll"><table><thead><tr><th>Test run</th><th>Project</th><th>Status</th><th>Created</th><th/></tr></thead><tbody>{runs.map(r => <tr key={r.id}><td><Link className="run-link" to={`/runs/${r.id}`}><span className="table-icon"><Activity size={16}/></span><span>Run {r.id.slice(0, 8)}</span></Link></td><td>{projects.find(p => p.id === r.project_id)?.name || 'Project'}</td><td><Badge status={r.status}/></td><td className="muted">{dateTime(r.created_at)}</td><td><Link className="arrow-link" to={`/runs/${r.id}`} aria-label="Open run"><ChevronRight size={18}/></Link></td></tr>)}</tbody></table></div>
}

function Dashboard() {
  const { runs, projects, refresh } = useWorkspace()
  const counts = runs.reduce((a, r) => { const c = r.state?.evaluation?.counts || {}; a.passed += c.PASSED || 0; a.failed += c.FAILED || 0; return a }, { passed: 0, failed: 0 })
  const total = counts.passed + counts.failed
  const metrics = [
    { label: 'Test runs', value: runs.length, icon: Activity, color: 'blue', detail: 'Recorded executions' },
    { label: 'Passed tests', value: counts.passed, icon: CheckCircle2, color: 'green', detail: 'Successful assertions' },
    { label: 'Failed tests', value: counts.failed, icon: XCircle, color: 'red', detail: 'Require review' },
    { label: 'Pass rate', value: total ? `${Math.round(counts.passed / total * 100)}%` : '—', icon: BarChart3, color: 'violet', detail: 'Passed / evaluated tests' },
  ]
  const days = Array.from({ length: 7 }, (_, i) => { const d = new Date(); d.setDate(d.getDate() - (6 - i)); return { date: d, count: runs.filter(r => new Date(r.created_at).toDateString() === d.toDateString()).length } })
  const max = Math.max(1, ...days.map(d => d.count))
  return <><PageTitle eyebrow="OVERVIEW" title="QA dashboard" text="Monitor test activity and track quality across your projects." action={<NewButton/>}/>
    <div className="metrics">{metrics.map(({ label, value, icon: Icon, color, detail }) => <div className="metric" key={label}><div className={`metric-icon ${color}`}><Icon size={20}/></div><span className="metric-label">{label}</span><strong>{value}</strong><small>{detail}</small></div>)}</div>
    <div className="overview-grid"><section className="panel"><div className="panel-head"><div><h2>Execution activity</h2><p>Test runs over the last 7 days</p></div><span className="pill"><Clock3 size={14}/> 7 days</span></div>
      <div className="chart">{days.map((d, i) => <div className="chart-column" key={i}><div className="bar-space"><div className="bar" style={{ height: `${d.count / max * 100}%` }} title={`${d.count} runs`}/></div><span>{d.date.toLocaleDateString(undefined, { weekday: 'short' })}</span></div>)}</div></section>
      <section className="panel project-summary"><div className="panel-head"><div><h2>Projects</h2><p>Connected test targets</p></div><div className="metric-icon blue"><Globe2 size={19}/></div></div><strong className="summary-number">{projects.length}</strong><div className="summary-list">{projects.slice(0, 3).map(p => <div key={p.id}><span className="dot"/>{p.name}</div>)}{!projects.length && <p>No projects connected yet.</p>}</div><Link className="text-link" to="/projects">View projects <ArrowRight size={15}/></Link></section></div>
    <section className="panel table-panel"><div className="panel-head"><div><h2>Recent runs</h2><p>Latest test executions across projects</p></div><button className="icon-button" onClick={() => void refresh()} aria-label="Refresh runs"><RefreshCw size={17}/></button></div><RunTable runs={runs.slice(0, 5)}/></section></>
}

function NewRun() {
  const { projects, refresh } = useWorkspace()
  const navigate = useNavigate()
  const [projectId, setProjectId] = useState('')
  const [name, setName] = useState('')
  const [url, setUrl] = useState('')
  const [instructions, setInstructions] = useState('')
  const [retries, setRetries] = useState(0)
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  async function submit(e: React.FormEvent) {
    e.preventDefault(); setBusy(true); setError('')
    try {
      let id = projectId
      if (!id) { const p = await api.post<Project>('/projects', { name, website_url: url }); id = p.data.id; setProjectId(id); await refresh() }
      const r = await api.post<{ run_id: string }>('/test-runs', { project_id: id, instructions, error_retries: retries })
      await refresh(); navigate(`/runs/${r.data.run_id}`)
    } catch (err) { setError(errorMessage(err)) } finally { setBusy(false) }
  }
  return <><PageTitle eyebrow="EXECUTION" title="New test run" text="Choose a target and describe the behavior you want to verify."/>
    <form className="panel form-panel" onSubmit={submit}><div className="panel-head"><div><h2>Run configuration</h2><p>Set up a functional QA execution.</p></div><div className="metric-icon blue"><Play size={19}/></div></div>
      {error && <div className="alert">{error}</div>}
      <label>Project<select value={projectId} onChange={e => setProjectId(e.target.value)}><option value="">Create a new project</option>{projects.map(p => <option key={p.id} value={p.id}>{p.name}</option>)}</select></label>
      {projectId ? <div className="hint"><Globe2 size={16}/> {projects.find(p => p.id === projectId)?.website_url}</div> : <div className="field-grid"><label>Project name<input required maxLength={200} value={name} onChange={e => setName(e.target.value)} placeholder="Storefront"/></label><label>Website URL<input required type="url" value={url} onChange={e => setUrl(e.target.value)} placeholder="https://example.com"/></label></div>}
      <label>Test instructions<textarea required maxLength={4000} rows={6} value={instructions} onChange={e => setInstructions(e.target.value)} placeholder="Describe the user flow, expected behavior, and validation cases…"/></label>
      <label>Browser error retries<select value={retries} onChange={e => setRetries(Number(e.target.value))}><option value={0}>No retries</option><option value={1}>1 retry</option><option value={2}>2 retries</option></select></label>
      <p className="hint">Retries repeat the entire test case. Enable only when repeated interactions are acceptable.</p>
      <div className="form-actions"><Link className="button secondary" to="/runs">Cancel</Link><button className="button primary" disabled={busy}><Play size={16}/> {busy ? 'Starting…' : 'Start testing'}</button></div>
    </form></>
}

function History() {
  const { runs, refresh } = useWorkspace()
  const [filter, setFilter] = useState('all')
  const [search, setSearch] = useState('')
  const filtered = runs.filter(r => (filter === 'all' || r.status === filter) && `${r.id} ${r.instructions}`.toLowerCase().includes(search.toLowerCase()))
  return <><PageTitle eyebrow="WORKSPACE" title="Run history" text="Browse previous executions and inspect their results." action={<NewButton/>}/>
    <section className="panel table-panel"><div className="panel-head"><div><h2>All runs</h2><p>{filtered.length} matching runs</p></div><button className="icon-button" onClick={() => void refresh()} aria-label="Refresh"><RefreshCw size={17}/></button></div>
      <div className="filters"><input aria-label="Search runs" placeholder="Search runs…" value={search} onChange={e => setSearch(e.target.value)}/><select aria-label="Filter by status" value={filter} onChange={e => setFilter(e.target.value)}><option value="all">All statuses</option>{['queued', 'running', 'completed', 'failed', 'cancelled'].map(s => <option key={s}>{s}</option>)}</select></div>
      <RunTable runs={filtered}/></section></>
}

function Projects() {
  const { projects, refresh } = useWorkspace()
  const [name, setName] = useState(''); const [url, setUrl] = useState('')
  const [error, setError] = useState(''); const [busy, setBusy] = useState(false)
  async function submit(e: React.FormEvent) {
    e.preventDefault(); setBusy(true); setError('')
    try { await api.post('/projects', { name, website_url: url }); setName(''); setUrl(''); await refresh() }
    catch (err) { setError(errorMessage(err)) } finally { setBusy(false) }
  }
  return <><PageTitle eyebrow="WORKSPACE" title="Projects" text="Manage the websites connected to your QA workspace."/>
    <div className="split"><section className="panel"><div className="panel-head"><div><h2>Connected projects</h2><p>{projects.length} projects</p></div></div>
      {projects.length ? <div className="project-list">{projects.map(p => <div className="project-row" key={p.id}><div className="metric-icon blue"><Globe2 size={19}/></div><div><b>{p.name}</b><p>{p.website_url}</p></div></div>)}</div> : <Empty title="No projects yet" text="Add a website to create your first project."/>}</section>
      <form className="panel form-panel" onSubmit={submit}><h2>Add project</h2>{error && <div className="alert">{error}</div>}<label>Project name<input required value={name} maxLength={200} onChange={e => setName(e.target.value)} placeholder="Customer portal"/></label><label>Website URL<input required type="url" value={url} onChange={e => setUrl(e.target.value)} placeholder="https://example.com"/></label><button className="button primary" disabled={busy}><Plus size={16}/> {busy ? 'Adding…' : 'Add project'}</button></form></div></>
}

function Reports() {
  const { runs } = useWorkspace()
  const completed = runs.filter(r => r.status === 'completed')
  return <><PageTitle eyebrow="ANALYSIS" title="Reports" text="Download reports from completed test runs."/>
    <section className="panel"><div className="panel-head"><div><h2>Available reports</h2><p>{completed.length} completed runs</p></div></div>
      {completed.length ? completed.map(r => <div className="report-row" key={r.id}><div className="metric-icon violet"><FileText size={18}/></div><div className="grow"><Link className="run-link" to={`/runs/${r.id}`}>Run {r.id.slice(0, 8)}</Link><p>{dateTime(r.created_at)}</p></div><Downloads id={r.id}/></div>) : <Empty title="No reports available" text="Reports appear when a test run completes." action={<NewButton/>}/>}</section></>
}
function Downloads({ id }: { id: string }) {
  return <div className="download-actions">{(['html', 'pdf'] as const).map(f => <a key={f} className="button secondary" href={reportUrl(id, f)} download><ArrowDownToLine size={15}/> {f.toUpperCase()}</a>)}</div>
}

function RunDetail() {
  const { id = '' } = useParams()
  const { refresh } = useWorkspace()
  const [run, setRun] = useState<Run | null>(null)
  const [events, setEvents] = useState<RunEvent[]>([])
  const [error, setError] = useState('')
  const [live, setLive] = useState(false)
  const load = useCallback(async () => { try { const r = await api.get<Run>(`/test-runs/${id}`); setRun(r.data); setError('') } catch (e) { setError(errorMessage(e)) } }, [id])
  useEffect(() => {
    setRun(null); setEvents([]); void load()
    const socket = new WebSocket(socketUrl(id))
    socket.onopen = () => setLive(true)
    socket.onmessage = e => { try { const event = JSON.parse(e.data) as RunEvent; setEvents(prev => [...prev, event]); if (['completed', 'failed', 'cancelled'].includes(event.kind)) { void load(); void refresh() } } catch { /* Ignore malformed events */ } }
    socket.onclose = () => { setLive(false); void load() }
    socket.onerror = () => setLive(false)
    const timer = window.setInterval(() => void load(), 5000)
    return () => { window.clearInterval(timer); socket.onclose = null; socket.close() }
  }, [id, load, refresh])
  async function cancel() { try { await api.post(`/test-runs/${id}/cancel`); await load() } catch (e) { setError(errorMessage(e)) } }
  if (error && !run) return <div className="alert">{error}</div>
  if (!run) return <p className="muted">Loading run…</p>
  const results = run.state?.results || []
  const findings = run.state?.evaluation?.findings || []
  const latest = [...events].reverse().find(e => e.kind === 'progress')
  const active = ['queued', 'running'].includes(run.status)
  const progress = latest?.payload.total_cases ? Math.round((latest.payload.completed_cases || 0) / latest.payload.total_cases * 100) : 0
  return <><Link className="back-link" to="/runs"><ArrowLeft size={16}/> Run history</Link>
    <PageTitle eyebrow="RUN DETAILS" title={`Run ${id.slice(0, 8)}`} text={dateTime(run.created_at)} action={<Badge status={run.status}/>}/>
    {error && <div className="alert">{error}</div>}
    <section className="panel"><div className="panel-head"><div><h2>Execution overview</h2><p>{run.instructions}</p></div>{active && <button className="button secondary" onClick={() => void cancel()}><X size={16}/> Cancel</button>}{run.status === 'completed' && <Downloads id={id}/>}</div>
      {active && <div className="progress-block"><div className="progress-label"><span>{latest?.payload.stage || run.status}</span><span>{progress}%</span></div><div className="progress-track"><div style={{ width: `${progress}%` }}/></div></div>}
      {results.length > 0 && <div className="table-scroll"><table><thead><tr><th>Test case</th><th>Status</th><th>Duration</th></tr></thead><tbody>{results.map((r, i) => <tr key={i}><td>{r.name}</td><td><Badge status={r.status}/></td><td>{(r.duration_ms / 1000).toFixed(2)}s</td></tr>)}</tbody></table></div>}
    </section>
    {findings.length > 0 && <section className="panel spaced"><div className="panel-head"><div><h2>Findings</h2><p>Review failure evidence and reproduction steps.</p></div></div>{findings.map((f, i) => <details className="finding" key={i}><summary>{f.name} <span className="pill">{f.classification}</span></summary><p><b>Expected</b> {f.expected}</p><p><b>Actual</b> {f.actual}</p><ol>{f.steps.map((s, j) => <li key={j}>{s}</li>)}</ol>{f.screenshot && <img className="evidence" alt="Failure screenshot" src={`/api/v1/evidence/${f.screenshot.replace('.png', '')}`}/>}<pre>{f.console_errors.join('\n')}</pre></details>)}</section>}
    <section className="panel spaced"><div className="panel-head"><div><h2>Execution events</h2><p>Live progress and recorded stages</p></div><span className="pill"><Radio size={14}/> {live ? 'Live' : 'Disconnected'}</span></div>
      {events.length ? <div className="event-list">{events.map(e => <div key={e.id}><Check size={15}/><b>{e.payload.stage || e.kind}</b><span>{dateTime(e.created_at)}</span></div>)}</div> : <p className="muted">Waiting for execution events.</p>}</section></>
}

createRoot(document.getElementById('root')!).render(<React.StrictMode><BrowserRouter><WorkspaceProvider><Layout/></WorkspaceProvider></BrowserRouter></React.StrictMode>)
