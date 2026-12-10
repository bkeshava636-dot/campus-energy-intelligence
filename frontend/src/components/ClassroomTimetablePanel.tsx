import { useEffect, useState } from 'react'
import { CalendarClock, CheckCircle2, Clock, Eye, Play, ShieldCheck, Sliders, XCircle } from 'lucide-react'
import { api } from '../services/api'

const ACTIVITY_OPTIONS = [
  { value: 'regular_class', label: 'Regular Class' },
  { value: 'laboratory', label: 'Laboratory' },
  { value: 'library', label: 'Library' },
  { value: 'break', label: 'Short Break' },
  { value: 'lunch', label: 'Lunch' },
  { value: 'free_period', label: 'Free Period' },
  { value: 'special_event', label: 'Special Event (Approved)' },
]

const ACTIVITY_BADGE: Record<string, string> = {
  regular_class: 'bg-sky-500/15 text-sky-300 ring-sky-500/30',
  laboratory: 'bg-purple-500/15 text-purple-300 ring-purple-500/30',
  library: 'bg-amber-500/15 text-amber-300 ring-amber-500/30',
  break: 'bg-slate-600/30 text-slate-300 ring-slate-500/30',
  lunch: 'bg-slate-600/30 text-slate-300 ring-slate-500/30',
  free_period: 'bg-teal-500/15 text-teal-300 ring-teal-500/30',
  special_event: 'bg-emerald-500/15 text-emerald-300 ring-emerald-500/30',
}

export function ClassroomTimetablePanel() {
  const [classrooms, setClassrooms] = useState<any[]>([])
  const [selectedCode, setSelectedCode] = useState('classroom_1')
  const [graceRules, setGraceRules] = useState<Record<string, number>>({})
  const [alerts, setAlerts] = useState<any[]>([])
  const [detailAlert, setDetailAlert] = useState<any | null>(null)
  const [savingId, setSavingId] = useState<number | null>(null)
  const [checking, setChecking] = useState(false)
  const [statusMsg, setStatusMsg] = useState<string | null>(null)
  const [error, setError] = useState<string | null>(null)

  const loadAll = async () => {
    try {
      setError(null)
      const [clsRes, alRes] = await Promise.all([api.getClassrooms(), api.getTimetableAlerts(true)])
      setClassrooms(clsRes.classrooms ?? [])
      setGraceRules(clsRes.grace_rules_minutes ?? {})
      setAlerts(alRes.alerts ?? [])
    } catch (e: any) {
      setError(e?.message || 'Failed to load classroom timetables.')
    }
  }

  useEffect(() => {
    void loadAll()
  }, [])

  const activeClassroom = classrooms.find((c) => c.code === selectedCode) ?? classrooms[0]

  const handleEntryUpdate = async (entryId: number, patch: { activity_type?: string; approved_event?: boolean }) => {
    setSavingId(entryId)
    setStatusMsg(null)
    try {
      await api.updateTimetableEntry(entryId, patch)
      await loadAll()
      setStatusMsg('Timetable updated and persisted to database.')
    } catch (e: any) {
      setError(e?.message || 'Failed to update timetable entry.')
    } finally {
      setSavingId(null)
    }
  }

  const handleRuleUpdate = async (category: string, val: number) => {
    try {
      await api.updateTimetableRule(category, Math.max(0, Math.min(60, val)))
      setGraceRules((prev) => ({ ...prev, [category]: val }))
      setStatusMsg(`Updated ${category} persistence threshold to ${val} min.`)
    } catch (e: any) {
      setError(e?.message || 'Failed to update persistence threshold.')
    }
  }

  const handleRunCheck = async () => {
    setChecking(true)
    setStatusMsg(null)
    try {
      const res = await api.checkTimetableWaste({})
      await loadAll()
      setStatusMsg(
        `Timetable check completed: ${res.alerts_created} new alert(s), ${res.alerts_updated} updated.`
      )
    } catch (e: any) {
      setError(e?.message || 'Failed to run timetable energy check.')
    } finally {
      setChecking(false)
    }
  }

  const handleAlertAction = async (id: number, status: 'confirmed' | 'rejected' | 'resolved') => {
    try {
      await api.patchTimetableAlert(id, status)
      await loadAll()
    } catch (e: any) {
      setError(e?.message || 'Failed to update timetable alert.')
    }
  }

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-2xl border border-white/10 bg-[#1B2336]/80 p-5 shadow-lg backdrop-blur-md">
        <div className="flex items-center gap-3">
          <div className="rounded-xl bg-emerald-500/15 p-2.5 text-emerald-400 ring-1 ring-emerald-500/30">
            <CalendarClock className="h-5 w-5" />
          </div>
          <div>
            <h2 className="urja-section-title text-white">CLASSROOM TIMETABLE & ENERGY MONITORING</h2>
            <p className="urja-secondary text-slate-400">
              College Operating Hours: <span className="font-mono text-slate-200">09:00 AM – 05:00 PM IST</span> •
              Distinguishes <span className="text-amber-300">scheduled unoccupied</span> from{' '}
              <span className="text-slate-300">confirmed physically empty</span>
            </p>
          </div>
        </div>

        <button
          onClick={handleRunCheck}
          disabled={checking}
          className="flex items-center gap-2 rounded-xl bg-emerald-600 px-4 py-2 text-sm font-semibold text-white transition hover:bg-emerald-500 disabled:opacity-50"
        >
          <Play className="h-4 w-4" />
          {checking ? 'Checking...' : 'Run Timetable Energy Check'}
        </button>
      </div>

      {error && (
        <div className="rounded-xl border border-rose-500/40 bg-rose-950/60 px-4 py-3 text-sm text-rose-200">
          {error}
        </div>
      )}
      {statusMsg && (
        <div className="rounded-xl border border-emerald-500/30 bg-emerald-950/40 px-4 py-3 text-sm text-emerald-200">
          {statusMsg}
        </div>
      )}

      {/* Classroom Tabs */}
      <div className="grid grid-cols-2 gap-3 lg:grid-cols-4">
        {classrooms.map((cls) => {
          const active = cls.code === activeClassroom?.code
          return (
            <button
              key={cls.code}
              onClick={() => setSelectedCode(cls.code)}
              className={`rounded-full border px-5 py-3 text-left transition ${
                active
                  ? 'border-emerald-400/60 bg-gradient-to-r from-emerald-500/25 to-sky-500/15 shadow-md'
                  : 'border-white/15 bg-[#1B2336]/80 hover:border-white/30'
              }`}
            >
              <div className="flex items-center justify-between gap-2">
                <p className="urja-card-title text-white">{cls.name}</p>
                <span className="urja-label rounded-full bg-emerald-500/20 px-2.5 py-0.5 font-mono uppercase text-emerald-300">
                  {cls.class_name}
                </span>
              </div>
              <p className="urja-secondary mt-0.5 text-slate-400">
                {cls.timetable?.length ?? 0} slots • 09:00–17:00
              </p>
            </button>
          )
        })}
      </div>

      {/* Editable Timetable Table */}
      {activeClassroom && (
        <div className="rounded-2xl border border-white/10 bg-[#1B2336]/80 p-5 shadow-lg backdrop-blur-md">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-2">
            <div>
              <h3 className="urja-card-title text-white">
                {activeClassroom.name} – {activeClassroom.class_name} Timetable
              </h3>
              <p className="urja-secondary text-slate-400">
                Changes save immediately to the backend database. Break and Lunch slots are common across classrooms.
              </p>
            </div>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left">
              <thead className="border-b border-white/10 text-slate-400">
                <tr>
                  <th className="py-2.5 pr-4">Period</th>
                  <th className="py-2.5 pr-4">Time (IST)</th>
                  <th className="py-2.5 pr-4">Scheduled Activity</th>
                  <th className="py-2.5 pr-4">Edit Activity</th>
                  <th className="py-2.5 pr-4">Approved Event Override</th>
                  <th className="py-2.5">Expected Classroom Load</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-white/5">
                {activeClassroom.timetable.map((slot: any) => {
                  const isUnoccupied =
                    !slot.approved_event &&
                    ['library', 'laboratory', 'break', 'lunch', 'free_period'].includes(slot.activity_type)
                  return (
                    <tr key={slot.id} className="hover:bg-white/[0.02]">
                      <td className="py-2.5 pr-4 font-semibold text-white">{slot.period_label}</td>
                      <td className="py-2.5 pr-4 font-mono text-slate-300">
                        {slot.start_time}–{slot.end_time}
                      </td>
                      <td className="py-2.5 pr-4">
                        <span
                          className={`inline-block rounded-md px-2.5 py-0.5 text-xs font-semibold capitalize ring-1 ${
                            ACTIVITY_BADGE[slot.activity_type] ?? 'bg-slate-700 text-slate-200 ring-white/10'
                          }`}
                        >
                          {slot.activity_type.replace('_', ' ')}
                        </span>
                      </td>
                      <td className="py-2.5 pr-4">
                        <select
                          aria-label={`Activity for ${slot.period_label}`}
                          value={slot.activity_type}
                          disabled={savingId === slot.id}
                          onChange={(e) => handleEntryUpdate(slot.id, { activity_type: e.target.value })}
                          className="rounded-lg border border-white/15 bg-slate-900 px-2.5 py-1.5 text-xs text-white focus:border-emerald-400 focus:outline-none"
                        >
                          {ACTIVITY_OPTIONS.map((opt) => (
                            <option key={opt.value} value={opt.value}>
                              {opt.label}
                            </option>
                          ))}
                        </select>
                      </td>
                      <td className="py-2.5 pr-4">
                        <button
                          onClick={() => handleEntryUpdate(slot.id, { approved_event: !slot.approved_event })}
                          disabled={savingId === slot.id}
                          className={`inline-flex items-center gap-1.5 rounded-lg px-2.5 py-1 text-xs font-medium ring-1 transition ${
                            slot.approved_event
                              ? 'bg-emerald-500/20 text-emerald-300 ring-emerald-500/40'
                              : 'bg-slate-800 text-slate-400 ring-white/10 hover:text-slate-200'
                          }`}
                        >
                          <ShieldCheck className="h-3.5 w-3.5" />
                          {slot.approved_event ? 'Approved (Alerts Suppressed)' : 'Normal Schedule'}
                        </button>
                      </td>
                      <td className="py-2.5 text-xs">
                        {isUnoccupied ? (
                          <span className="text-amber-300">Scheduled Unoccupied (AC/Lights OFF)</span>
                        ) : (
                          <span className="text-emerald-300">Active / Permitted</span>
                        )}
                      </td>
                    </tr>
                  )
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Configurable Persistence Thresholds */}
      <div className="rounded-2xl border border-white/10 bg-[#1B2336]/80 p-5 shadow-lg backdrop-blur-md">
        <div className="mb-3 flex items-center gap-2">
          <Sliders className="h-4 w-4 text-sky-400" />
          <h3 className="urja-card-title text-white">Persistence Grace Thresholds (Minutes)</h3>
        </div>
        <div className="grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
          {Object.entries(graceRules).map(([cat, mins]) => (
            <label key={cat} className="rounded-xl border border-white/10 bg-slate-900/60 p-3">
              <span className="urja-label block font-mono uppercase text-slate-400">{cat.replace('_', ' ')}</span>
              <div className="mt-1.5 flex items-center gap-2">
                <Clock className="h-4 w-4 text-sky-400" />
                <input
                  type="number"
                  min={0}
                  max={60}
                  value={mins}
                  onChange={(e) => void handleRuleUpdate(cat, Number(e.target.value))}
                  className="w-20 rounded-md border border-white/15 bg-slate-800 px-2 py-1 font-mono text-sm text-white"
                />
                <span className="text-xs text-slate-400">min</span>
              </div>
            </label>
          ))}
        </div>
      </div>

      {/* Timetable Waste Alerts */}
      <div className="rounded-2xl border border-white/10 bg-[#1B2336]/80 p-5 shadow-lg backdrop-blur-md">
        <h3 className="urja-card-title mb-3 text-white">Timetable-Aware Energy Waste Alerts ({alerts.length})</h3>
        {alerts.length ? (
          <div className="space-y-3">
            {alerts.map((a) => (
              <div
                key={a.id}
                className="flex flex-wrap items-start justify-between gap-4 rounded-xl border border-white/10 bg-slate-900/60 p-4"
              >
                <div className="space-y-1">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="rounded bg-rose-500/20 px-2 py-0.5 font-mono text-xs font-semibold uppercase text-rose-300">
                      {a.severity}
                    </span>
                    <span className="rounded bg-amber-500/15 px-2 py-0.5 font-mono text-xs text-amber-300">
                      {a.classroom_name} ({a.class_name})
                    </span>
                    <span className="rounded bg-white/5 px-2 py-0.5 font-mono text-xs text-slate-300">
                      Scheduled: {a.scheduled_activity}
                    </span>
                    {a.is_demo && (
                      <span className="rounded bg-purple-500/20 px-2 py-0.5 font-mono text-xs text-purple-300">
                        DEMO
                      </span>
                    )}
                  </div>
                  <p className="text-base font-semibold text-white">
                    {a.appliance_name} — Expected {a.expected_state}, Actual {a.actual_state}
                  </p>
                  <p className="font-mono text-xs text-slate-300">
                    Power: {a.power_kw} kW • Duration: {a.duration_minutes} min • Est. Extra Waste:{' '}
                    {a.estimated_extra_kwh} kWh
                  </p>
                  <p className="urja-secondary text-slate-400">{a.suggested_action}</p>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <button
                    onClick={() => setDetailAlert(a)}
                    className="flex items-center gap-1 rounded-lg bg-slate-800 px-2.5 py-1.5 text-xs text-slate-200 ring-1 ring-white/10 hover:bg-slate-700"
                  >
                    <Eye className="h-3.5 w-3.5" /> Details
                  </button>
                  {a.status === 'pending_confirmation' ? (
                    <>
                      <button
                        onClick={() => void handleAlertAction(a.id, 'confirmed')}
                        className="flex items-center gap-1 rounded-lg bg-emerald-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-emerald-500"
                      >
                        <CheckCircle2 className="h-3.5 w-3.5" /> Confirm
                      </button>
                      <button
                        onClick={() => void handleAlertAction(a.id, 'rejected')}
                        className="flex items-center gap-1 rounded-lg bg-slate-700 px-3 py-1.5 text-xs font-semibold text-slate-200 hover:bg-slate-600"
                      >
                        <XCircle className="h-3.5 w-3.5" /> Reject
                      </button>
                    </>
                  ) : (
                    <>
                      <span className="rounded-full bg-white/10 px-3 py-1 font-mono text-xs capitalize text-slate-200">
                        {a.status}
                      </span>
                      {a.status !== 'resolved' && (
                        <button
                          onClick={() => void handleAlertAction(a.id, 'resolved')}
                          className="rounded-lg bg-sky-600 px-2.5 py-1 text-xs font-semibold text-white hover:bg-sky-500"
                        >
                          Resolve
                        </button>
                      )}
                    </>
                  )}
                </div>
              </div>
            ))}
          </div>
        ) : (
          <p className="urja-secondary text-slate-400">
            No timetable energy waste alerts detected yet. Click &ldquo;Run Timetable Energy Check&rdquo; above to
            evaluate current appliance states against scheduled activities.
          </p>
        )}
      </div>

      {/* Details Modal */}
      {detailAlert && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/75 p-4 backdrop-blur-sm">
          <div className="w-full max-w-lg rounded-2xl border border-white/15 bg-[#1B2336] p-6 shadow-2xl">
            <h4 className="urja-card-title text-white">Alert Evidence & Details</h4>
            <p className="urja-secondary mt-1 text-slate-300">
              {detailAlert.classroom_name} ({detailAlert.class_name}) — {detailAlert.appliance_name}
            </p>
            <pre className="mt-3 max-h-64 overflow-auto rounded-xl bg-slate-950/80 p-3 font-mono text-xs text-slate-200">
              {JSON.stringify(detailAlert.evidence, null, 2)}
            </pre>
            <div className="mt-4 flex justify-end">
              <button
                onClick={() => setDetailAlert(null)}
                className="rounded-lg bg-emerald-600 px-4 py-1.5 text-sm font-semibold text-white hover:bg-emerald-500"
              >
                Close
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  )
}
