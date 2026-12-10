import { useEffect, useRef, useState } from 'react'
import * as THREE from 'three'
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js'
import { api } from '../services/api'

type VisualMode = 'normal' | 'heatmap' | 'status' | 'waste' | 'flow'
type DataMode = 'ground_truth' | 'nilm'

export default function DigitalCampusTwin3D() {
  const containerRef = useRef<HTMLDivElement | null>(null)
  const [hierarchy, setHierarchy] = useState<any>(null)
  const [visualMode, setVisualMode] = useState<VisualMode>('normal')
  const [dataMode, setDataMode] = useState<DataMode>('ground_truth')
  const [selectedBuildingId, setSelectedBuildingId] = useState<string | null>(null)
  const [selectedFloorId, setSelectedFloorId] = useState<string>('all')
  const [selectedRoomId, setSelectedRoomId] = useState<string | null>(null)
  const [selectedAppId, setSelectedAppId] = useState<string | null>(null)
  const [searchQuery, setSearchQuery] = useState<string>('')
  const [editPowerKw, setEditPowerKw] = useState<string>('')
  const [webglOk, setWebglOk] = useState<boolean>(true)
  const [error, setError] = useState<string | null>(null)

  const sceneRefs = useRef<{
    scene?: THREE.Scene
    camera?: THREE.PerspectiveCamera
    renderer?: THREE.WebGLRenderer
    controls?: OrbitControls
    buildingGroups: Map<string, any>
    roomMeshes: Map<string, any>
    appMeshes: Map<string, any>
    flowGroup: THREE.Group
    camPos: THREE.Vector3
    camLook: THREE.Vector3
    animating: boolean
  }>({
    buildingGroups: new Map(),
    roomMeshes: new Map(),
    appMeshes: new Map(),
    flowGroup: new THREE.Group(),
    camPos: new THREE.Vector3(0, 42, 62),
    camLook: new THREE.Vector3(0, 0, 2),
    animating: false,
  })

  const refreshHierarchy = async () => {
    try {
      const data = await api.getTwinHierarchy()
      setHierarchy(data)
      setError(null)
    } catch (e: any) {
      setError(e?.message || 'Failed to load 3D Twin hierarchy')
    }
  }

  useEffect(() => {
    refreshHierarchy()
    const timer = setInterval(refreshHierarchy, 4000)
    return () => clearInterval(timer)
  }, [])

  // Initialize Three.js scene once
  useEffect(() => {
    const el = containerRef.current
    if (!el) return

    try {
      const testCanvas = document.createElement('canvas')
      if (!testCanvas.getContext('webgl') && !testCanvas.getContext('experimental-webgl')) {
        setWebglOk(false)
        return
      }
    } catch {
      setWebglOk(false)
      return
    }

    const w = el.clientWidth || 800
    const h = el.clientHeight || 560

    const scene = new THREE.Scene()
    scene.fog = new THREE.FogExp2(0x0b1120, 0.0045)

    const camera = new THREE.PerspectiveCamera(45, w / h, 0.5, 350)
    camera.position.copy(sceneRefs.current.camPos)

    const renderer = new THREE.WebGLRenderer({ antialias: true, powerPreference: 'high-performance' })
    renderer.setSize(w, h)
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2))
    renderer.shadowMap.enabled = true
    el.appendChild(renderer.domElement)

    const controls = new OrbitControls(camera, renderer.domElement)
    controls.enableDamping = true
    controls.maxPolarAngle = Math.PI / 2.05
    controls.minDistance = 6
    controls.maxDistance = 130
    controls.target.copy(sceneRefs.current.camLook)

    scene.add(new THREE.HemisphereLight(0xdbeafe, 0x1e293b, 0.9))
    const dir = new THREE.DirectionalLight(0xffffff, 1.1)
    dir.position.set(35, 55, 30)
    dir.castShadow = true
    scene.add(dir)

    // Ground & roads
    const ground = new THREE.Mesh(
      new THREE.PlaneGeometry(160, 130),
      new THREE.MeshStandardMaterial({ color: 0x1e293b, roughness: 0.95 })
    )
    ground.rotation.x = -Math.PI / 2
    ground.receiveShadow = true
    scene.add(ground)

    const roadMat = new THREE.MeshStandardMaterial({ color: 0x334155 })
    const rNS = new THREE.Mesh(new THREE.BoxGeometry(6, 0.06, 95), roadMat)
    rNS.position.set(0, 0.03, 2)
    const rEW = new THREE.Mesh(new THREE.BoxGeometry(105, 0.06, 6), roadMat)
    rEW.position.set(0, 0.03, 2)
    scene.add(rNS, rEW, sceneRefs.current.flowGroup)

    const raycaster = new THREE.Raycaster()
    const pointer = new THREE.Vector2()

    const onPointerDown = (ev: PointerEvent) => {
      const rect = renderer.domElement.getBoundingClientRect()
      pointer.x = ((ev.clientX - rect.left) / rect.width) * 2 - 1
      pointer.y = -((ev.clientY - rect.top) / rect.height) * 2 + 1
      raycaster.setFromCamera(pointer, camera)
      const hits = raycaster.intersectObjects(scene.children, true)
      for (const hit of hits) {
        const ud = hit.object.userData
        if (!ud?.type) continue
        if (ud.type === 'appliance') {
          setSelectedBuildingId(ud.buildingId)
          setSelectedFloorId(ud.floorId)
          setSelectedRoomId(ud.roomId)
          setSelectedAppId(ud.id)
          return
        }
        if (ud.type === 'room') {
          setSelectedBuildingId(ud.buildingId)
          setSelectedFloorId(ud.floorId)
          setSelectedRoomId(ud.id)
          setSelectedAppId(null)
          return
        }
        if (ud.type === 'building') {
          setSelectedBuildingId(ud.id)
          setSelectedFloorId('all')
          setSelectedRoomId(null)
          setSelectedAppId(null)
          return
        }
      }
    }

    renderer.domElement.addEventListener('pointerdown', onPointerDown)

    const onResize = () => {
      const nw = el.clientWidth || 800
      const nh = el.clientHeight || 560
      camera.aspect = nw / nh
      camera.updateProjectionMatrix()
      renderer.setSize(nw, nh)
    }
    window.addEventListener('resize', onResize)

    sceneRefs.current.scene = scene
    sceneRefs.current.camera = camera
    sceneRefs.current.renderer = renderer
    sceneRefs.current.controls = controls

    let rafId = 0
    const animate = () => {
      rafId = requestAnimationFrame(animate)
      if (sceneRefs.current.animating) {
        camera.position.lerp(sceneRefs.current.camPos, 0.08)
        controls.target.lerp(sceneRefs.current.camLook, 0.08)
        if (camera.position.distanceTo(sceneRefs.current.camPos) < 0.25) {
          sceneRefs.current.animating = false
        }
      }
      controls.update()
      renderer.render(scene, camera)
    }
    animate()

    return () => {
      cancelAnimationFrame(rafId)
      window.removeEventListener('resize', onResize)
      renderer.domElement.removeEventListener('pointerdown', onPointerDown)
      renderer.dispose()
      if (renderer.domElement.parentNode === el) el.removeChild(renderer.domElement)
    }
  }, [])

  // Build / update 3D meshes from hierarchy
  useEffect(() => {
    const { scene, buildingGroups, roomMeshes, appMeshes, flowGroup } = sceneRefs.current
    if (!scene || !hierarchy) return

    if (buildingGroups.size === 0) {
      const box1 = new THREE.BoxGeometry(1, 1, 1)
      hierarchy.buildings.forEach((b: any) => {
        const bGroup = new THREE.Group()
        bGroup.position.set(b.world_x, 0, b.world_z)
        const totalH = b.floors.reduce((s: number, f: any) => s + f.height_m, 0) + 0.4

        const shell = new THREE.Mesh(
          new THREE.BoxGeometry(b.width, totalH, b.depth),
          new THREE.MeshStandardMaterial({ color: 0x1e293b, transparent: true, opacity: 0.92 })
        )
        shell.position.y = totalH / 2
        shell.userData = { type: 'building', id: b.id }
        bGroup.add(shell)

        const roof = new THREE.Mesh(
          new THREE.BoxGeometry(b.width + 0.4, 0.35, b.depth + 0.4),
          new THREE.MeshStandardMaterial({ color: 0x334155 })
        )
        roof.position.y = totalH + 0.18
        bGroup.add(roof)

        const interior = new THREE.Group()
        interior.visible = false
        const floorGroups = new Map<string, THREE.Group>()

        b.floors.forEach((fl: any) => {
          const fGroup = new THREE.Group()
          fGroup.position.y = fl.elevation_m
          const slab = new THREE.Mesh(
            new THREE.BoxGeometry(b.width, 0.16, b.depth),
            new THREE.MeshStandardMaterial({ color: 0x334155 })
          )
          fGroup.add(slab)

          fl.rooms.forEach((rm: any) => {
            const rGroup = new THREE.Group()
            rGroup.position.set(rm.x, 0.16, rm.z)
            const rFloor = new THREE.Mesh(
              new THREE.BoxGeometry(rm.width - 0.3, 0.08, rm.depth - 0.3),
              new THREE.MeshStandardMaterial({ color: 0x475569 })
            )
            rFloor.userData = { type: 'room', id: rm.id, buildingId: b.id, floorId: fl.id }
            rGroup.add(rFloor)

            rm.appliances.forEach((app: any, idx: number) => {
              const ox = -rm.width * 0.28 + (idx % 3) * (rm.width * 0.26)
              const oz = idx < 3 ? -rm.depth * 0.2 : rm.depth * 0.2
              const mesh = new THREE.Mesh(
                box1,
                new THREE.MeshStandardMaterial({ color: 0x22c55e, emissive: 0x000000 })
              )
              mesh.scale.set(0.9, app.category === 'ac_system' ? 0.45 : 0.7, 0.6)
              mesh.position.set(ox, app.category === 'ac_system' || app.category === 'lighting' ? 2.2 : 0.6, oz)
              mesh.userData = { type: 'appliance', id: app.id, buildingId: b.id, floorId: fl.id, roomId: rm.id }
              rGroup.add(mesh)
              appMeshes.set(app.id, { mesh, data: app })
            })

            fGroup.add(rGroup)
            roomMeshes.set(rm.id, { floorMesh: rFloor, data: rm })
          })
          interior.add(fGroup)
          floorGroups.set(fl.id, fGroup)
        })

        bGroup.add(interior)
        scene.add(bGroup)
        buildingGroups.set(b.id, { group: bGroup, shell, roof, interior, floorGroups, data: b })
      })
    }

    // Sync visibility & colors
    const heatColor = (kw: number, ref: number) => {
      const r = Math.min(Math.max(kw / ref, 0), 1)
      if (r < 0.25) return 0x22c55e
      if (r < 0.55) return 0xeab308
      if (r < 0.8) return 0xf97316
      return 0xef4444
    }

    while (flowGroup.children.length > 0) flowGroup.remove(flowGroup.children[0])

    if (visualMode === 'flow') {
      const hub = new THREE.Vector3(0, 0.8, 2)
      const hubMesh = new THREE.Mesh(
        new THREE.SphereGeometry(1.1, 16, 16),
        new THREE.MeshBasicMaterial({ color: 0xfbbf24 })
      )
      hubMesh.position.copy(hub)
      flowGroup.add(hubMesh)

      hierarchy.buildings.forEach((b: any) => {
        const target = new THREE.Vector3(b.world_x, 1.5, b.world_z)
        const dist = hub.distanceTo(target)
        const solarRatio = b.aggregate_power_kw > 0 ? b.solar_power_kw / b.aggregate_power_kw : 0
        const color = solarRatio >= 0.5 ? 0xfbbf24 : 0x38bdf8
        const radius = Math.min(0.45, Math.max(0.12, (b.aggregate_power_kw || 1) / 35))
        const cyl = new THREE.Mesh(
          new THREE.CylinderGeometry(radius, radius, dist, 10),
          new THREE.MeshBasicMaterial({ color, transparent: true, opacity: 0.85 })
        )
        cyl.position.copy(hub).lerp(target, 0.5)
        cyl.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), target.clone().sub(hub).normalize())
        flowGroup.add(cyl)
      })
    }

    hierarchy.buildings.forEach((b: any) => {
      const bObj = buildingGroups.get(b.id)
      if (!bObj) return
      bObj.data = b
      const isEntered = selectedBuildingId === b.id
      bObj.shell.visible = !isEntered
      bObj.roof.visible = !isEntered
      bObj.interior.visible = isEntered

      if (isEntered) {
        bObj.floorGroups.forEach((fg: THREE.Group, fid: string) => {
          fg.visible = selectedFloorId === 'all' || selectedFloorId === fid
        })
      }

      if (visualMode === 'heatmap') bObj.shell.material.color.setHex(heatColor(b.aggregate_power_kw, 9.0))
      else if (visualMode === 'status') {
        bObj.shell.material.color.setHex(b.appliances_on > 0 ? 0x059669 : 0x334155)
      } else if (visualMode === 'waste') {
        const hasAlert = (hierarchy.alerts || []).some((a: any) => a.building_id === b.id)
        bObj.shell.material.color.setHex(hasAlert ? 0xef4444 : 0x1e293b)
      } else if (visualMode === 'flow') {
        const solarRatio = b.aggregate_power_kw > 0 ? b.solar_power_kw / b.aggregate_power_kw : 0
        bObj.shell.material.color.setHex(solarRatio >= 0.5 ? 0xd97706 : 0x0284c7)
      } else bObj.shell.material.color.setHex(0x1e293b)

      b.floors.forEach((fl: any) => {
        fl.rooms.forEach((rm: any) => {
          const rObj = roomMeshes.get(rm.id)
          if (rObj) {
            if (visualMode === 'heatmap') rObj.floorMesh.material.color.setHex(heatColor(rm.total_power_kw, 3.0))
            else if (visualMode === 'status') rObj.floorMesh.material.color.setHex(rm.total_power_kw > 0.05 ? 0x059669 : 0x334155)
            else if (visualMode === 'waste' && rm.alert) rObj.floorMesh.material.color.setHex(0xdc2626)
            else if (rm.id === selectedRoomId) rObj.floorMesh.material.color.setHex(0x0284c7)
            else rObj.floorMesh.material.color.setHex(0x475569)
          }
          rm.appliances.forEach((app: any) => {
            const aObj = appMeshes.get(app.id)
            if (aObj) {
              const isOn = app.operating_state === 'ON'
              let col = isOn ? 0x22c55e : 0x64748b
              if (visualMode === 'waste' && app.alert) col = 0xef4444
              else if (visualMode === 'heatmap') col = isOn ? heatColor(app.actual_power_kw, 2.0) : 0x334155
              aObj.mesh.material.color.setHex(col)
              aObj.mesh.material.emissive.setHex(isOn || app.alert ? col : 0x000000)
              aObj.mesh.material.emissiveIntensity = isOn || app.alert ? 0.5 : 0.0
            }
          })
        })
      })
    })
  }, [hierarchy, visualMode, selectedBuildingId, selectedFloorId, selectedRoomId])

  // Camera focus updates
  useEffect(() => {
    if (!hierarchy || !selectedBuildingId) return
    const b = hierarchy.buildings.find((x: any) => x.id === selectedBuildingId)
    if (!b) return
    sceneRefs.current.camPos.set(b.world_x, 22, b.world_z + 24)
    sceneRefs.current.camLook.set(b.world_x, 2.5, b.world_z)
    sceneRefs.current.animating = true
  }, [selectedBuildingId])

  const resetCamera = () => {
    setSelectedBuildingId(null)
    setSelectedFloorId('all')
    setSelectedRoomId(null)
    setSelectedAppId(null)
    sceneRefs.current.camPos.set(0, 42, 62)
    sceneRefs.current.camLook.set(0, 0, 2)
    sceneRefs.current.animating = true
  }

  const selectedBuilding = hierarchy?.buildings?.find((b: any) => b.id === selectedBuildingId)
  const selectedRoom = selectedBuilding?.floors?.flatMap((f: any) => f.rooms)?.find((r: any) => r.id === selectedRoomId)
  const selectedApp = selectedRoom?.appliances?.find((a: any) => a.id === selectedAppId)

  useEffect(() => {
    if (selectedApp) {
      setEditPowerKw(String(selectedApp.rated_power_kw))
    }
  }, [selectedApp?.id, selectedApp?.rated_power_kw])

  const handleToggleApp = async (appId: string, currentOn: boolean) => {
    try {
      const updated = await api.toggleTwinAppliance(appId, !currentOn)
      setHierarchy(updated)
      setError(null)
    } catch (e: any) {
      setError(e?.message || 'Failed to toggle appliance in simulator')
    }
  }

  const handleUpdatePower = async (appId: string) => {
    const val = Number(editPowerKw)
    if (!Number.isFinite(val) || val <= 0 || val > 100) {
      setError('Rated power must be between 0.01 and 100 kW')
      return
    }
    try {
      const updated = await api.updateTwinAppliancePower(appId, val)
      setHierarchy(updated)
      setError(null)
    } catch (e: any) {
      setError(e?.message || 'Failed to update appliance power')
    }
  }

  return (
    <div className="space-y-3">
      {error && <div className="rounded-lg border border-rose-700 bg-rose-950/60 p-3 text-xs text-rose-200">{error}</div>}
      <div className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-slate-800 bg-slate-900/70 p-2.5 text-xs">
        <div className="flex flex-wrap items-center gap-2">
          <button onClick={resetCamera} className="rounded bg-slate-800 px-2.5 py-1 text-sky-300 hover:bg-slate-700">
            Campus Overview
          </button>
          <span className="text-slate-400">
            Campus {selectedBuilding ? `> ${selectedBuilding.name}` : ''} {selectedRoom ? `> ${selectedRoom.name}` : ''} {selectedApp ? `> ${selectedApp.name}` : ''}
          </span>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => setSearchQuery(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && hierarchy) {
                const q = searchQuery.toLowerCase()
                const b = hierarchy.buildings.find((x: any) => x.name.toLowerCase().includes(q) || x.id.includes(q))
                if (b) setSelectedBuildingId(b.id)
              }
            }}
            placeholder="Search building..."
            className="rounded border border-slate-700 bg-slate-950 px-2.5 py-1 text-xs"
          />
          {(['normal', 'heatmap', 'status', 'waste', 'flow'] as VisualMode[]).map((m) => (
            <button
              key={m}
              onClick={() => setVisualMode(m)}
              className={`rounded px-2.5 py-1 capitalize ${visualMode === m ? 'bg-sky-600 text-white' : 'bg-slate-800 text-slate-300'}`}
            >
              {m}
            </button>
          ))}
          {visualMode === 'waste' && (
            <>
              <button
                onClick={async () => {
                  try {
                    const updated = await api.injectTwinScenario({
                      scenario_type: 'ac_after_hours',
                      building_id: selectedBuildingId || 'academic_block',
                      duration_minutes: 120,
                      intensity: 1.4,
                    })
                    setHierarchy(updated)
                  } catch (e: any) {
                    setError(e?.message || 'Failed to inject waste scenario')
                  }
                }}
                className="rounded bg-rose-600 px-2.5 py-1 text-white hover:bg-rose-500"
              >
                + Simulate Waste
              </button>
              <button
                onClick={async () => {
                  try {
                    await api.clearTwinScenarios()
                    await refreshHierarchy()
                  } catch (e: any) {
                    setError(e?.message || 'Failed to clear scenarios')
                  }
                }}
                className="rounded bg-slate-700 px-2.5 py-1 text-slate-200 hover:bg-slate-600"
              >
                Clear Alerts
              </button>
            </>
          )}
        </div>
      </div>

      <div className="grid grid-cols-1 gap-3 lg:grid-cols-12">
        <div className="relative lg:col-span-8 xl:col-span-9">
          {!webglOk ? (
            <div className="flex h-[560px] items-center justify-center rounded-xl border border-slate-800 bg-slate-950 p-6 text-sm text-amber-300">
              WebGL is unavailable in this browser; telemetry remains accessible in the inspector panel.
            </div>
          ) : (
            <div ref={containerRef} className="h-[560px] w-full overflow-hidden rounded-xl border border-slate-800 bg-slate-950" />
          )}
        </div>

        <aside className="space-y-3 rounded-xl border border-slate-800 bg-slate-900/70 p-3 text-xs lg:col-span-4 xl:col-span-3">
          <div className="flex gap-1 rounded-lg bg-slate-950 p-1">
            <button
              onClick={() => setDataMode('ground_truth')}
              className={`flex-1 rounded py-1 ${dataMode === 'ground_truth' ? 'bg-emerald-600 text-white' : 'text-slate-400'}`}
            >
              Ground Truth
            </button>
            <button
              onClick={() => setDataMode('nilm')}
              className={`flex-1 rounded py-1 ${dataMode === 'nilm' ? 'bg-purple-600 text-white' : 'text-slate-400'}`}
            >
              NILM Estimates
            </button>
          </div>

          {dataMode === 'nilm' && selectedBuilding ? (
            <div className="space-y-2 rounded-lg border border-purple-500/30 bg-slate-950 p-3">
              <div className="font-bold text-purple-300">{selectedBuilding.name} — NILM Estimates</div>
              <div className="text-slate-400">Aggregate Input: {selectedBuilding.aggregate_power_kw} kW</div>
              <div className="space-y-1 pt-1">
                {Object.entries(selectedBuilding.nilm_estimates_kw || {}).map(([k, v]: [string, any]) => (
                  <div key={k} className="flex justify-between text-purple-200">
                    <span>{k}</span>
                    <span>{Number(v).toFixed(2)} kW</span>
                  </div>
                ))}
              </div>
            </div>
          ) : dataMode === 'nilm' ? (
            <div className="space-y-2">
              <div className="text-[11px] font-semibold text-purple-300 uppercase">Campus NILM Estimates (Aggregate-Only)</div>
              {(hierarchy?.buildings || []).map((b: any) => (
                <button
                  key={b.id}
                  onClick={() => setSelectedBuildingId(b.id)}
                  className="w-full rounded-lg border border-purple-500/20 bg-slate-950 p-2.5 text-left hover:border-purple-400"
                >
                  <div className="flex justify-between font-semibold text-white">
                    <span>{b.name}</span>
                    <span className="text-purple-300">{b.aggregate_power_kw} kW</span>
                  </div>
                  <div className="mt-1 grid grid-cols-2 gap-x-2 text-[11px] text-slate-400">
                    <span>AC: {Number(b.nilm_estimates_kw?.ac_system ?? 0).toFixed(2)} kW</span>
                    <span>Light: {Number(b.nilm_estimates_kw?.lighting ?? 0).toFixed(2)} kW</span>
                    <span>Lab: {Number(b.nilm_estimates_kw?.lab_equipment ?? 0).toFixed(2)} kW</span>
                    <span>Resid: {Number(b.nilm_estimates_kw?.unknown_residual ?? 0).toFixed(2)} kW</span>
                  </div>
                </button>
              ))}
            </div>
          ) : selectedApp ? (
            <div className="space-y-2 rounded-lg border border-slate-800 bg-slate-950 p-3">
              <div className="font-bold text-white">{selectedApp.name}</div>
              <div>Category: {selectedApp.category}</div>
              <div>State: {selectedApp.operating_state}</div>
              <div>Rated: {selectedApp.rated_power_kw} kW | Actual: {selectedApp.actual_power_kw} kW</div>
              <div className="flex items-center gap-2 pt-1">
                <input
                  type="number"
                  step="0.1"
                  min="0.1"
                  max="100"
                  value={editPowerKw}
                  onChange={(e) => setEditPowerKw(e.target.value)}
                  className="w-24 rounded border border-slate-700 bg-slate-900 px-2 py-1 text-xs text-white"
                />
                <button
                  onClick={() => handleUpdatePower(selectedApp.id)}
                  className="flex-1 rounded bg-emerald-600 py-1 font-semibold text-white hover:bg-emerald-500"
                >
                  Save Power (kW)
                </button>
              </div>
              <button
                onClick={() => handleToggleApp(selectedApp.id, selectedApp.operating_state === 'ON')}
                className="w-full rounded bg-sky-600 py-1.5 font-semibold text-white hover:bg-sky-500"
              >
                Toggle {selectedApp.operating_state === 'ON' ? 'OFF' : 'ON'} in Simulator
              </button>
              <button
                onClick={() => setSelectedAppId(null)}
                className="w-full rounded bg-slate-800 py-1 text-slate-300 hover:bg-slate-700"
              >
                ← Back to Room Appliances
              </button>
            </div>
          ) : selectedRoom ? (
            <div className="space-y-2 rounded-lg border border-slate-800 bg-slate-950 p-3">
              <div className="flex items-center justify-between">
                <div className="font-bold text-white">{selectedRoom.name}</div>
                <button
                  onClick={() => setSelectedRoomId(null)}
                  className="rounded bg-slate-800 px-2 py-0.5 text-[11px] text-slate-300 hover:bg-slate-700"
                >
                  ← Rooms
                </button>
              </div>
              <div className="text-slate-400">Room Total: {selectedRoom.total_power_kw} kW</div>
              <div className="space-y-1 pt-1">
                {(selectedRoom.appliances || []).map((app: any) => (
                  <button
                    key={app.id}
                    onClick={() => setSelectedAppId(app.id)}
                    className="flex w-full items-center justify-between rounded bg-slate-900 px-2 py-1.5 text-left hover:bg-slate-800"
                  >
                    <span className="text-slate-200">{app.name}</span>
                    <span className={app.operating_state === 'ON' ? 'text-emerald-400' : 'text-slate-500'}>
                      {app.rated_power_kw} kW ({app.operating_state})
                    </span>
                  </button>
                ))}
              </div>
            </div>
          ) : selectedBuilding ? (
            <div className="space-y-2 rounded-lg border border-slate-800 bg-slate-950 p-3">
              <div className="font-bold text-white">{selectedBuilding.name}</div>
              <div>Aggregate: {selectedBuilding.aggregate_power_kw} kW | Solar: {selectedBuilding.solar_power_kw} kW</div>
              <div className="space-y-1 pt-1">
                {selectedBuilding.floors.flatMap((fl: any) => fl.rooms).map((rm: any) => (
                  <button
                    key={rm.id}
                    onClick={() => setSelectedRoomId(rm.id)}
                    className="flex w-full justify-between rounded bg-slate-900 px-2 py-1 text-left hover:bg-slate-800"
                  >
                    <span>{rm.name}</span>
                    <span className="text-emerald-400">{rm.total_power_kw} kW</span>
                  </button>
                ))}
              </div>
            </div>
          ) : (
            <div className="space-y-1.5">
              {(hierarchy?.buildings || []).map((b: any) => (
                <button
                  key={b.id}
                  onClick={() => setSelectedBuildingId(b.id)}
                  className="flex w-full items-center justify-between rounded-lg border border-slate-800 bg-slate-950 p-2.5 text-left hover:border-sky-500"
                >
                  <span className="font-semibold text-white">{b.name}</span>
                  <span className="text-emerald-400">{b.aggregate_power_kw} kW</span>
                </button>
              ))}
            </div>
          )}
        </aside>
      </div>
    </div>
  )
}
