import * as THREE from 'three'

export interface ApplianceVisual {
  group: THREE.Group
  primaryMat: THREE.MeshStandardMaterial
  glowMat?: THREE.MeshStandardMaterial
  spinGroup?: THREE.Group
}

function tagUserData(obj: THREE.Object3D, ud: Record<string, unknown>) {
  obj.userData = ud
  obj.children.forEach((ch) => tagUserData(ch, ud))
}

export function buildDetailedAppliance(
  app: any,
  userData: Record<string, unknown>
): ApplianceVisual {
  const group = new THREE.Group()
  const primaryMat = new THREE.MeshStandardMaterial({ color: 0x22c55e, roughness: 0.45 })
  let glowMat: THREE.MeshStandardMaterial | undefined
  let spinGroup: THREE.Group | undefined

  const cat = String(app.category || '')
  const nameLower = String(app.name || '').toLowerCase()

  if (cat === 'ac_system') {
    // Wall-mounted Split AC indoor unit + vent louver
    const body = new THREE.Mesh(new THREE.BoxGeometry(1.15, 0.36, 0.34), primaryMat)
    const vent = new THREE.Mesh(
      new THREE.BoxGeometry(1.0, 0.08, 0.08),
      new THREE.MeshStandardMaterial({ color: 0x0f172a })
    )
    vent.position.set(0, -0.11, 0.16)
    group.add(body, vent)
  } else if (cat === 'lighting') {
    // Ceiling LED panel
    glowMat = new THREE.MeshStandardMaterial({ color: 0xfef08a, emissive: 0xfacc15, emissiveIntensity: 0.5 })
    const frame = new THREE.Mesh(new THREE.BoxGeometry(0.95, 0.08, 0.55), primaryMat)
    const diffuser = new THREE.Mesh(new THREE.BoxGeometry(0.85, 0.05, 0.45), glowMat)
    diffuser.position.y = -0.04
    group.add(frame, diffuser)
  } else if (nameLower.includes('fan')) {
    // Ceiling fan with central hub + 4 blades
    const rod = new THREE.Mesh(new THREE.CylinderGeometry(0.04, 0.04, 0.35, 8), primaryMat)
    rod.position.y = 0.2
    spinGroup = new THREE.Group()
    const hub = new THREE.Mesh(new THREE.CylinderGeometry(0.14, 0.14, 0.1, 12), primaryMat)
    spinGroup.add(hub)
    for (let i = 0; i < 4; i++) {
      const blade = new THREE.Mesh(new THREE.BoxGeometry(0.65, 0.03, 0.12), primaryMat)
      blade.position.set(Math.cos((i * Math.PI) / 2) * 0.36, 0, Math.sin((i * Math.PI) / 2) * 0.36)
      blade.rotation.y = -(i * Math.PI) / 2
      spinGroup.add(blade)
    }
    group.add(rod, spinGroup)
  } else if (nameLower.includes('projector')) {
    // Ceiling projector + lens
    const box = new THREE.Mesh(new THREE.BoxGeometry(0.55, 0.2, 0.45), primaryMat)
    glowMat = new THREE.MeshStandardMaterial({ color: 0x93c5fd, emissive: 0x3b82f6, emissiveIntensity: 0.6 })
    const lens = new THREE.Mesh(new THREE.CylinderGeometry(0.08, 0.08, 0.1, 12), glowMat)
    lens.rotation.x = Math.PI / 2
    lens.position.set(0, 0, 0.25)
    group.add(box, lens)
  } else if (cat === 'computers' || cat === 'lab_equipment') {
    // Desk + Monitor + CPU tower
    const desk = new THREE.Mesh(
      new THREE.BoxGeometry(0.95, 0.06, 0.55),
      new THREE.MeshStandardMaterial({ color: 0x78350f, roughness: 0.8 })
    )
    desk.position.y = -0.15
    glowMat = new THREE.MeshStandardMaterial({ color: 0x38bdf8, emissive: 0x0ea5e9, emissiveIntensity: 0.4 })
    const monitor = new THREE.Mesh(new THREE.BoxGeometry(0.56, 0.36, 0.05), glowMat)
    monitor.position.set(-0.1, 0.1, 0)
    const cpu = new THREE.Mesh(new THREE.BoxGeometry(0.22, 0.38, 0.4), primaryMat)
    cpu.position.set(0.3, 0.06, 0)
    group.add(desk, monitor, cpu)
  } else if (cat === 'water_pump') {
    // Motor body + base plinth + pipes
    const base = new THREE.Mesh(
      new THREE.BoxGeometry(0.9, 0.14, 0.6),
      new THREE.MeshStandardMaterial({ color: 0x475569 })
    )
    base.position.y = -0.2
    const motor = new THREE.Mesh(new THREE.CylinderGeometry(0.22, 0.22, 0.55, 14), primaryMat)
    motor.rotation.z = Math.PI / 2
    const pipe = new THREE.Mesh(
      new THREE.CylinderGeometry(0.07, 0.07, 0.65, 10),
      new THREE.MeshStandardMaterial({ color: 0x0284c7, metalness: 0.5 })
    )
    pipe.position.set(-0.25, 0.18, 0)
    group.add(base, motor, pipe)
  } else {
    // General load equipment
    const box = new THREE.Mesh(new THREE.BoxGeometry(0.65, 0.55, 0.55), primaryMat)
    group.add(box)
  }

  tagUserData(group, userData)
  return { group, primaryMat, glowMat, spinGroup }
}
