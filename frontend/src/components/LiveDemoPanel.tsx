import { useEffect, useState } from 'react'
import { AlertTriangle, CheckCircle2, LogOut, Pause, Play, RotateCcw, SkipForward } from 'lucide-react'
import { api } from '../services/api'

interface LiveDemoPanelProps {
  onExitDemo?: () => void
  autoStart?: boolean
}

export function LiveDemoPanel({ onExitDemo, autoStart = false }: LiveDemoPanelProps) {
  const [demo, setDemo] = useState<any | null>(null)
  const [busy, setBusy] = useState(false)
  const [errMsg, setErrMsg] = useState<string | null>(null)

  const syncStatus = async () => {
    try {
      const st = await api.getDemoStatus()
      setDemo(st)
      return st
    } catch (e: any) {
      setErrMsg(e?.message || 'Unable to fetch demo status.')
      return null
    }
  }

  useEffect(() => {
    void (async () => {
      const st = await syncStatus()
      if (autoStart && st && st.status === 'idle') {
        await handleAction(() => api.startDemo())
      }
    })()
  }, [autoStart])

  // Auto-advance through steps every 3.5 seconds while running
  useEffect(() => {
    if (!demo || demo.status !== 'running') return
    const timer = window.setTimeout(() => {
      void handleAction(() => api.stepDemo())
    }, 3500)
    return () => window.clearTimeout(timer)
  }, [demo?.status, demo?.current_step])

  const handleAction = async (fn: () => Promise<any>) => {
    setBusy(true)
    setErrMsg(null)
    try {
      const next = await fn()
      setDemo(next)
    } catch (e: any) {
      setErrMsg(e?.message || 'Demo API request failed.')
    } finally {
      setBusy(false)
    }
  }

  const handleExit = async () => {
    await handleAction(() => api.exitDemo())
    onExitDemo?.()
  }

  const steps: any[] = demo?.steps ?? []
  const currentStep: number = demo?.current_step ?? 0
  const status: string = demo?.status ?? 'idle'
  const activeResult = currentStep > 0 ? demo?.step_results?.[String(currentStep)] ?? demo?.step_results?.[currentStep] : null

  return (
    <div className="space-y-6">
      {/* Header & Controls */}
      <div className="rounded-2xl border border-emerald-500/30 bg-[#1B2336]/90 p-5 shadow-lg backdrop-blur-md">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <p className="urja-label font-mono uppercase tracking-wider text-emerald-400">
              Deterministic Backend-Backed Walkthrough • Seed {demo?.seed ?? 42}
            </p>
            <h2 className="urja-section-title mt-0.5 text-white">URJASETU Live Campus Demonstration</h2>
            <p className="urja-secondary mt-1 text-slate-300">
              {demo?.message ?? 'Click Start Demo to run all 9 live simulation, NILM, timetable, forecast, and solar optimisation steps.'}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {(status === 'idle' || status === 'completed') && (
              <button
                onClick={() => void handleAction(() => api.startDemo())}
                disabled={busy}
                className="flex items-center gap-1.5 rounded-xl bg-emerald-600 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-500 disabled:opacity-50"
              >
                <Play className="h-4 w-4" /> Start Demo
              </button>
            )}
            {status === 'running' && (
              <>
                <button
                  onClick={() => void handleAction(() => api.pauseDemo())}
                  disabled={busy}
                  className="flex items-center gap-1.5 rounded-xl bg-amber-600 px-3.5 py-2 text-sm font-semibold text-white hover:bg-amber-500 disabled:opacity-50"
                >
                  <Pause className="h-4 w-4" /> Pause Demo
                </button>
                <button
                  onClick={() => void handleAction(() => api.stepDemo())}
                  disabled={busy}
                  className="flex items-center gap-1.5 rounded-xl bg-sky-600 px-3.5 py-2 text-sm font-semibold text-white hover:bg-sky-500 disabled:opacity-50"
                >
                  <SkipForward className="h-4 w-4" /> Next Step
                </button>
              </>
            )}
            {(status === 'paused' || status === 'error') && (
              <button
                onClick={() => void handleAction(() => api.resumeDemo())}
                disabled={busy}
                className="flex items-center gap-1.5 rounded-xl bg-emerald-600 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-500 disabled:opacity-50"
              >
                <Play className="h-4 w-4" /> {status === 'error' ? 'Retry Step' : 'Resume Demo'}
              </button>
            )}
            {status !== 'idle' && (
              <>
                <button
                  onClick={() => void handleAction(() => api.restartDemo())}
                  disabled={busy}
                  className="flex items-center gap-1.5 rounded-xl bg-slate-700 px-3.5 py-2 text-sm font-semibold text-slate-100 hover:bg-slate-600 disabled:opacity-50"
                >
                  <RotateCcw className="h-4 w-4" /> Restart Demo
                </button>
                <button
                  onClick={() => void handleExit()}
                  disabled={busy}
                  className="flex items-center gap-1.5 rounded-xl bg-rose-700/80 px-3.5 py-2 text-sm font-semibold text-white hover:bg-rose-600 disabled:opacity-50"
                >
                  <LogOut className="h-4 w-4" /> Exit Demo
                </button>
              </>
            )}
          </div>
        </div>

        {/* Progress Bar */}
        <div className="mt-4">
          <div className="mb-1.5 flex items-center justify-between font-mono text-xs text-slate-300">
            <span>
              Status: <strong className="uppercase text-emerald-300">{status}</strong> • Step {currentStep} /{' '}
              {demo?.total_steps ?? 9}
            </span>
            <span>{demo?.progress_pct ?? 0}%</span>
          </div>
          <div className="h-2.5 w-full overflow-hidden rounded-full bg-slate-900">
            <div
              className="h-full rounded-full bg-emerald-500 transition-all duration-300"
              style={{ width: `${demo?.progress_pct ?? 0}%` }}
            />
          </div>
        </div>
      </div>

      {(errMsg || demo?.error) && (
        <div className="flex items-center gap-3 rounded-xl border border-rose-500/40 bg-rose-950/60 px-4 py-3 text-sm text-rose-200">
          <AlertTriangle className="h-5 w-5 shrink-0 text-rose-400" />
          <div>
            <strong>Demo Step {demo?.failed_step ?? ''} Error:</strong> {errMsg || demo?.error}
          </div>
        </div>
      )}

      {/* Step Sequence + Live Step Output */}
      <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
        {/* Step Timeline */}
        <div className="rounded-2xl border border-white/10 bg-[#1B2336]/80 p-4 shadow-lg">
          <h3 className="urja-card-title mb-3 text-white">9-Step Demo Sequence</h3>
          <ol className="space-y-2">
            {steps.map((s) => {
              const done = currentStep > s.step || (status === 'completed' && currentStep === s.step)
              const active = currentStep === s.step && status !== 'completed'
              return (
                <li
                  key={s.step}
                  className={`flex items-center justify-between rounded-xl border px-3 py-2 text-sm ${
                    active
                      ? 'border-emerald-400/50 bg-emerald-500/15 text-white'
                      : done
                        ? 'border-white/10 bg-slate-900/60 text-emerald-300'
                        : 'border-white/5 bg-slate-900/30 text-slate-400'
                  }`}
                >
                  <span>
                    <strong className="font-mono mr-2">{s.step}.</strong>
                    {s.title}
                  </span>
                  {done && <CheckCircle2 className="h-4 w-4 text-emerald-400" />}
                </li>
              )
            })}
          </ol>
        </div>

        {/* Active Step Output */}
        <div className="space-y-4 lg:col-span-2">
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <div className="rounded-xl border border-white/10 bg-[#1B2336]/80 p-3">
              <p className="urja-label text-slate-400">Current Building</p>
              <p className="mt-1 font-mono text-sm font-semibold text-white">
                {demo?.current_step_info?.building ?? '—'}
              </p>
            </div>
            <div className="rounded-xl border border-white/10 bg-[#1B2336]/80 p-3">
              <p className="urja-label text-slate-400">Events Generated</p>
              <p className="mt-1 font-mono text-lg font-bold text-sky-300">
                {demo?.events_generated?.length ?? 0}
              </p>
            </div>
            <div className="rounded-xl border border-white/10 bg-[#1B2336]/80 p-3">
              <p className="urja-label text-slate-400">Alerts Generated</p>
              <p className="mt-1 font-mono text-lg font-bold text-rose-300">
                {demo?.alerts_generated?.length ?? 0}
              </p>
            </div>
            <div className="rounded-xl border border-white/10 bg-[#1B2336]/80 p-3">
              <p className="urja-label text-slate-400">Data Isolation</p>
              <p className="mt-1 font-mono text-sm font-semibold text-emerald-300">is_demo = true</p>
            </div>
          </div>

          <div className="rounded-2xl border border-white/10 bg-[#1B2336]/80 p-5 shadow-lg">
            <h3 className="urja-card-title text-white">
              {demo?.current_step_info
                ? `Step ${demo.current_step_info.step}: ${demo.current_step_info.title}`
                : 'Awaiting Demo Start'}
            </h3>
            {activeResult ? (
              <div className="mt-3 space-y-3">
                <p className="rounded-lg bg-emerald-500/10 px-3 py-2 text-sm font-medium text-emerald-200 ring-1 ring-emerald-500/25">
                  {activeResult.banner}
                </p>
                <pre className="max-h-80 overflow-auto rounded-xl bg-slate-950/80 p-3 font-mono text-xs text-slate-200">
                  {JSON.stringify(activeResult, null, 2)}
                </pre>
              </div>
            ) : (
              <p className="urja-secondary mt-2 text-slate-400">
                Press <strong>Start Demo</strong> to execute the live end-to-end URJASETU workflow using real
                simulator, NILM, timetable, forecasting, and OR-Tools APIs.
              </p>
            )}
          </div>
        </div>
      </div>
    </div>
  )
}
