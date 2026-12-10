import { Suspense, lazy, useCallback, useEffect, useState } from 'react'
import {
  Activity,
  AlertTriangle,
  BarChart3,
  Box,
  CalendarClock,
  CheckCircle2,
  Cpu,
  FlaskConical,
  Gauge,
  Loader2,
  Play,
  RefreshCw,
  Sun,
  TrendingUp,
  XCircle,
  Zap,
} from 'lucide-react'
import {
  Area,
  AreaChart,
  Bar,
  BarChart,
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { api, Building, SourceType, WasteAlert } from './services/api'
import { CombedInfoPanel } from './components/CombedInfoPanel'
import { ClassroomTimetablePanel } from './components/ClassroomTimetablePanel'
import { LiveDemoPanel } from './components/LiveDemoPanel'

const DigitalCampusTwin3D = lazy(() => import('./components/DigitalCampusTwin3D'))

type Tab =
  | 'overview'
  | 'appliances'
  | 'validation'
  | 'alerts'
  | 'timetable'
  | 'forecast'
  | 'optimisation'
  | 'experiments'
  | 'twin'
  | 'demo'

const TABS: { id: Tab; label: string; subtitle: string; icon: any }[] = [
  { id: 'overview', label: 'Overview', subtitle: 'Building aggregate meter & solar balance', icon: Activity },
  { id: 'appliances', label: 'Appliance Monitoring', subtitle: 'Aggregate-only NILM category disaggregation', icon: Cpu },
  { id: 'validation', label: 'Ground-Truth Validation', subtitle: 'Isolated submeter accuracy verification', icon: BarChart3 },
  { id: 'alerts', label: 'Waste Detection', subtitle: 'Evidence-backed anomaly & wastage queue', icon: AlertTriangle },
  { id: 'timetable', label: 'Classroom Timetable', subtitle: '4-classroom schedules & timetable waste rules (09:00–17:00 IST)', icon: CalendarClock },
  { id: 'forecast', label: 'Demand Forecasting', subtitle: 'Next-day hourly load predictions & error', icon: TrendingUp },
  { id: 'optimisation', label: 'Solar Optimisation', subtitle: 'OR-Tools advisory flexible-load scheduling', icon: Sun },
  { id: 'experiments', label: 'Experiment Results', subtitle: 'Reproducible public & benchmark runs', icon: FlaskConical },
  { id: 'twin', label: '3D Digital Twin', subtitle: 'Interactive campus simulator & 3D visualisation', icon: Box },
  { id: 'demo', label: 'Live Demo', subtitle: 'URJASETU 9-step deterministic campus walkthrough', icon: Play },
]

export default function App() {
  const [tab, setTab] = useState<Tab>('overview')
  const [demoAutoStart, setDemoAutoStart] = useState<boolean>(false)
  const [buildings, setBuildings] = useState<Building[]>([])
  const [selectedCode, setSelectedCode] = useState<string>('computer_lab')
  const [sourceType, setSourceType] = useState<SourceType>('simulated')

  const [loading, setLoading] = useState<boolean>(false)
  const [error, setError] = useState<string | null>(null)
  const [lastUpdated, setLastUpdated] = useState<string>('--:--:--')

  const [overview, setOverview] = useState<any>(null)
  const [nilmData, setNilmData] = useState<any[]>([])
  const [validation, setValidation] = useState<any>(null)
  const [alerts, setAlerts] = useState<WasteAlert[]>([])
  const [forecast, setForecast] = useState<any>(null)
  const [optResult, setOptResult] = useState<any>(null)
  const [experiments, setExperiments] = useState<any[]>([])
  const [requiredHours, setRequiredHours] = useState<number>(2)
  const [nilmModel, setNilmModel] = useState<'auto' | 'seq2point' | 'fhmm' | 'threshold'>('auto')
  const [nilmStatus, setNilmStatus] = useState<any>(null)
  const [runningNilm, setRunningNilm] = useState<boolean>(false)

  useEffect(() => {
    api
      .getBuildings()
      .then((data) => {
        if (data.length > 0) setBuildings(data)
      })
      .catch((err) => setError(err instanceof Error ? err.message : 'Failed to load buildings'))
    api
      .getExperiments()
      .then((res) => setExperiments(res.experiments ?? []))
      .catch(() => {})
    api
      .getNilmStatus()
      .then((st) => setNilmStatus(st))
      .catch(() => {})
  }, [])

  const effectiveNilmModel: string =
    nilmModel === 'auto'
      ? (nilmStatus?.preferred_models?.[sourceType] ?? (sourceType === 'combed' ? 'seq2point' : 'fhmm'))
      : nilmModel

  const fetchBuildingAnalytics = useCallback(() => {
    setLoading(true)
    setError(null)
    return Promise.all([
      api.getOverview(selectedCode, sourceType),
      api.getNilm(selectedCode, sourceType, effectiveNilmModel),
      api.getValidation(selectedCode, sourceType, effectiveNilmModel),
      api.getAlerts(selectedCode),
      api.getForecast(selectedCode, sourceType),
    ])
      .then(([ov, nilm, val, al, fc]) => {
        setOverview(ov)
        setNilmData(nilm)
        setValidation(val)
        setAlerts(al)
        setForecast(fc)
        setLastUpdated(new Date().toLocaleTimeString())
      })
      .catch((err) => {
        setError(err instanceof Error ? err.message : 'Failed to fetch building analytics')
      })
      .finally(() => {
        setLoading(false)
      })
  }, [selectedCode, sourceType, effectiveNilmModel])

  const handleRunNilm = async () => {
    setRunningNilm(true)
    setError(null)
    try {
      await api.runNilm(selectedCode, sourceType, effectiveNilmModel)
      await fetchBuildingAnalytics()
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to run NILM inference')
    } finally {
      setRunningNilm(false)
    }
  }

  useEffect(() => {
    fetchBuildingAnalytics()
  }, [fetchBuildingAnalytics])

  const handleAlertAction = async (id: number, status: 'confirmed' | 'rejected') => {
    try {
      const updated = await api.updateAlert(id, status)
      setAlerts((prev) => prev.map((a) => (a.id === id ? updated : a)))
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Failed to update alert')
    }
  }

  const runSolarOptimisation = async () => {
    setError(null)
    try {
      const today = new Date().toISOString().slice(0, 10)
      const res = await api.runOptimisation({
        building_code: selectedCode,
        target_date: today,
        appliance_name: 'Water Pump A',
        required_hours: requiredHours,
        allowed_start_hour: 6,
        allowed_end_hour: 22,
      })
      setOptResult(res)
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Optimisation failed')
    }
  }

  const activeTabMeta = TABS.find((t) => t.id === tab) ?? TABS[0]
  const pendingAlertsCount = alerts.filter((a) => a.status === 'pending_confirmation').length
  const combedNilmExp = experiments.find((e) => e?.experiment_type === 'nilm' && String(e?.dataset_name || '').includes('COMBED'))

  return (
    <div className="min-h-screen bg-[#090D16] text-slate-200 selection:bg-slate-600/40 lg:flex">
      {/* Left Operations Sidebar (Desktop) */}
      <aside className="hidden border-r border-white/[0.08] bg-[#0D121C] lg:flex lg:w-64 lg:shrink-0 lg:flex-col lg:justify-between">
        <div>
          <div className="flex items-center gap-3 border-b border-white/[0.08] px-5 py-4">
            <div className="rounded-xl bg-white/[0.06] p-2.5 text-slate-200 ring-1 ring-white/10">
              <Zap className="h-5 w-5 text-emerald-400" />
            </div>
            <div>
              <h1 className="text-lg font-semibold tracking-tight text-white">URJASETU</h1>
              <p className="text-xs font-medium text-slate-400">Smart Campus Energy</p>
            </div>
          </div>

          <nav className="space-y-1 p-3" aria-label="Primary navigation">
            {TABS.map((t) => {
              const Icon = t.icon
              const active = tab === t.id
              return (
                <button
                  key={t.id}
                  onClick={() => {
                    setDemoAutoStart(false)
                    setTab(t.id)
                  }}
                  className={`flex w-full items-center justify-between rounded-full px-3.5 py-2.5 text-left text-[14px] font-medium transition-all duration-150 ${
                    active
                      ? 'bg-white/[0.09] text-white ring-1 ring-white/15'
                      : 'text-slate-400 hover:bg-white/[0.04] hover:text-slate-200'
                  }`}
                >
                  <span className="flex items-center gap-2.5">
                    <Icon className={`h-4 w-4 shrink-0 ${active ? 'text-emerald-400' : ''}`} />
                    <span>{t.label}</span>
                  </span>
                  {t.id === 'alerts' && pendingAlertsCount > 0 && (
                    <span className="rounded-full bg-rose-500/15 px-2 py-0.5 font-mono text-[11px] font-semibold text-rose-300 ring-1 ring-rose-500/25">
                      {pendingAlertsCount}
                    </span>
                  )}
                </button>
              )
            })}
          </nav>
        </div>

        <div className="m-3 rounded-xl border border-white/[0.08] bg-[#131A26] p-3.5 text-xs">
          <div className="flex items-center justify-between text-xs text-slate-400">
            <span>Data Source</span>
            <span className="rounded-full border border-white/[0.08] bg-white/[0.05] px-2.5 py-0.5 font-mono text-[11px] font-medium text-slate-200">
              {sourceType.toUpperCase()}
            </span>
          </div>
          <div className="mt-2 flex items-center justify-between text-xs text-slate-400">
            <span>Last Sync</span>
            <span className="font-mono text-slate-300 tabular-nums">{lastUpdated}</span>
          </div>
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Top Bar */}
        <header className="sticky top-0 z-30 border-b border-white/[0.08] bg-[#0D121C]/90 px-4 py-3  sm:px-6">
          <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-3">
            <div className="flex items-center gap-3">
              <div className="rounded-lg bg-white/[0.06] p-2 text-emerald-400 lg:hidden">
                <Zap className="h-5 w-5" />
              </div>
              <div>
                <h2 className="urja-page-title tracking-tight text-white">{activeTabMeta.label}</h2>
                <p className="urja-secondary text-slate-400">
                  URJASETU • {activeTabMeta.subtitle}
                </p>
              </div>
            </div>

            <div className="flex flex-wrap items-center gap-2.5">
              <select
                value={sourceType}
                onChange={(e) => setSourceType(e.target.value as SourceType)}
                aria-label="Data source"
                className="rounded-full border border-white/15 bg-[#1A2232] px-4 py-2 text-xs font-medium text-slate-200 hover:border-white/30"
              >
                <option value="simulated" className="bg-[#131A26]">Source: Simulated</option>
                <option value="combed" className="bg-[#131A26]">Source: COMBED</option>
                <option value="real_hybrid" className="bg-[#131A26]">Source: Real / Hybrid</option>
              </select>

              <select
                value={selectedCode}
                onChange={(e) => setSelectedCode(e.target.value)}
                aria-label="Campus building"
                className="rounded-full border border-white/15 bg-[#1A2232] px-4 py-2 text-xs font-medium text-slate-200 hover:border-white/30"
              >
                {buildings.length > 0 ? (
                  buildings.map((b) => (
                    <option key={b.code} value={b.code} className="bg-[#131A26]">
                      {b.name}
                    </option>
                  ))
                ) : (
                  <option value="computer_lab" className="bg-[#131A26]">Computer Laboratory</option>
                )}
              </select>

              <button
                onClick={fetchBuildingAnalytics}
                disabled={loading}
                aria-label="Refresh analytics"
                className="flex items-center gap-1.5 rounded-full border border-white/15 bg-[#1A2232] px-4 py-2 text-xs font-medium text-slate-200 hover:border-white/30 hover:text-white disabled:opacity-60"
              >
                <RefreshCw className={`h-3.5 w-3.5 ${loading ? 'animate-spin text-slate-300' : ''}`} />
                <span className="hidden sm:inline">Refresh</span>
              </button>
            </div>
          </div>

          {/* Mobile / Tablet Horizontal Tab Bar */}
          <nav className="mt-3 flex gap-1.5 overflow-x-auto pb-1 lg:hidden" aria-label="Mobile navigation">
            {TABS.map((t) => {
              const Icon = t.icon
              const active = tab === t.id
              return (
                <button
                  key={t.id}
                  onClick={() => setTab(t.id)}
                  className={`flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-medium whitespace-nowrap transition ${
                    active
                      ? 'bg-emerald-500/20 text-emerald-300 ring-1 ring-emerald-500/30'
                      : 'bg-white/5 text-slate-400 hover:text-slate-200'
                  }`}
                >
                  <Icon className="h-3.5 w-3.5" />
                  {t.label}
                </button>
              )
            })}
          </nav>
        </header>

        <main className="mx-auto w-full max-w-7xl flex-1 p-4 sm:p-6">
          {error && (
            <div className="mb-5 flex items-center justify-between gap-3 rounded-xl border border-rose-500/40 bg-rose-950/50 px-4 py-3 text-xs text-rose-200 ">
              <span>{error}</span>
              <button
                onClick={() => setError(null)}
                className="rounded px-2 py-0.5 text-rose-300 hover:bg-rose-500/20"
              >
                Dismiss
              </button>
            </div>
          )}

          {sourceType === 'combed' && tab === 'overview' && (
            <div className="mb-6">
              <CombedInfoPanel nilmExperiment={combedNilmExp} />
            </div>
          )}

          {tab === 'overview' && (
            <div className="space-y-6">
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
                <KpiCard
                  title="Total Building Power"
                  value={`${overview?.latest_power_kw ?? 0} kW`}
                  hint="Main Smart Meter"
                  icon={Gauge}
                  accent="emerald"
                />
                <KpiCard
                  title="Solar Availability"
                  value={`${overview?.solar_kw ?? 0} kW`}
                  hint="pvlib Clear-Sky"
                  icon={Sun}
                  accent="amber"
                />
                <KpiCard
                  title="Net Grid Import"
                  value={`${overview?.grid_import_kw ?? 0} kW`}
                  hint="Load minus Solar"
                  icon={Zap}
                  accent="sky"
                />
                <KpiCard
                  title="Recent Window Energy"
                  value={`${overview?.daily_kwh ?? 0} kWh`}
                  hint="Aggregated Horizon"
                  icon={Activity}
                  accent="purple"
                />
              </div>

              <div className="rounded-2xl border border-white/[0.08] bg-[#131A26] p-5 shadow-lg ">
                <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
                  <div>
                    <h3 className="text-sm font-semibold text-white">
                      Aggregate Main Meter Load (Inference Input Only)
                    </h3>
                    <p className="text-xs text-slate-400">
                      Raw building-level electrical readings; submeter truth is isolated.
                    </p>
                  </div>
                  <span className="rounded-full bg-emerald-500/10 px-2.5 py-0.5 font-mono text-[11px] text-emerald-300 ring-1 ring-emerald-500/25">
                    {overview?.series?.length ?? 0} pts
                  </span>
                </div>
                {overview?.series?.length ? (
                  <div className="h-72">
                    <ResponsiveContainer width="100%" height="100%">
                      <AreaChart data={overview.series}>
                        <defs>
                          <linearGradient id="aggGrad" x1="0" y1="0" x2="0" y2="1">
                            <stop offset="5%" stopColor="#22c55e" stopOpacity={0.38} />
                            <stop offset="95%" stopColor="#22c55e" stopOpacity={0.02} />
                          </linearGradient>
                        </defs>
                        <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                        <XAxis dataKey="ts" tick={false} />
                        <YAxis stroke="#94a3b8" unit=" kW" tick={{ fontSize: 11 }} />
                        <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', borderRadius: '0.5rem' }} />
                        <Area type="monotone" dataKey="total_power_kw" stroke="#22c55e" strokeWidth={2} fill="url(#aggGrad)" />
                      </AreaChart>
                    </ResponsiveContainer>
                  </div>
                ) : (
                  <EmptyState message="No aggregate meter readings ingested yet. Connect the simulator via POST /api/v1/ingest/aggregate." />
                )}
              </div>
            </div>
          )}

          {tab === 'appliances' && (
            <div className="rounded-2xl border border-white/[0.08] bg-[#131A26] p-5 shadow-lg ">
              <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
                <div>
                  <h3 className="urja-card-title text-white">
                    NILM Appliance-Category Estimates (Including Unknown / Residual)
                  </h3>
                  <p className="urja-secondary text-slate-400">
                    Disaggregated from aggregate readings only; unexplained load stays visible as Residual.
                  </p>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <select
                    value={nilmModel}
                    onChange={(e) => setNilmModel(e.target.value as any)}
                    aria-label="NILM Model"
                    className="rounded-full border border-white/15 bg-[#1A2232] px-4 py-1.5 text-xs font-medium text-slate-200"
                  >
                    <option value="auto" className="bg-[#131A26]">
                      Auto (Preferred: {sourceType === 'combed' ? 'Seq2Point' : 'FHMM'})
                    </option>
                    <option value="seq2point" className="bg-[#131A26]">Seq2Point (COMBED Trained)</option>
                    <option value="fhmm" className="bg-[#131A26]">FHMM</option>
                    <option value="threshold" className="bg-[#131A26]">Threshold</option>
                  </select>

                  <button
                    onClick={() => void handleRunNilm()}
                    disabled={runningNilm}
                    className="flex items-center gap-1.5 rounded-full border border-white/15 bg-[#1A2232] px-4 py-1.5 text-xs font-semibold text-emerald-300 hover:border-emerald-400/40 disabled:opacity-50"
                  >
                    <Play className="h-3.5 w-3.5" />
                    {runningNilm ? 'Running...' : 'Run NILM'}
                  </button>
                </div>
              </div>

              {/* Active Model Provenance Bar */}
              <div className="mb-4 flex flex-wrap items-center gap-2 rounded-xl border border-white/[0.08] bg-[#0D121C] px-3.5 py-2.5 font-mono text-xs text-slate-300">
                <span className="rounded-full bg-white/[0.06] px-2.5 py-0.5 text-white">
                  Model: {effectiveNilmModel.toUpperCase()}
                </span>
                <span className="rounded-full bg-white/[0.04] px-2.5 py-0.5 text-slate-300">
                  Version:{' '}
                  {effectiveNilmModel === 'seq2point'
                    ? (nilmStatus?.seq2point_checkpoint?.model_version ?? 'seq2point-combed-v1')
                    : 'phase2-v2.0'}
                </span>
                <span className="rounded-full bg-white/[0.04] px-2.5 py-0.5 text-slate-300">
                  Training Dataset:{' '}
                  {effectiveNilmModel === 'seq2point'
                    ? (nilmStatus?.seq2point_checkpoint?.training_dataset ?? 'COMBED (IIIT Delhi - Academic Block)')
                    : 'Default / Per-Building Priors'}
                </span>
                <span
                  className={`rounded-full px-2.5 py-0.5 ${
                    effectiveNilmModel === 'seq2point' && nilmStatus?.seq2point_checkpoint?.valid
                      ? 'bg-emerald-500/15 text-emerald-300'
                      : 'bg-white/[0.04] text-slate-300'
                  }`}
                >
                  Checkpoint:{' '}
                  {effectiveNilmModel === 'seq2point'
                    ? nilmStatus?.seq2point_checkpoint?.valid
                      ? 'Verified (.pt loaded)'
                      : 'Unavailable'
                    : 'Rule / Prior States'}
                </span>
              </div>

              {effectiveNilmModel === 'seq2point' && (
                <p className="mb-3 text-xs text-amber-300/90">
                  Note: Water Pump is masked to 0 W for COMBED Seq2Point because the COMBED Academic Block dataset
                  does not include a water-pump ground-truth channel.
                </p>
              )}

              {nilmData.length ? (
                <div className="h-80">
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart data={nilmData}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                      <XAxis dataKey="ts" tick={false} />
                      <YAxis stroke="#94a3b8" unit=" W" tick={{ fontSize: 11 }} />
                      <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', borderRadius: '0.5rem' }} />
                      <Legend />
                      <Area type="monotone" dataKey="ac_w" stackId="1" stroke="#38bdf8" fill="#38bdf844" name="AC" />
                      <Area type="monotone" dataKey="lab_w" stackId="1" stroke="#a78bfa" fill="#a78bfa44" name="Lab" />
                      <Area type="monotone" dataKey="pump_w" stackId="1" stroke="#22c55e" fill="#22c55e44" name="Pump" />
                      <Area type="monotone" dataKey="lighting_w" stackId="1" stroke="#fbbf24" fill="#fbbf2444" name="Lighting" />
                      <Area type="monotone" dataKey="residual_w" stackId="1" stroke="#64748b" fill="#64748b44" name="Residual" />
                    </AreaChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <EmptyState message="No predictions stored for this model/source yet. Click Run NILM above to execute aggregate-only inference." />
              )}
            </div>
          )}

          {tab === 'validation' && (
            <div className="space-y-6">
              {validation?.has_validation ? (
                <>
                  <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
                    <KpiCard title="Overall MAE" value={`${validation.metrics.overall_mae_w} W`} hint="Held-Out Error" icon={BarChart3} accent="sky" />
                    <KpiCard
                      title="Energy Explained"
                      value={`${(validation.metrics.fraction_energy_explained * 100).toFixed(1)}%`}
                      hint="Assigned to Categories"
                      icon={CheckCircle2}
                      accent="emerald"
                    />
                    <KpiCard
                      title="Residual / Unknown"
                      value={`${(validation.metrics.residual_fraction * 100).toFixed(1)}%`}
                      hint="Unmodeled Background"
                      icon={Activity}
                      accent="purple"
                    />
                  </div>
                  <div className="rounded-2xl border border-white/[0.08] bg-[#131A26] p-5 shadow-lg ">
                    <h3 className="mb-4 text-sm font-semibold text-white">
                      Actual (Isolated Ground Truth) vs. NILM Predicted
                    </h3>
                    <div className="h-72">
                      <ResponsiveContainer width="100%" height="100%">
                        <BarChart data={validation.comparison}>
                          <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                          <XAxis dataKey="category" stroke="#94a3b8" tick={{ fontSize: 11 }} />
                          <YAxis stroke="#94a3b8" unit=" W" tick={{ fontSize: 11 }} />
                          <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', borderRadius: '0.5rem' }} />
                          <Legend />
                          <Bar dataKey="actual_avg_w" fill="#22c55e" radius={[4, 4, 0, 0]} name="Actual Ground Truth (W)" />
                          <Bar dataKey="predicted_avg_w" fill="#38bdf8" radius={[4, 4, 0, 0]} name="NILM Predicted (W)" />
                        </BarChart>
                      </ResponsiveContainer>
                    </div>
                  </div>
                </>
              ) : (
                <EmptyState message="No aligned ground-truth and NILM predictions available yet." />
              )}
            </div>
          )}

          {tab === 'alerts' && (
            <div className="space-y-4">
              {alerts.length ? (
                alerts.map((a) => (
                  <div
                    key={a.id}
                    className="rounded-2xl border border-white/[0.08] bg-[#131A26] p-5 shadow-md  transition hover:border-white/20"
                  >
                    <div className="flex flex-wrap items-start justify-between gap-4">
                      <div>
                        <div className="flex flex-wrap items-center gap-2">
                          <span className="rounded-md bg-rose-500/15 px-2 py-0.5 font-mono text-[11px] font-semibold text-rose-300 uppercase ring-1 ring-rose-500/30">
                            {a.category}
                          </span>
                          <span className="rounded-md bg-amber-500/15 px-2 py-0.5 font-mono text-[11px] font-semibold text-amber-300 uppercase ring-1 ring-amber-500/30">
                            Severity: {a.severity}
                          </span>
                          <span className="rounded-md bg-white/5 px-2 py-0.5 font-mono text-[11px] text-slate-300 ring-1 ring-white/10">
                            Confidence: {a.confidence}
                          </span>
                          <span className="font-mono text-[11px] text-slate-400">
                            {new Date(a.time_range_start ?? a.detected_at).toLocaleString()}
                            {a.time_range_end ? ` – ${new Date(a.time_range_end).toLocaleTimeString()}` : ''}
                          </span>
                        </div>
                        <h3 className="mt-2.5 text-base font-semibold text-white">{a.issue_title}</h3>
                        <p className="mt-1 font-mono text-xs text-slate-300">
                          Est. Power: {a.estimated_power_kw} kW • Extra Energy: {a.estimated_extra_kwh ?? '-'} kWh
                        </p>
                        <p className="mt-1.5 text-xs text-slate-400">Verification Action: {a.suggested_action}</p>
                      </div>
                      <div className="flex items-center gap-2">
                        {a.status === 'pending_confirmation' ? (
                          <>
                            <button
                              onClick={() => handleAlertAction(a.id, 'confirmed')}
                              className="flex items-center gap-1.5 rounded-lg bg-emerald-600 px-3.5 py-1.5 text-xs font-semibold text-white transition hover:bg-emerald-500"
                            >
                              <CheckCircle2 className="h-4 w-4" /> Confirm
                            </button>
                            <button
                              onClick={() => handleAlertAction(a.id, 'rejected')}
                              className="flex items-center gap-1.5 rounded-lg bg-slate-700 px-3.5 py-1.5 text-xs font-semibold text-slate-200 transition hover:bg-slate-600"
                            >
                              <XCircle className="h-4 w-4" /> Reject
                            </button>
                          </>
                        ) : (
                          <span className="rounded-full bg-white/10 px-3 py-1 font-mono text-xs capitalize text-slate-200 ring-1 ring-white/15">
                            {a.status}
                          </span>
                        )}
                      </div>
                    </div>
                  </div>
                ))
              ) : (
                <EmptyState message="No waste alerts flagged for this building." />
              )}
            </div>
          )}

          {tab === 'forecast' && (
            <div className="space-y-6">
              {forecast?.has_forecast ? (
                <>
                  <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
                    <KpiCard title="LightGBM MAE" value={`${forecast.metrics.lightgbm.mae_kwh} kWh`} hint="Mean Absolute Error" icon={TrendingUp} accent="emerald" />
                    <KpiCard title="LightGBM RMSE" value={`${forecast.metrics.lightgbm.rmse_kwh} kWh`} hint="Root Mean Squared" icon={Activity} accent="sky" />
                    <KpiCard title="LightGBM WAPE" value={`${forecast.metrics.lightgbm.wape_pct}%`} hint="Weighted Error" icon={Gauge} accent="emerald" />
                    <KpiCard title="Seasonal Naive WAPE" value={`${forecast.metrics.seasonal_naive.wape_pct}%`} hint="Baseline Comparison" icon={BarChart3} accent="amber" />
                  </div>
                  <div className="rounded-2xl border border-white/[0.08] bg-[#131A26] p-5 shadow-lg ">
                    <h3 className="mb-4 text-sm font-semibold text-white">
                      Held-Out Test: Prediction vs. Actual
                    </h3>
                    <div className="h-72">
                      <ResponsiveContainer width="100%" height="100%">
                        <LineChart data={forecast.series}>
                          <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                          <XAxis dataKey="ts" tick={false} />
                          <YAxis stroke="#94a3b8" unit=" kWh" tick={{ fontSize: 11 }} />
                          <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', borderRadius: '0.5rem' }} />
                          <Legend />
                          <Line type="monotone" dataKey="actual_kwh" stroke="#e2e8f0" strokeWidth={2} name="Actual" dot={false} />
                          <Line type="monotone" dataKey="lightgbm_kwh" stroke="#22c55e" strokeWidth={2} name="LightGBM" dot={false} />
                          <Line type="monotone" dataKey="random_forest_kwh" stroke="#38bdf8" name="Random Forest" dot={false} />
                          <Line type="monotone" dataKey="seasonal_naive_kwh" stroke="#f59e0b" strokeDasharray="4 4" name="Seasonal Naive" dot={false} />
                        </LineChart>
                      </ResponsiveContainer>
                    </div>
                  </div>
                </>
              ) : (
                <EmptyState message={forecast?.message ?? 'Insufficient hourly history for forecasting (need 48+ hours).'} />
              )}
            </div>
          )}

          {tab === 'optimisation' && (
            <div className="space-y-6">
              <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-white/[0.08] bg-[#131A26] p-5 shadow-lg ">
                <div>
                  <h3 className="text-base font-semibold text-white">Solar & Tariff-Aware Scheduling (OR-Tools)</h3>
                  <p className="text-xs text-slate-400">
                    Advisory recommendations only — no physical equipment control actuation.
                  </p>
                </div>
                <div className="flex items-center gap-3">
                  <label className="text-xs font-medium text-slate-300">
                    Pump Run (hrs):
                    <input
                      type="number"
                      min={1}
                      max={8}
                      value={requiredHours}
                      onChange={(e) => setRequiredHours(Number(e.target.value) || 2)}
                      className="ml-2 w-16 rounded-lg border border-white/15 bg-slate-900 px-2.5 py-1 font-mono text-sm text-white"
                    />
                  </label>
                  <button
                    onClick={runSolarOptimisation}
                    className="rounded-lg bg-emerald-600 px-4 py-2 text-xs font-semibold text-white shadow-sm transition hover:bg-emerald-500"
                  >
                    Optimise Water Pump A
                  </button>
                </div>
              </div>

              {optResult && (
                <>
                  {optResult.base_load_source === 'default_fallback' && (
                    <div className="rounded-xl border border-amber-500/30 bg-amber-500/10 px-4 py-2.5 text-xs text-amber-200">
                      Temporary Development Data Notice: No building forecast or meter history found yet, so optimisation used the default base-load profile.
                    </div>
                  )}
                  <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
                    <KpiCard
                      title="Recommended Window"
                      value={`${optResult.recommendation.recommended_start} – ${optResult.recommendation.recommended_end}`}
                      hint="Advisory Schedule"
                      icon={Sun}
                      accent="emerald"
                    />
                    <KpiCard
                      title="Avg Solar Availability"
                      value={`${optResult.recommendation.expected_solar_kw} kW`}
                      hint="pvlib Clear-Sky"
                      icon={Zap}
                      accent="amber"
                    />
                    <KpiCard
                      title="Estimated Savings"
                      value={`₹${optResult.recommendation.expected_savings_inr}`}
                      hint="vs. Peak Tariff"
                      icon={TrendingUp}
                      accent="sky"
                    />
                  </div>
                  <div className="rounded-2xl border border-white/[0.08] bg-[#131A26] p-5 shadow-lg ">
                    <h3 className="mb-4 text-sm font-semibold text-white">Hourly Solar (pvlib) & Tariff Profile</h3>
                    <div className="h-72">
                      <ResponsiveContainer width="100%" height="100%">
                        <BarChart data={optResult.hourly_profile}>
                          <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                          <XAxis dataKey="hour_of_day" stroke="#94a3b8" tick={{ fontSize: 11 }} />
                          <YAxis stroke="#94a3b8" tick={{ fontSize: 11 }} />
                          <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155', borderRadius: '0.5rem' }} />
                          <Legend />
                          <Bar dataKey="predicted_solar_kw" fill="#fbbf24" radius={[4, 4, 0, 0]} name="Solar (kW)" />
                          <Bar dataKey="tariff_inr_per_kwh" fill="#f43f5e" radius={[4, 4, 0, 0]} name="Tariff (₹/kWh)" />
                        </BarChart>
                      </ResponsiveContainer>
                    </div>
                  </div>
                </>
              )}
            </div>
          )}

          {tab === 'timetable' && <ClassroomTimetablePanel />}

          {tab === 'demo' && (
            <LiveDemoPanel
              autoStart={demoAutoStart}
              onExitDemo={() => {
                setDemoAutoStart(false)
                setTab('overview')
              }}
            />
          )}

          {tab === 'experiments' && (
            <div className="space-y-6">
              {experiments.filter((exp) => exp && (exp.dataset_name || exp.models)).length ? (
                experiments
                  .filter((exp) => exp && (exp.dataset_name || exp.models))
                  .map((exp, idx) => (
                  <div key={idx} className="space-y-4 rounded-2xl border border-white/[0.08] bg-[#131A26] p-5 shadow-lg ">
                    <div className="flex flex-wrap items-center justify-between gap-3">
                      <div>
                        <div className="flex items-center gap-2">
                          <span className="rounded-md bg-sky-500/15 px-2 py-0.5 font-mono text-[11px] font-semibold text-sky-300 uppercase ring-1 ring-sky-500/30">
                            {exp.experiment_type}
                          </span>
                          <span className="rounded-md bg-emerald-500/15 px-2 py-0.5 font-mono text-[11px] font-semibold text-emerald-300 uppercase ring-1 ring-emerald-500/30">
                            {exp.data_provenance}
                          </span>
                          <span className="font-mono text-xs text-slate-400">Interval: {exp.sampling_interval}</span>
                        </div>
                        <h3 className="mt-1.5 text-base font-semibold text-white">{exp.dataset_name}</h3>
                      </div>
                      <div className="text-right font-mono text-[11px] text-slate-400">
                        <p>Train: {exp.train_range?.start?.slice(0, 16)} → {exp.train_range?.end?.slice(0, 16)}</p>
                        <p>Test: {exp.test_range?.start?.slice(0, 16)} → {exp.test_range?.end?.slice(0, 16)}</p>
                      </div>
                    </div>

                    {exp.experiment_type === 'nilm' && (
                      <div className="overflow-x-auto">
                        <table className="w-full text-left text-xs">
                          <thead className="border-b border-white/[0.08] text-slate-400">
                            <tr>
                              <th className="py-2 pr-4">Model</th>
                              <th className="py-2 pr-4">Overall MAE (W)</th>
                              <th className="py-2 pr-4">Energy Explained</th>
                              <th className="py-2 pr-4">Residual Energy</th>
                              <th className="py-2">Category MAE (AC / Light / Lab)</th>
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-white/5 font-mono">
                            {Object.entries(exp.models ?? {}).map(([mName, mVal]: [string, any]) => (
                              <tr key={mName}>
                                <td className="py-2.5 pr-4 font-sans font-semibold uppercase text-white">{mName}</td>
                                <td className="py-2.5 pr-4">{mVal.overall_mae_w}</td>
                                <td className="py-2.5 pr-4">{(mVal.fraction_energy_explained * 100).toFixed(1)}%</td>
                                <td className="py-2.5 pr-4">{(mVal.residual_fraction * 100).toFixed(1)}%</td>
                                <td className="py-2.5 text-slate-300">
                                  {mVal.per_category?.ac?.mae_w ?? '-'} / {mVal.per_category?.lighting?.mae_w ?? '-'} / {mVal.per_category?.lab_equipment?.mae_w ?? '-'}
                                </td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    )}

                    {exp.experiment_type === 'forecasting' && (
                      <div className="overflow-x-auto">
                        <table className="w-full text-left text-xs">
                          <thead className="border-b border-white/[0.08] text-slate-400">
                            <tr>
                              <th className="py-2 pr-4">Model</th>
                              <th className="py-2 pr-4">MAE (kWh)</th>
                              <th className="py-2 pr-4">RMSE (kWh)</th>
                              <th className="py-2">WAPE (%)</th>
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-white/5 font-mono">
                            {Object.entries(exp.models ?? {}).map(([mName, mVal]: [string, any]) => (
                              <tr key={mName}>
                                <td className="py-2.5 pr-4 font-sans font-semibold uppercase text-white">{mName}</td>
                                <td className="py-2.5 pr-4">{mVal.mae_kwh}</td>
                                <td className="py-2.5 pr-4">{mVal.rmse_kwh}</td>
                                <td className="py-2.5">{mVal.wape_pct}%</td>
                              </tr>
                            ))}
                          </tbody>
                        </table>
                      </div>
                    )}
                  </div>
                ))
              ) : (
                <EmptyState message="No experiment result artifacts found in backend/experiments/results/." />
              )}
            </div>
          )}

          {tab === 'twin' && (
            <Suspense
              fallback={
                <div className="flex h-[560px] items-center justify-center rounded-2xl border border-white/[0.08] bg-[#131A26] text-sm text-slate-300">
                  <Loader2 className="mr-2 h-5 w-5 animate-spin text-emerald-400" />
                  Loading 3D Digital Campus Twin...
                </div>
              }
            >
              <DigitalCampusTwin3D />
            </Suspense>
          )}
        </main>
      </div>
    </div>
  )
}

function KpiCard({
  title,
  value,
  hint,
  icon: Icon,
  accent,
}: {
  title: string
  value: string
  hint: string
  icon: any
  accent: 'emerald' | 'amber' | 'sky' | 'purple'
}) {
  const accentMap = {
    emerald: 'bg-white/[0.05] text-emerald-400 ring-white/10',
    amber: 'bg-white/[0.05] text-amber-400 ring-white/10',
    sky: 'bg-white/[0.05] text-sky-400 ring-white/10',
    purple: 'bg-white/[0.05] text-violet-400 ring-white/10',
  }
  return (
    <div className="rounded-2xl border border-white/[0.08] bg-[#131A26] p-4 transition hover:border-white/15">
      <div className="flex items-start justify-between gap-2">
        <div>
          <p className="urja-label font-medium text-slate-400">{title}</p>
          <p className="urja-metric mt-1.5 font-mono tracking-tight text-white">{value}</p>
          <p className="urja-secondary mt-1 text-slate-400">{hint}</p>
        </div>
        <div className={`rounded-xl p-2.5 ring-1 ${accentMap[accent]}`}>
          <Icon className="h-4 w-4" />
        </div>
      </div>
    </div>
  )
}

function EmptyState({ message }: { message: string }) {
  return (
    <div className="rounded-2xl border border-dashed border-white/15 bg-[#1B2336]/40 p-10 text-center text-sm text-slate-400">
      {message}
    </div>
  )
}
