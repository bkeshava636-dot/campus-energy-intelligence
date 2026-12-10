export type SourceType = 'simulated' | 'combed' | 'real_hybrid'

export interface Building {
  id: number
  code: string
  name: string
  open_time: string
  close_time: string
  max_capacity_kw: number
}

export interface WasteAlert {
  id: number
  building_id: number
  detected_at: string
  time_range_start?: string | null
  time_range_end?: string | null
  alert_type: string
  severity: string
  confidence: string
  category: string
  issue_title: string
  estimated_power_kw: number
  estimated_extra_kwh?: number | null
  evidence: Record<string, unknown>
  has_occupancy_telemetry: boolean
  has_water_telemetry: boolean
  suggested_action: string
  status: string
}

async function requestJson<T>(url: string, init?: RequestInit): Promise<T> {
  const res = await fetch(url, init)
  if (!res.ok) {
    const text = await res.text()
    throw new Error(`API ${res.status}: ${text || res.statusText}`)
  }
  return res.json() as Promise<T>
}

export const api = {
  getBuildings: () => requestJson<Building[]>('/api/v1/buildings'),

  getOverview: (code: string, sourceType: SourceType) =>
    requestJson<any>(`/api/v1/buildings/${code}/overview?source_type=${sourceType}`),

  getNilmStatus: () => requestJson<any>('/api/v1/nilm/status'),

  runNilm: (code: string, sourceType: SourceType, model?: string) =>
    requestJson<any>(
      `/api/v1/buildings/${code}/nilm/run?source_type=${sourceType}${model ? `&model_name=${model}` : ''}`,
      { method: 'POST' }
    ),

  getNilm: (code: string, sourceType: SourceType, model?: string) =>
    requestJson<any[]>(
      `/api/v1/buildings/${code}/nilm?source_type=${sourceType}${model ? `&model_name=${model}` : ''}`
    ),

  getValidation: (code: string, sourceType: SourceType, model?: string) =>
    requestJson<any>(
      `/api/v1/buildings/${code}/validation?source_type=${sourceType}${model ? `&model_name=${model}` : ''}`
    ),

  getAlerts: (code: string) =>
    requestJson<WasteAlert[]>(`/api/v1/alerts?building_code=${code}`),

  updateAlert: (id: number, status: 'confirmed' | 'rejected') =>
    requestJson<WasteAlert>(`/api/v1/alerts/${id}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ status, reviewed_by: 'campus_admin' }),
    }),

  getForecast: (code: string, sourceType: SourceType) =>
    requestJson<any>(`/api/v1/buildings/${code}/forecast?source_type=${sourceType}`),

  getExperiments: () => requestJson<{ experiments: any[] }>('/api/v1/experiments/results'),

  runOptimisation: (payload: {
    building_code: string
    target_date: string
    appliance_name: string
    required_hours: number
    allowed_start_hour: number
    allowed_end_hour: number
  }) =>
    requestJson<any>('/api/v1/optimisation/run', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  getTwinHierarchy: (model?: string) =>
    requestJson<any>(`/api/v1/twin/hierarchy${model ? `?model_name=${model}` : ''}`),
  toggleTwinAppliance: (applianceId: string, enabled: boolean) =>
    requestJson<any>(`/api/v1/twin/appliances/${applianceId}/state`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ enabled }),
    }),

  updateTwinAppliancePower: (applianceId: string, ratedPowerKw: number) =>
    requestJson<any>(`/api/v1/twin/appliances/${applianceId}/power`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ rated_power_kw: ratedPowerKw }),
    }),

  injectTwinScenario: (payload: {
    scenario_type: string
    building_id: string
    affected_appliance_id?: string
    duration_minutes?: number
    intensity?: number
  }) =>
    requestJson<any>('/api/v1/twin/scenarios', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  clearTwinScenarios: () =>
    requestJson<any>('/api/v1/twin/scenarios', {
      method: 'DELETE',
    }),
  controlTwinSim: (action: string, steps = 1) =>
    requestJson<any>('/api/v1/twin/control', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ action, steps }),
    }),

  // Classroom Timetable & Timetable Waste Detection
  getClassrooms: () => requestJson<any>('/api/v1/classrooms'),

  updateTimetableEntry: (
    entryId: number,
    payload: {
      activity_type?: string
      approved_event?: boolean
      notes?: string | null
      period_label?: string
      start_time?: string
      end_time?: string
    }
  ) =>
    requestJson<any>(`/api/v1/timetables/${entryId}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  updateTimetableRule: (category: string, graceMinutes: number) =>
    requestJson<any>(`/api/v1/timetables/rules/${category}`, {
      method: 'PUT',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ grace_minutes: graceMinutes }),
    }),

  getApprovedEvents: () => requestJson<{ events: any[] }>('/api/v1/timetables/approved-events'),

  createApprovedEvent: (payload: {
    classroom_code: string
    event_date: string
    start_time: string
    end_time: string
    title: string
  }) =>
    requestJson<any>('/api/v1/timetables/approved-events', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    }),

  deleteApprovedEvent: (eventId: number) =>
    requestJson<any>(`/api/v1/timetables/approved-events/${eventId}`, { method: 'DELETE' }),

  checkTimetableWaste: (payload?: {
    ts?: string
    duration_override_minutes?: number
    appliance_overrides?: any[]
    is_demo?: boolean
  }) =>
    requestJson<any>('/api/v1/timetables/check', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload ?? {}),
    }),

  getTimetableAlerts: (includeDemo = true) =>
    requestJson<{ alerts: any[] }>(`/api/v1/timetables/alerts?include_demo=${includeDemo}`),

  patchTimetableAlert: (alertId: number, status: 'confirmed' | 'rejected' | 'resolved') =>
    requestJson<any>(`/api/v1/timetables/alerts/${alertId}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ status, reviewed_by: 'campus_admin' }),
    }),

  // URJASETU Live Campus Demo
  getDemoStatus: () => requestJson<any>('/api/v1/demo/status'),
  startDemo: () => requestJson<any>('/api/v1/demo/start', { method: 'POST' }),
  stepDemo: () => requestJson<any>('/api/v1/demo/step', { method: 'POST' }),
  pauseDemo: () => requestJson<any>('/api/v1/demo/pause', { method: 'POST' }),
  resumeDemo: () => requestJson<any>('/api/v1/demo/resume', { method: 'POST' }),
  restartDemo: () => requestJson<any>('/api/v1/demo/restart', { method: 'POST' }),
  exitDemo: () => requestJson<any>('/api/v1/demo/exit', { method: 'POST' }),
}
