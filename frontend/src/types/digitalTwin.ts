import { Building, SourceType, WasteAlert } from '../services/api'

export type ApplianceCategory = 'ac' | 'lighting' | 'lab_equipment' | 'water_pump' | 'residual'

export interface ApplianceTwin {
  id: string
  name: string
  category: ApplianceCategory
  estimatedPowerW: number
  isActive: boolean
}

export interface RoomTwin {
  id: string
  name: string
  appliances: ApplianceTwin[]
}

export interface FloorTwin {
  floorNumber: number
  label: string
  rooms: RoomTwin[]
}

export interface BuildingTwin {
  code: string
  name: string
  aggregatePowerKw: number
  solarKw: number
  gridImportKw: number
  residualW: number
  activeAlertsCount: number
  floors: FloorTwin[]
}

export interface CampusTwin {
  sourceType: SourceType
  buildings: BuildingTwin[]
}

/**
 * Derives the 3D Digital Twin hierarchy directly from the live aggregate,
 * NILM prediction, and alert states — never duplicating appliance state.
 */
export function buildBuildingTwinState(
  building: Building,
  overview: any,
  latestNilm: any | null,
  alerts: WasteAlert[],
): BuildingTwin {
  const acW = latestNilm?.ac_w ?? 0
  const lightingW = latestNilm?.lighting_w ?? 0
  const labW = latestNilm?.lab_w ?? 0
  const pumpW = latestNilm?.pump_w ?? 0
  const residualW = latestNilm?.residual_w ?? 0

  return {
    code: building.code,
    name: building.name,
    aggregatePowerKw: overview?.latest_power_kw ?? 0,
    solarKw: overview?.solar_kw ?? 0,
    gridImportKw: overview?.grid_import_kw ?? 0,
    residualW,
    activeAlertsCount: alerts.filter((a) => a.status === 'pending_confirmation').length,
    floors: [
      {
        floorNumber: 0,
        label: 'Ground Floor / Utility',
        rooms: [
          {
            id: `${building.code}-pump-room`,
            name: 'Utility & Pump Room',
            appliances: [
              {
                id: `${building.code}-pump-a`,
                name: 'Water Pump A',
                category: 'water_pump',
                estimatedPowerW: Math.round(pumpW),
                isActive: pumpW >= 100,
              },
            ],
          },
        ],
      },
      {
        floorNumber: 1,
        label: 'Main Operational Floor',
        rooms: [
          {
            id: `${building.code}-zone-1`,
            name: 'Primary Zone',
            appliances: [
              {
                id: `${building.code}-ac-1`,
                name: 'AC System',
                category: 'ac',
                estimatedPowerW: Math.round(acW),
                isActive: acW >= 200,
              },
              {
                id: `${building.code}-light-1`,
                name: 'Lighting Circuit',
                category: 'lighting',
                estimatedPowerW: Math.round(lightingW),
                isActive: lightingW >= 100,
              },
              {
                id: `${building.code}-lab-1`,
                name: 'Lab / Equipment',
                category: 'lab_equipment',
                estimatedPowerW: Math.round(labW),
                isActive: labW >= 100,
              },
            ],
          },
        ],
      },
    ],
  }
}
