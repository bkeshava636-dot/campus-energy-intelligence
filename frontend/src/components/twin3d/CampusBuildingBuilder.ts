import * as THREE from 'three'

export interface BuildingShellRefs {
  shellGroup: THREE.Group
  mainWallMat: THREE.MeshStandardMaterial
  glassMat: THREE.MeshStandardMaterial
  roofGroup: THREE.Group
  solarArray: THREE.Group
}

function createSignBoard(text: string, bgColor: string): THREE.Mesh {
  const canvas = document.createElement('canvas')
  canvas.width = 512
  canvas.height = 96
  const ctx = canvas.getContext('2d')
  if (ctx) {
    ctx.fillStyle = bgColor
    ctx.fillRect(0, 0, canvas.width, canvas.height)
    ctx.strokeStyle = '#94a3b8'
    ctx.lineWidth = 4
    ctx.strokeRect(4, 4, canvas.width - 8, canvas.height - 8)
    ctx.fillStyle = '#f8fafc'
    ctx.font = 'bold 34px sans-serif'
    ctx.textAlign = 'center'
    ctx.textBaseline = 'middle'
    ctx.fillText(text, canvas.width / 2, canvas.height / 2)
  }
  const tex = new THREE.CanvasTexture(canvas)
  const mat = new THREE.MeshBasicMaterial({ map: tex })
  return new THREE.Mesh(new THREE.PlaneGeometry(6.8, 1.25), mat)
}

export function buildArchitecturalShell(b: any, totalH: number): BuildingShellRefs {
  const shellGroup = new THREE.Group()

  const palette: Record<string, { wall: number; trim: number; glass: number; sign: string }> = {
    academic_block: { wall: 0xe2d5c3, trim: 0x475569, glass: 0x38bdf8, sign: '#1e293b' },
    computer_lab: { wall: 0x334155, trim: 0x0ea5e9, glass: 0x22d3ee, sign: '#0f172a' },
    library: { wall: 0xcbd5e1, trim: 0x334155, glass: 0x60a5fa, sign: '#1e3a8a' },
    hostel: { wall: 0xd97757, trim: 0x78350f, glass: 0x93c5fd, sign: '#451a03' },
  }
  const style = palette[b.id] || palette.academic_block

  const mainWallMat = new THREE.MeshStandardMaterial({
    color: style.wall,
    roughness: 0.78,
    metalness: b.id === 'computer_lab' ? 0.35 : 0.08,
    transparent: true,
    opacity: 0.96,
  })
  const trimMat = new THREE.MeshStandardMaterial({ color: style.trim, roughness: 0.6 })
  const glassMat = new THREE.MeshStandardMaterial({
    color: style.glass,
    roughness: 0.15,
    metalness: 0.6,
    transparent: true,
    opacity: 0.65,
    emissive: style.glass,
    emissiveIntensity: 0.08,
  })

  // Main clickable building body
  const mainBody = new THREE.Mesh(new THREE.BoxGeometry(b.width, totalH, b.depth), mainWallMat)
  mainBody.position.y = totalH / 2
  mainBody.castShadow = true
  mainBody.receiveShadow = true
  mainBody.userData = { type: 'building', id: b.id }
  shellGroup.add(mainBody)

  // Structural corner columns & floor-separation cornices
  const colGeo = new THREE.BoxGeometry(0.55, totalH + 0.1, 0.55)
  ;[
    [-b.width / 2, -b.depth / 2],
    [b.width / 2, -b.depth / 2],
    [-b.width / 2, b.depth / 2],
    [b.width / 2, b.depth / 2],
  ].forEach(([cx, cz]) => {
    const col = new THREE.Mesh(colGeo, trimMat)
    col.position.set(cx, totalH / 2, cz)
    col.userData = { type: 'building', id: b.id }
    shellGroup.add(col)
  })

  b.floors.forEach((fl: any) => {
    if (fl.floor_number > 0) {
      const band = new THREE.Mesh(new THREE.BoxGeometry(b.width + 0.35, 0.22, b.depth + 0.35), trimMat)
      band.position.y = fl.elevation_m
      band.userData = { type: 'building', id: b.id }
      shellGroup.add(band)
    }

    // Instanced/banded windows on front & back facades
    const winCount = Math.max(3, Math.floor(b.width / 3.2))
    const winW = b.id === 'computer_lab' || b.id === 'library' ? 2.2 : 1.5
    const winH = fl.height_m * 0.52
    const winGeo = new THREE.BoxGeometry(winW, winH, 0.12)
    for (let i = 0; i < winCount; i++) {
      const wx = -b.width * 0.38 + (i / Math.max(winCount - 1, 1)) * (b.width * 0.76)
      const wy = fl.elevation_m + fl.height_m * 0.55
      const wf = new THREE.Mesh(winGeo, glassMat)
      wf.position.set(wx, wy, b.depth / 2 + 0.04)
      wf.userData = { type: 'building', id: b.id }
      const wb = new THREE.Mesh(winGeo, glassMat)
      wb.position.set(wx, wy, -b.depth / 2 - 0.04)
      wb.userData = { type: 'building', id: b.id }
      shellGroup.add(wf, wb)

      // Hostel balconies on upper floors
      if (b.id === 'hostel' && fl.floor_number >= 1) {
        const balc = new THREE.Mesh(new THREE.BoxGeometry(winW + 0.3, 0.14, 0.75), trimMat)
        balc.position.set(wx, fl.elevation_m + 0.2, b.depth / 2 + 0.35)
        shellGroup.add(balc)
      }
    }
  })

  // Entrance portico + glass doors + walkway
  const portico = new THREE.Mesh(new THREE.BoxGeometry(4.6, 0.3, 2.4), trimMat)
  portico.position.set(0, 3.1, b.depth / 2 + 1.1)
  const doorGlass = new THREE.Mesh(new THREE.BoxGeometry(2.8, 2.5, 0.15), glassMat)
  doorGlass.position.set(0, 1.3, b.depth / 2 + 0.08)
  doorGlass.userData = { type: 'building', id: b.id }
  const walk = new THREE.Mesh(
    new THREE.BoxGeometry(3.2, 0.06, 4.5),
    new THREE.MeshStandardMaterial({ color: 0x94a3b8, roughness: 0.9 })
  )
  walk.position.set(0, 0.03, b.depth / 2 + 2.2)
  shellGroup.add(portico, doorGlass, walk)

  // Building signboard
  const sign = createSignBoard(b.name, style.sign)
  sign.position.set(0, totalH - 0.85, b.depth / 2 + 0.25)
  shellGroup.add(sign)

  // Roof + parapet + Tilted Rooftop Solar Panel Array
  const roofGroup = new THREE.Group()
  const roofSlab = new THREE.Mesh(new THREE.BoxGeometry(b.width + 0.5, 0.35, b.depth + 0.5), trimMat)
  roofSlab.position.y = totalH + 0.18
  roofSlab.castShadow = true
  roofGroup.add(roofSlab)

  const solarArray = new THREE.Group()
  const panelMat = new THREE.MeshStandardMaterial({
    color: 0x1e3a8a,
    metalness: 0.75,
    roughness: 0.2,
    emissive: 0x1d4ed8,
    emissiveIntensity: 0.12,
  })
  const cols = 3
  const rows = 2
  for (let r = 0; r < rows; r++) {
    for (let c = 0; c < cols; c++) {
      const panel = new THREE.Mesh(new THREE.BoxGeometry(2.6, 0.08, 1.7), panelMat)
      panel.position.set(
        -b.width * 0.28 + c * (b.width * 0.28),
        totalH + 0.85,
        -b.depth * 0.18 + r * (b.depth * 0.32)
      )
      panel.rotation.x = 0.32
      panel.castShadow = true
      solarArray.add(panel)
    }
  }
  roofGroup.add(solarArray)

  return { shellGroup, mainWallMat, glassMat, roofGroup, solarArray }
}
