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
  const primaryMat = new THREE.MeshStandardMaterial({ color: 0x22c55e, roughness: 0.42, metalness: 0.15 })
  let glowMat: THREE.MeshStandardMaterial | undefined
  let spinGroup: THREE.Group | undefined

  const cat = String(app.category || '')
  const nameLower = String(app.name || '').toLowerCase()

  if (cat === 'ac_system') {
    // Detailed Wall-mounted Split AC indoor unit
    const body = new THREE.Mesh(new THREE.BoxGeometry(1.28, 0.38, 0.36), primaryMat)
    const grille = new THREE.Mesh(
      new THREE.BoxGeometry(1.16, 0.08, 0.04),
      new THREE.MeshStandardMaterial({ color: 0x334155 })
    )
    grille.position.set(0, 0.12, 0.18)
    const louver = new THREE.Mesh(
      new THREE.BoxGeometry(1.14, 0.09, 0.09),
      new THREE.MeshStandardMaterial({ color: 0x0f172a })
    )
    louver.position.set(0, -0.12, 0.17)
    glowMat = new THREE.MeshStandardMaterial({ color: 0x4ade80, emissive: 0x22c55e, emissiveIntensity: 0.8 })
    const led = new THREE.Mesh(new THREE.SphereGeometry(0.035, 8, 8), glowMat)
    led.position.set(0.5, 0.02, 0.19)
    const pipe = new THREE.Mesh(
      new THREE.CylinderGeometry(0.04, 0.04, 0.35, 8),
      new THREE.MeshStandardMaterial({ color: 0x94a3b8, metalness: 0.6 })
    )
    pipe.rotation.z = Math.PI / 2
    pipe.position.set(0.76, -0.08, 0)
    group.add(body, grille, louver, led, pipe)
  } else if (cat === 'lighting') {
    // Recessed Ceiling LED Troffer with dual glowing bars
    const frame = new THREE.Mesh(
      new THREE.BoxGeometry(1.08, 0.08, 0.62),
      new THREE.MeshStandardMaterial({ color: 0xcbd5e1, metalness: 0.5, roughness: 0.3 })
    )
    glowMat = new THREE.MeshStandardMaterial({ color: 0xfef08a, emissive: 0xfacc15, emissiveIntensity: 0.6 })
    const bar1 = new THREE.Mesh(new THREE.BoxGeometry(0.94, 0.05, 0.18), glowMat)
    bar1.position.set(0, -0.045, -0.14)
    const bar2 = new THREE.Mesh(new THREE.BoxGeometry(0.94, 0.05, 0.18), glowMat)
    bar2.position.set(0, -0.045, 0.14)
    group.add(frame, bar1, bar2)
  } else if (nameLower.includes('fan')) {
    // Detailed Ceiling Fan: canopy + downrod + motor ring + 4 pitched blades
    const canopy = new THREE.Mesh(new THREE.CylinderGeometry(0.11, 0.07, 0.09, 12), primaryMat)
    canopy.position.y = 0.36
    const rod = new THREE.Mesh(new THREE.CylinderGeometry(0.035, 0.035, 0.36, 8), primaryMat)
    rod.position.y = 0.18
    spinGroup = new THREE.Group()
    const motor = new THREE.Mesh(new THREE.CylinderGeometry(0.18, 0.16, 0.12, 16), primaryMat)
    const trimRing = new THREE.Mesh(
      new THREE.TorusGeometry(0.17, 0.02, 8, 16),
      new THREE.MeshStandardMaterial({ color: 0xe2e8f0, metalness: 0.7 })
    )
    trimRing.rotation.x = Math.PI / 2
    spinGroup.add(motor, trimRing)
    for (let i = 0; i < 4; i++) {
      const blade = new THREE.Mesh(new THREE.BoxGeometry(0.72, 0.025, 0.14), primaryMat)
      const angle = (i * Math.PI) / 2
      blade.position.set(Math.cos(angle) * 0.42, 0, Math.sin(angle) * 0.42)
      blade.rotation.y = -angle
      blade.rotation.x = 0.12
      spinGroup.add(blade)
    }
    group.add(canopy, rod, spinGroup)
  } else if (nameLower.includes('projector')) {
    // Ceiling Projector + bracket + glass lens + light cone
    const bracket = new THREE.Mesh(
      new THREE.CylinderGeometry(0.04, 0.04, 0.28, 8),
      new THREE.MeshStandardMaterial({ color: 0x475569 })
    )
    bracket.position.y = 0.2
    const box = new THREE.Mesh(new THREE.BoxGeometry(0.6, 0.22, 0.48), primaryMat)
    glowMat = new THREE.MeshStandardMaterial({ color: 0x93c5fd, emissive: 0x3b82f6, emissiveIntensity: 0.7 })
    const lens = new THREE.Mesh(new THREE.CylinderGeometry(0.09, 0.09, 0.12, 14), glowMat)
    lens.rotation.x = Math.PI / 2
    lens.position.set(0, 0, 0.27)
    const beam = new THREE.Mesh(
      new THREE.ConeGeometry(0.32, 0.7, 14, 1, true),
      new THREE.MeshStandardMaterial({ color: 0x60a5fa, transparent: true, opacity: 0.16, side: THREE.DoubleSide })
    )
    beam.rotation.x = -Math.PI / 2
    beam.position.set(0, 0, 0.68)
    group.add(bracket, box, lens, beam)
  } else if (cat === 'computers' || cat === 'lab_equipment') {
    // Detailed Workstation: 4-leg desk + widescreen monitor + keyboard + CPU tower
    const deskMat = new THREE.MeshStandardMaterial({ color: 0x78350f, roughness: 0.75 })
    const top = new THREE.Mesh(new THREE.BoxGeometry(1.12, 0.06, 0.62), deskMat)
    top.position.y = -0.14
    ;[
      [-0.5, -0.25],
      [0.5, -0.25],
      [-0.5, 0.25],
      [0.5, 0.25],
    ].forEach(([lx, lz]) => {
      const leg = new THREE.Mesh(new THREE.BoxGeometry(0.05, 0.42, 0.05), deskMat)
      leg.position.set(lx, -0.35, lz)
      group.add(leg)
    })
    const stand = new THREE.Mesh(new THREE.BoxGeometry(0.08, 0.14, 0.08), primaryMat)
    stand.position.set(-0.14, -0.04, -0.12)
    glowMat = new THREE.MeshStandardMaterial({ color: 0x38bdf8, emissive: 0x0ea5e9, emissiveIntensity: 0.55 })
    const monitor = new THREE.Mesh(new THREE.BoxGeometry(0.64, 0.38, 0.04), glowMat)
    monitor.position.set(-0.14, 0.16, -0.12)
    const kbd = new THREE.Mesh(
      new THREE.BoxGeometry(0.42, 0.02, 0.15),
      new THREE.MeshStandardMaterial({ color: 0x1e293b })
    )
    kbd.position.set(-0.14, -0.1, 0.12)
    const cpu = new THREE.Mesh(new THREE.BoxGeometry(0.24, 0.42, 0.44), primaryMat)
    cpu.position.set(0.36, 0.1, 0)
    group.add(top, stand, monitor, kbd, cpu)
  } else if (cat === 'water_pump') {
    // Detailed Centrifugal Water Pump: baseplate + finned motor + volute + pipes + gauge
    const base = new THREE.Mesh(
      new THREE.BoxGeometry(1.05, 0.14, 0.66),
      new THREE.MeshStandardMaterial({ color: 0x334155, metalness: 0.4 })
    )
    base.position.y = -0.22
    const motor = new THREE.Mesh(new THREE.CylinderGeometry(0.23, 0.23, 0.58, 16), primaryMat)
    motor.rotation.z = Math.PI / 2
    motor.position.x = 0.12
    const volute = new THREE.Mesh(
      new THREE.CylinderGeometry(0.26, 0.26, 0.2, 16),
      new THREE.MeshStandardMaterial({ color: 0x0284c7, metalness: 0.55, roughness: 0.35 })
    )
    volute.rotation.z = Math.PI / 2
    volute.position.x = -0.26
    const outPipe = new THREE.Mesh(
      new THREE.CylinderGeometry(0.075, 0.075, 0.68, 10),
      new THREE.MeshStandardMaterial({ color: 0x38bdf8, metalness: 0.6 })
    )
    outPipe.position.set(-0.26, 0.22, 0)
    const gauge = new THREE.Mesh(
      new THREE.CylinderGeometry(0.07, 0.07, 0.04, 12),
      new THREE.MeshStandardMaterial({ color: 0xf8fafc })
    )
    gauge.rotation.x = Math.PI / 2
    gauge.position.set(-0.26, 0.42, 0.08)
    group.add(base, motor, volute, outPipe, gauge)
  } else {
    const box = new THREE.Mesh(new THREE.BoxGeometry(0.65, 0.55, 0.55), primaryMat)
    group.add(box)
  }

  tagUserData(group, userData)
  return { group, primaryMat, glowMat, spinGroup }
}
