import { Suspense, lazy, useEffect, useState } from 'react'
import {
  Activity,
  AlertTriangle,
  BarChart3,
  Box,
  CheckCircle2,
  Cpu,
  FlaskConical,
  Loader2,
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

const DigitalCampusTwin3D = lazy(() => import('./components/DigitalCampusTwin3D'))

type Tab = 'overview' | 'appliances' | 'validation' | 'alerts' | 'forecast' | 'optimisation' | 'experiments' | 'twin'

const TABS: { id: Tab; label: string; icon: any }[] = [
  { id: 'overview', label: 'Overview', icon: Activity },
  { id: 'appliances', label: 'Appliance Monitoring', icon: Cpu },
  { id: 'validation', label: 'Ground-Truth Validation', icon: BarChart3 },
  { id: 'alerts', label: 'Waste Detection', icon: AlertTriangle },
  { id: 'forecast', label: 'Demand Forecasting', icon: TrendingUp },
  { id: 'optimisation', label: 'Solar Optimisation', icon: Sun },
  { id: 'experiments', label: 'Experiment Results', icon: FlaskConical },
  { id: 'twin', label: '3D Digital Twin', icon: Box },
]

export default function App() {
  const [tab, setTab] = useState<Tab>('overview')
  const [buildings, setBuildings] = useState<Building[]>([])
  const [selectedCode, setSelectedCode] = useState<string>('computer_lab')
  const [sourceType, setSourceType] = useState<SourceType>('simulated')

  const [loading, setLoading] = useState<boolean>(false)
  const [error, setError] = useState<string | null>(null)

  const [overview, setOverview] = useState<any>(null)
  const [nilmData, setNilmData] = useState<any[]>([])
  const [validation, setValidation] = useState<any>(null)
  const [alerts, setAlerts] = useState<WasteAlert[]>([])
  const [forecast, setForecast] = useState<any>(null)
  const [optResult, setOptResult] = useState<any>(null)
  const [experiments, setExperiments] = useState<any[]>([])
  const [requiredHours, setRequiredHours] = useState<number>(2)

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
  }, [])

  useEffect(() => {
    let cancelled = false
    setLoading(true)
    setError(null)

    Promise.all([
      api.getOverview(selectedCode, sourceType),
      api.getNilm(selectedCode, sourceType),
      api.getValidation(selectedCode, sourceType),
      api.getAlerts(selectedCode),
      api.getForecast(selectedCode, sourceType),
    ])
      .then(([ov, nilm, val, al, fc]) => {
        if (cancelled) return
        setOverview(ov)
        setNilmData(nilm)
        setValidation(val)
        setAlerts(al)
        setForecast(fc)
      })
      .catch((err) => {
        if (!cancelled) setError(err instanceof Error ? err.message : 'Failed to fetch building analytics')
      })
      .finally(() => {
        if (!cancelled) setLoading(false)
      })

    return () => {
      cancelled = true
    }
  }, [selectedCode, sourceType])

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

  return (
    <div className="min-h-screen bg-slate-950 text-slate-100 selection:bg-emerald-500/30">
      <header className="sticky top-0 z-30 border-b border-slate-800/80 bg-slate-950/85 px-6 py-3.5 backdrop-blur-md">
        <div className="mx-auto flex max-w-7xl flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="rounded-xl bg-gradient-to-br from-emerald-500/25 to-sky-500/20 p-2.5 text-emerald-400 ring-1 ring-emerald-500/30">
              <Zap className="h-5 w-5" />
            </div>
            <div>
              <h1 className="text-base font-semibold tracking-tight text-white">Campus Energy Intelligence</h1>
              <p className="text-[11px] text-slate-400">
                NILM • Waste Detection • Demand Forecasting • Solar Tariff Optimisation
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2.5">
            {loading && <Loader2 className="h-4 w-4 animate-spin text-emerald-400" />}
            <span className="rounded-full border border-amber-500/30 bg-amber-500/10 px-3 py-1 text-[11px] font-semibold tracking-wide text-amber-300">
              {sourceType.toUpperCase()}
            </span>
            <select
              value={sourceType}
              onChange={(e) => setSourceType(e.target.value as SourceType)}
              aria-label="Data source"
              className="rounded-lg border border-slate-700/80 bg-slate-900 px-3 py-1.5 text-xs font-medium text-slate-200 focus:border-emerald-500 focus:outline-none"
            >
              <option value="simulated">Simulated</option>
              <option value="combed">COMBED</option>
              <option value="real_hybrid">Real / Hybrid</option>
            </select>
            <select
              value={selectedCode}
              onChange={(e) => setSelectedCode(e.target.value)}
              aria-label="Campus building"
              className="rounded-lg border border-slate-700/80 bg-slate-900 px-3 py-1.5 text-xs font-medium text-slate-200 focus:border-emerald-500 focus:outline-none"
            >
              {buildings.length > 0 ? (
                buildings.map((b) => (
                  <option key={b.code} value={b.code}>
                    {b.name}
                  </option>
                ))
              ) : (
                <option value="computer_lab">Computer Laboratory</option>
              )}
            </select>
          </div>
        </div>
      </header>

      <nav className="border-b border-slate-800 bg-slate-900/40 px-6">
        <div className="mx-auto flex max-w-7xl gap-2 overflow-x-auto py-2">
          {TABS.map((t) => {
            const Icon = t.icon
            const active = tab === t.id
            return (
              <button
                key={t.id}
                onClick={() => setTab(t.id)}
                className={`flex items-center gap-2 rounded-lg px-3.5 py-2 text-sm font-medium whitespace-nowrap transition ${
                  active
                    ? 'bg-emerald-500/20 text-emerald-300'
                    : 'text-slate-400 hover:bg-slate-800 hover:text-slate-200'
                }`}
              >
                <Icon className="h-4 w-4" />
                {t.label}
              </button>
            )
          })}
        </div>
      </nav>

      <main className="mx-auto max-w-7xl p-6">
        {error && (
          <div className="mb-4 rounded-xl border border-rose-500/40 bg-rose-500/10 px-4 py-3 text-sm text-rose-200">
            {error}
          </div>
        )}

        {tab === 'overview' && (
          <div className="space-y-6">
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
              <KpiCard title="Total Building Power" value={`${overview?.latest_power_kw ?? 0} kW`} />
              <KpiCard title="Solar Availability" value={`${overview?.solar_kw ?? 0} kW`} />
              <KpiCard title="Net Grid Import" value={`${overview?.grid_import_kw ?? 0} kW`} />
              <KpiCard title="Recent Window Energy" value={`${overview?.daily_kwh ?? 0} kWh`} />
            </div>

            <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-5">
              <h2 className="mb-4 text-sm font-semibold text-slate-300">
                Aggregate Main Meter Load (Inference Input Only)
              </h2>
              {overview?.series?.length ? (
                <div className="h-72">
                  <ResponsiveContainer width="100%" height="100%">
                    <AreaChart data={overview.series}>
                      <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                      <XAxis dataKey="ts" tick={false} />
                      <YAxis stroke="#94a3b8" unit=" kW" />
                      <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155' }} />
                      <Area type="monotone" dataKey="total_power_kw" stroke="#10b981" fill="#10b98133" />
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
          <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-5">
            <h2 className="mb-4 text-sm font-semibold text-slate-300">
              NILM Appliance-Category Estimates (Including Unknown / Residual)
            </h2>
            {nilmData.length ? (
              <div className="h-80">
                <ResponsiveContainer width="100%" height="100%">
                  <AreaChart data={nilmData}>
                    <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                    <XAxis dataKey="ts" tick={false} />
                    <YAxis stroke="#94a3b8" unit=" W" />
                    <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155' }} />
                    <Legend />
                    <Area type="monotone" dataKey="ac_w" stackId="1" stroke="#38bdf8" fill="#38bdf844" name="AC" />
                    <Area type="monotone" dataKey="lab_w" stackId="1" stroke="#a78bfa" fill="#a78bfa44" name="Lab" />
                    <Area type="monotone" dataKey="pump_w" stackId="1" stroke="#34d399" fill="#34d39944" name="Pump" />
                    <Area type="monotone" dataKey="lighting_w" stackId="1" stroke="#fbbf24" fill="#fbbf2444" name="Lighting" />
                    <Area type="monotone" dataKey="residual_w" stackId="1" stroke="#64748b" fill="#64748b44" name="Residual" />
                  </AreaChart>
                </ResponsiveContainer>
              </div>
            ) : (
              <EmptyState message="Run NILM inference via POST /api/v1/buildings/{code}/nilm/run after ingesting aggregate data." />
            )}
          </div>
        )}

        {tab === 'validation' && (
          <div className="space-y-6">
            {validation?.has_validation ? (
              <>
                <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
                  <KpiCard title="Overall MAE" value={`${validation.metrics.overall_mae_w} W`} />
                  <KpiCard
                    title="Energy Explained"
                    value={`${(validation.metrics.fraction_energy_explained * 100).toFixed(1)}%`}
                  />
                  <KpiCard
                    title="Residual / Unknown"
                    value={`${(validation.metrics.residual_fraction * 100).toFixed(1)}%`}
                  />
                </div>
                <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-5">
                  <h2 className="mb-4 text-sm font-semibold text-slate-300">
                    Actual (Isolated Ground Truth) vs. NILM Predicted
                  </h2>
                  <div className="h-72">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={validation.comparison}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                        <XAxis dataKey="category" stroke="#94a3b8" />
                        <YAxis stroke="#94a3b8" unit=" W" />
                        <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155' }} />
                        <Legend />
                        <Bar dataKey="actual_avg_w" fill="#10b981" name="Actual Ground Truth (W)" />
                        <Bar dataKey="predicted_avg_w" fill="#38bdf8" name="NILM Predicted (W)" />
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
                <div key={a.id} className="rounded-xl border border-slate-800 bg-slate-900/60 p-5">
                  <div className="flex flex-wrap items-start justify-between gap-4">
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="rounded bg-rose-500/15 px-2 py-0.5 text-xs font-medium text-rose-300 uppercase">
                          {a.category}
                        </span>
                        <span className="rounded bg-amber-500/15 px-2 py-0.5 text-xs font-medium text-amber-300 uppercase">
                          Severity: {a.severity}
                        </span>
                        <span className="rounded bg-slate-800 px-2 py-0.5 text-xs text-slate-300">
                          Confidence: {a.confidence}
                        </span>
                        <span className="text-xs text-slate-400">
                          {new Date(a.time_range_start ?? a.detected_at).toLocaleString()}
                          {a.time_range_end ? ` – ${new Date(a.time_range_end).toLocaleTimeString()}` : ''}
                        </span>
                      </div>
                      <h3 className="mt-2 text-base font-semibold">{a.issue_title}</h3>
                      <p className="mt-1 text-sm text-slate-400">
                        Est. Power: {a.estimated_power_kw} kW • Extra Energy: {a.estimated_extra_kwh ?? '-'} kWh
                      </p>
                      <p className="mt-1 text-xs text-slate-500">Verification Action: {a.suggested_action}</p>
                    </div>
                    <div className="flex items-center gap-2">
                      {a.status === 'pending_confirmation' ? (
                        <>
                          <button
                            onClick={() => handleAlertAction(a.id, 'confirmed')}
                            className="flex items-center gap-1 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-medium hover:bg-emerald-500"
                          >
                            <CheckCircle2 className="h-4 w-4" /> Confirm
                          </button>
                          <button
                            onClick={() => handleAlertAction(a.id, 'rejected')}
                            className="flex items-center gap-1 rounded-lg bg-slate-700 px-3 py-1.5 text-xs font-medium hover:bg-slate-600"
                          >
                            <XCircle className="h-4 w-4" /> Reject
                          </button>
                        </>
                      ) : (
                        <span className="rounded-full bg-slate-800 px-3 py-1 text-xs capitalize text-slate-300">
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
                <div className="grid grid-cols-1 gap-4 sm:grid-cols-4">
                  <KpiCard title="LightGBM MAE" value={`${forecast.metrics.lightgbm.mae_kwh} kWh`} />
                  <KpiCard title="LightGBM RMSE" value={`${forecast.metrics.lightgbm.rmse_kwh} kWh`} />
                  <KpiCard title="LightGBM WAPE" value={`${forecast.metrics.lightgbm.wape_pct}%`} />
                  <KpiCard title="Seasonal Naive WAPE" value={`${forecast.metrics.seasonal_naive.wape_pct}%`} />
                </div>
                <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-5">
                  <h2 className="mb-4 text-sm font-semibold text-slate-300">
                    Held-Out Test: Prediction vs. Actual
                  </h2>
                  <div className="h-72">
                    <ResponsiveContainer width="100%" height="100%">
                      <LineChart data={forecast.series}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                        <XAxis dataKey="ts" tick={false} />
                        <YAxis stroke="#94a3b8" unit=" kWh" />
                        <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155' }} />
                        <Legend />
                        <Line type="monotone" dataKey="actual_kwh" stroke="#e2e8f0" name="Actual" dot={false} />
                        <Line type="monotone" dataKey="lightgbm_kwh" stroke="#10b981" name="LightGBM" dot={false} />
                        <Line type="monotone" dataKey="random_forest_kwh" stroke="#38bdf8" name="Random Forest" dot={false} />
                        <Line type="monotone" dataKey="seasonal_naive_kwh" stroke="#f59e0b" name="Seasonal Naive" dot={false} />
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
            <div className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-slate-800 bg-slate-900/60 p-5">
              <div>
                <h2 className="text-base font-semibold">Solar & Tariff-Aware Scheduling (OR-Tools)</h2>
                <p className="text-xs text-slate-400">
                  Advisory recommendations only — no physical equipment control actuation.
                </p>
              </div>
              <div className="flex items-center gap-3">
                <label className="text-xs text-slate-400">
                  Pump Run (hrs):
                  <input
                    type="number"
                    min={1}
                    max={8}
                    value={requiredHours}
                    onChange={(e) => setRequiredHours(Number(e.target.value) || 2)}
                    className="ml-2 w-16 rounded border border-slate-700 bg-slate-800 px-2 py-1 text-sm text-slate-100"
                  />
                </label>
                <button
                  onClick={runSolarOptimisation}
                  className="rounded-lg bg-emerald-600 px-4 py-2 text-sm font-medium hover:bg-emerald-500"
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
                  />
                  <KpiCard
                    title="Avg Solar Availability"
                    value={`${optResult.recommendation.expected_solar_kw} kW`}
                  />
                  <KpiCard
                    title="Estimated Savings"
                    value={`₹${optResult.recommendation.expected_savings_inr}`}
                  />
                </div>
                <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-5">
                  <h3 className="mb-4 text-sm font-semibold text-slate-300">Hourly Solar (pvlib) & Tariff Profile</h3>
                  <div className="h-72">
                    <ResponsiveContainer width="100%" height="100%">
                      <BarChart data={optResult.hourly_profile}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#1e293b" />
                        <XAxis dataKey="hour_of_day" stroke="#94a3b8" />
                        <YAxis stroke="#94a3b8" />
                        <Tooltip contentStyle={{ backgroundColor: '#0f172a', borderColor: '#334155' }} />
                        <Legend />
                        <Bar dataKey="predicted_solar_kw" fill="#fbbf24" name="Solar (kW)" />
                        <Bar dataKey="tariff_inr_per_kwh" fill="#f43f5e" name="Tariff (₹/kWh)" />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                </div>
              </>
            )}
          </div>
        )}

        {tab === 'experiments' && (
          <div className="space-y-6">
            {experiments.length ? (
              experiments.map((exp, idx) => (
                <div key={idx} className="rounded-xl border border-slate-800 bg-slate-900/60 p-5 space-y-4">
                  <div className="flex flex-wrap items-center justify-between gap-3">
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="rounded bg-sky-500/15 px-2 py-0.5 text-xs font-medium text-sky-300 uppercase">
                          {exp.experiment_type}
                        </span>
                        <span className="rounded bg-emerald-500/15 px-2 py-0.5 text-xs font-medium text-emerald-300 uppercase">
                          {exp.data_provenance}
                        </span>
                        <span className="text-xs text-slate-400">Interval: {exp.sampling_interval}</span>
                      </div>
                      <h2 className="mt-1 text-base font-semibold">{exp.dataset_name}</h2>
                    </div>
                    <div className="text-right text-xs text-slate-400">
                      <p>Train: {exp.train_range?.start?.slice(0, 16)} → {exp.train_range?.end?.slice(0, 16)}</p>
                      <p>Test: {exp.test_range?.start?.slice(0, 16)} → {exp.test_range?.end?.slice(0, 16)}</p>
                    </div>
                  </div>

                  {exp.experiment_type === 'nilm' && (
                    <div className="overflow-x-auto">
                      <table className="w-full text-left text-xs">
                        <thead className="border-b border-slate-800 text-slate-400">
                          <tr>
                            <th className="py-2 pr-4">Model</th>
                            <th className="py-2 pr-4">Overall MAE (W)</th>
                            <th className="py-2 pr-4">Energy Explained</th>
                            <th className="py-2 pr-4">Residual Energy</th>
                            <th className="py-2">Category MAE (AC / Light / Lab)</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-slate-800/60">
                          {Object.entries(exp.models ?? {}).map(([mName, mVal]: [string, any]) => (
                            <tr key={mName}>
                              <td className="py-2 pr-4 font-medium uppercase text-slate-200">{mName}</td>
                              <td className="py-2 pr-4">{mVal.overall_mae_w}</td>
                              <td className="py-2 pr-4">{(mVal.fraction_energy_explained * 100).toFixed(1)}%</td>
                              <td className="py-2 pr-4">{(mVal.residual_fraction * 100).toFixed(1)}%</td>
                              <td className="py-2 text-slate-300">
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
                        <thead className="border-b border-slate-800 text-slate-400">
                          <tr>
                            <th className="py-2 pr-4">Model</th>
                            <th className="py-2 pr-4">MAE (kWh)</th>
                            <th className="py-2 pr-4">RMSE (kWh)</th>
                            <th className="py-2">WAPE (%)</th>
                          </tr>
                        </thead>
                        <tbody className="divide-y divide-slate-800/60">
                          {Object.entries(exp.models ?? {}).map(([mName, mVal]: [string, any]) => (
                            <tr key={mName}>
                              <td className="py-2 pr-4 font-medium uppercase text-slate-200">{mName}</td>
                              <td className="py-2 pr-4">{mVal.mae_kwh}</td>
                              <td className="py-2 pr-4">{mVal.rmse_kwh}</td>
                              <td className="py-2">{mVal.wape_pct}%</td>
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
              <div className="flex h-[560px] items-center justify-center rounded-xl border border-slate-800 bg-slate-900/60 text-sm text-slate-300">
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
  )
}

function KpiCard({ title, value }: { title: string; value: string }) {
  return (
    <div className="rounded-xl border border-slate-800/80 bg-slate-900/70 p-4 shadow-sm ring-1 ring-white/5 transition hover:border-slate-700">
      <p className="text-xs font-medium text-slate-400">{title}</p>
      <p className="mt-1.5 text-2xl font-semibold tracking-tight text-white tabular-nums">{value}</p>
    </div>
  )
}

function EmptyState({ message }: { message: string }) {
  return (
    <div className="rounded-xl border border-dashed border-slate-700 bg-slate-900/30 p-8 text-center text-sm text-slate-400">
      {message}
    </div>
  )
}
