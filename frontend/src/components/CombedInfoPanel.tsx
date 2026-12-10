import { Award, Database, Info } from 'lucide-react'

interface CombedInfoPanelProps {
  nilmExperiment?: any
}

const DEFAULT_COMBED_MODELS = [
  {
    name: 'Threshold',
    key: 'threshold',
    overall_mae_w: 1315.12,
    explained_pct: 37.0,
    residual_pct: 63.0,
    ac_mae: 1922.79,
    light_mae: 1006.06,
    lab_mae: 1016.5,
    best: false,
  },
  {
    name: 'FHMM',
    key: 'fhmm',
    overall_mae_w: 1113.55,
    explained_pct: 43.6,
    residual_pct: 56.4,
    ac_mae: 2215.84,
    light_mae: 804.95,
    lab_mae: 319.88,
    best: false,
  },
  {
    name: 'Seq2Point',
    key: 'seq2point',
    overall_mae_w: 683.24,
    explained_pct: 43.9,
    residual_pct: 56.1,
    ac_mae: 1427.31,
    light_mae: 484.07,
    lab_mae: 138.36,
    best: true,
  },
]

export function CombedInfoPanel({ nilmExperiment }: CombedInfoPanelProps) {
  const modelsFromApi = nilmExperiment?.models
  const rows = modelsFromApi
    ? ['threshold', 'fhmm', 'seq2point']
        .filter((k) => modelsFromApi[k])
        .map((k) => {
          const m = modelsFromApi[k]
          return {
            name: k === 'seq2point' ? 'Seq2Point' : k === 'fhmm' ? 'FHMM' : 'Threshold',
            key: k,
            overall_mae_w: m.overall_mae_w,
            explained_pct: +(m.fraction_energy_explained * 100).toFixed(1),
            residual_pct: +(m.residual_fraction * 100).toFixed(1),
            ac_mae: m.per_category?.ac?.mae_w ?? '-',
            light_mae: m.per_category?.lighting?.mae_w ?? '-',
            lab_mae: m.per_category?.lab_equipment?.mae_w ?? '-',
            best: k === 'seq2point',
          }
        })
    : DEFAULT_COMBED_MODELS

  return (
    <section className="rounded-2xl border border-sky-500/25 bg-[#131A26] p-5 shadow-lg ">
      <div className="flex flex-wrap items-start justify-between gap-3 border-b border-white/[0.08] pb-4">
        <div className="flex items-center gap-3">
          <div className="rounded-xl bg-sky-500/15 p-2.5 text-sky-400 ring-1 ring-sky-500/30">
            <Database className="h-5 w-5" />
          </div>
          <div>
            <p className="urja-label font-mono uppercase tracking-wider text-sky-300">
              Offline Public Benchmark • IIIT Delhi
            </p>
            <h2 className="urja-section-title text-white">DATASET: IIITD COMBED (Academic Block)</h2>
          </div>
        </div>
        <span className="rounded-full bg-amber-500/15 px-3 py-1 font-mono text-xs font-medium text-amber-300 ring-1 ring-amber-500/30">
          Submeter Coverage: 47.06% (Incomplete Coverage)
        </span>
      </div>

      <div className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-3 lg:grid-cols-5">
        <div className="rounded-xl border border-white/[0.08] bg-slate-900/60 p-3">
          <p className="urja-label text-slate-400">Training Data</p>
          <p className="mt-1 font-mono text-lg font-bold text-white tabular-nums">58,133 samples</p>
          <p className="urja-secondary text-slate-400">484.4 hours (20.2 days)</p>
        </div>
        <div className="rounded-xl border border-white/[0.08] bg-slate-900/60 p-3">
          <p className="urja-label text-slate-400">Testing Data (Held-Out)</p>
          <p className="mt-1 font-mono text-lg font-bold text-white tabular-nums">24,915 samples</p>
          <p className="urja-secondary text-slate-400">207.6 hours (8.65 days)</p>
        </div>
        <div className="rounded-xl border border-white/[0.08] bg-slate-900/60 p-3">
          <p className="urja-label text-slate-400">Total Dataset</p>
          <p className="mt-1 font-mono text-lg font-bold text-white tabular-nums">83,048 samples</p>
          <p className="urja-secondary text-slate-400">692.1 hours (28.84 days)</p>
        </div>
        <div className="rounded-xl border border-white/[0.08] bg-slate-900/60 p-3">
          <p className="urja-label text-slate-400">Sampling Interval</p>
          <p className="mt-1 font-mono text-lg font-bold text-emerald-400">30 seconds</p>
          <p className="urja-secondary text-slate-400">Chronological split</p>
        </div>
        <div className="rounded-xl border border-white/[0.08] bg-slate-900/60 p-3">
          <p className="urja-label text-slate-400">Mapped Categories</p>
          <p className="mt-1 text-sm font-semibold text-white">AC | Lighting | Lab Equipment</p>
          <p className="urja-secondary text-rose-300">Missing: Water Pump</p>
        </div>
      </div>

      <div className="mt-3 grid grid-cols-1 gap-2 rounded-xl border border-white/[0.08] bg-slate-900/40 px-4 py-2.5 font-mono text-xs text-slate-300 sm:grid-cols-2">
        <div>
          <span className="text-slate-400">Training Period:</span> 2014-06-02 07:56 UTC → 2014-06-22 12:22 UTC
        </div>
        <div>
          <span className="text-slate-400">Testing Period:</span> 2014-06-22 12:22:30 UTC → 2014-07-01 03:59:30 UTC
        </div>
      </div>

      <div className="mt-5">
        <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
          <h3 className="urja-card-title text-white">Offline COMBED NILM Model Benchmark</h3>
          <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-500/15 px-3 py-1 text-xs font-semibold text-emerald-300 ring-1 ring-emerald-500/30">
            <Award className="h-3.5 w-3.5" /> Best Reported Benchmark: Seq2Point (683.24 W MAE)
          </span>
        </div>

        <div className="overflow-x-auto">
          <table className="w-full text-left">
            <thead className="border-b border-white/[0.08] text-slate-400">
              <tr>
                <th className="py-2 pr-4">Model</th>
                <th className="py-2 pr-4">Train / Test Samples</th>
                <th className="py-2 pr-4">Overall MAE (W)</th>
                <th className="py-2 pr-4">Energy Explained</th>
                <th className="py-2 pr-4">Residual Energy</th>
                <th className="py-2">Category MAE (AC / Light / Lab)</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-white/5 font-mono">
              {rows.map((r) => (
                <tr key={r.key} className={r.best ? 'bg-emerald-500/10' : ''}>
                  <td className="py-2.5 pr-4 font-sans font-semibold text-white">
                    {r.name}{' '}
                    {r.best && (
                      <span className="ml-1.5 rounded bg-emerald-500/20 px-1.5 py-0.5 text-xs text-emerald-300">
                        Best
                      </span>
                    )}
                  </td>
                  <td className="py-2.5 pr-4 text-slate-300">58,133 / 24,915 (484.4h / 207.6h)</td>
                  <td className="py-2.5 pr-4 font-bold text-white">{r.overall_mae_w} W</td>
                  <td className="py-2.5 pr-4 text-sky-300">{r.explained_pct}%</td>
                  <td className="py-2.5 pr-4 text-slate-300">{r.residual_pct}%</td>
                  <td className="py-2.5 text-slate-300">
                    {r.ac_mae} W / {r.light_mae} W / {r.lab_mae} W
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <p className="mt-4 flex items-start gap-2 rounded-lg border border-white/[0.08] bg-slate-900/50 px-3 py-2 text-xs text-slate-300">
        <Info className="mt-0.5 h-4 w-4 shrink-0 text-sky-400" />
        <span>
          The COMBED benchmark uses a chronological train/test split. Model predictions are evaluated on held-out data
          that was not used for training. Offline benchmark figures are distinct from live simulated inference.
        </span>
      </p>
    </section>
  )
}
