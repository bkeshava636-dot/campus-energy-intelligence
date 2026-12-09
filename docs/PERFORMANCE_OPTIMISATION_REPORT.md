# Performance Optimisation Report — Campus Energy Intelligence

**Date:** 2026-12-10

---

## 1. Frontend Bundle & Code Splitting (`frontend/vite.config.ts`, `frontend/src/App.tsx`)
- Implemented `React.lazy(() => import('./components/DigitalCampusTwin3D'))` with `<Suspense>` fallback so Three.js is downloaded **only** when the user opens the **3D Digital Twin** tab.
- Configured Vite `manualChunks` separating `vendor-three` and `vendor-recharts` from the main application shell.

| Chunk | Before (Raw / Gzip) | After (Raw / Gzip) | Notes |
| :--- | :---: | :---: | :--- |
| **Main App Entry (`index-*.js`)** | `1,088.37 kB` / `291.64 kB` | **`29.51 kB` / `8.45 kB`** | **-97.3% initial JS payload** |
| **3D Twin (`DigitalCampusTwin3D-*.js`)** | Bundled in entry | `29.82 kB` / `8.20 kB` | Lazy-loaded on tab click |
| **Three.js (`vendor-three-*.js`)** | Bundled in entry | `466.67 kB` / `117.43 kB` | Lazy-loaded on tab click |
| **Recharts (`vendor-recharts-*.js`)** | Bundled in entry | `561.83 kB` / `159.37 kB` | Cached separately |

---

## 2. Backend NILM Inference Latency (Measured on 24 Aggregate Samples)
Measured via `time.perf_counter()` calling `infer_from_aggregate_records`:
- **Threshold (`threshold`)**: `4.88 ms`
- **FHMM (`fhmm`)**: `3.06 ms`
- **Seq2Point (`seq2point`, PyTorch CPU)**: `13.78 ms`

Caching per-building `FhmmNilmModel` instances in `TwinRuntime.get_nilm_model()` eliminates repeated KMeans/state-table allocation during 4-second 3D Twin polling.
