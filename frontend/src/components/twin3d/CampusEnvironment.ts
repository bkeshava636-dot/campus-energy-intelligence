import * as THREE from 'three'

export interface EnvironmentRig {
  hemiLight: THREE.HemisphereLight
  sunLight: THREE.DirectionalLight
  sunMesh: THREE.Group
  nightSkyGroup: THREE.Group
  streetBulbs: THREE.MeshStandardMaterial[]
  streetPointLights: THREE.PointLight[]
  applyDayNight: (isNight: boolean, scene: THREE.Scene) => void
}

export function buildCampusEnvironment(scene: THREE.Scene): EnvironmentRig {
  const hemiLight = new THREE.HemisphereLight(0xe0f2fe, 0x334155, 1.15)
  scene.add(hemiLight)

  const sunLight = new THREE.DirectionalLight(0xfffbeb, 1.55)
  sunLight.position.set(45, 68, 36)
  sunLight.castShadow = true
  sunLight.shadow.mapSize.set(2048, 2048)
  sunLight.shadow.camera.near = 10
  sunLight.shadow.camera.far = 190
  const d = 78
  sunLight.shadow.camera.left = -d
  sunLight.shadow.camera.right = d
  sunLight.shadow.camera.top = d
  sunLight.shadow.camera.bottom = -d
  sunLight.shadow.bias = -0.0005
  scene.add(sunLight)

  // Visible 3D Sun + Corona Halo (Day Mode)
  const sunMesh = new THREE.Group()
  const sunCore = new THREE.Mesh(
    new THREE.SphereGeometry(5.2, 24, 24),
    new THREE.MeshBasicMaterial({ color: 0xfde047 })
  )
  const sunHalo = new THREE.Mesh(
    new THREE.SphereGeometry(7.2, 24, 24),
    new THREE.MeshBasicMaterial({ color: 0xfbbf24, transparent: true, opacity: 0.28 })
  )
  sunMesh.add(sunCore, sunHalo)
  sunMesh.position.set(48, 66, -42)
  scene.add(sunMesh)

  // Night Sky: Moon + Starfield (Night Mode)
  const nightSkyGroup = new THREE.Group()
  const moon = new THREE.Mesh(
    new THREE.SphereGeometry(3.8, 24, 24),
    new THREE.MeshBasicMaterial({ color: 0xf1f5f9 })
  )
  const moonHalo = new THREE.Mesh(
    new THREE.SphereGeometry(5.3, 24, 24),
    new THREE.MeshBasicMaterial({ color: 0x93c5fd, transparent: true, opacity: 0.2 })
  )
  moon.position.set(-46, 62, -45)
  moonHalo.position.copy(moon.position)
  nightSkyGroup.add(moon, moonHalo)

  const starCount = 420
  const starPos = new Float32Array(starCount * 3)
  for (let i = 0; i < starCount; i++) {
    const theta = Math.random() * Math.PI * 2
    const phi = Math.random() * Math.PI * 0.42
    const r = 135 + Math.random() * 25
    starPos[i * 3] = r * Math.sin(phi) * Math.cos(theta)
    starPos[i * 3 + 1] = 28 + r * Math.cos(phi) * 0.75
    starPos[i * 3 + 2] = r * Math.sin(phi) * Math.sin(theta)
  }
  const starGeo = new THREE.BufferGeometry()
  starGeo.setAttribute('position', new THREE.BufferAttribute(starPos, 3))
  const stars = new THREE.Points(
    starGeo,
    new THREE.PointsMaterial({ color: 0xf8fafc, size: 0.85, sizeAttenuation: true })
  )
  nightSkyGroup.add(stars)
  nightSkyGroup.visible = false
  scene.add(nightSkyGroup)

  // Outer terrain & campus green lawn
  const terrain = new THREE.Mesh(
    new THREE.PlaneGeometry(240, 200),
    new THREE.MeshStandardMaterial({ color: 0x15803d, roughness: 0.94 })
  )
  terrain.rotation.x = -Math.PI / 2
  terrain.position.y = -0.02
  terrain.receiveShadow = true
  scene.add(terrain)

  const lawn = new THREE.Mesh(
    new THREE.BoxGeometry(132, 0.08, 104),
    new THREE.MeshStandardMaterial({ color: 0x16a34a, roughness: 0.88 })
  )
  lawn.position.set(0, 0, 2)
  lawn.receiveShadow = true
  scene.add(lawn)

  // Boundary walls & main entrance gate
  const wallMat = new THREE.MeshStandardMaterial({ color: 0x64748b, roughness: 0.85 })
  const wallN = new THREE.Mesh(new THREE.BoxGeometry(134, 1.6, 0.6), wallMat)
  wallN.position.set(0, 0.8, -50)
  const wallW = new THREE.Mesh(new THREE.BoxGeometry(0.6, 1.6, 106), wallMat)
  wallW.position.set(-66.5, 0.8, 2)
  const wallE = new THREE.Mesh(new THREE.BoxGeometry(0.6, 1.6, 106), wallMat)
  wallE.position.set(66.5, 0.8, 2)
  const wallSL = new THREE.Mesh(new THREE.BoxGeometry(58, 1.6, 0.6), wallMat)
  wallSL.position.set(-38, 0.8, 54.5)
  const wallSR = new THREE.Mesh(new THREE.BoxGeometry(58, 1.6, 0.6), wallMat)
  wallSR.position.set(38, 0.8, 54.5)
  scene.add(wallN, wallW, wallE, wallSL, wallSR)

  // Entrance gate pillars & arch
  const pillarMat = new THREE.MeshStandardMaterial({ color: 0xe2e8f0, roughness: 0.55 })
  const pL = new THREE.Mesh(new THREE.BoxGeometry(1.4, 4.2, 1.4), pillarMat)
  pL.position.set(-8.5, 2.1, 54.5)
  const pR = new THREE.Mesh(new THREE.BoxGeometry(1.4, 4.2, 1.4), pillarMat)
  pR.position.set(8.5, 2.1, 54.5)
  const arch = new THREE.Mesh(
    new THREE.BoxGeometry(19, 0.9, 1.6),
    new THREE.MeshStandardMaterial({ color: 0x1e293b, roughness: 0.5 })
  )
  arch.position.set(0, 4.4, 54.5)
  scene.add(pL, pR, arch)

  // Asphalt roads & central plaza
  const roadMat = new THREE.MeshStandardMaterial({ color: 0x334155, roughness: 0.88 })
  const rNS = new THREE.Mesh(new THREE.BoxGeometry(7.2, 0.09, 106), roadMat)
  rNS.position.set(0, 0.03, 2)
  rNS.receiveShadow = true
  const rEW = new THREE.Mesh(new THREE.BoxGeometry(126, 0.09, 7.2), roadMat)
  rEW.position.set(0, 0.03, 2)
  rEW.receiveShadow = true
  const plaza = new THREE.Mesh(
    new THREE.CylinderGeometry(8.5, 8.8, 0.14, 32),
    new THREE.MeshStandardMaterial({ color: 0x94a3b8, roughness: 0.78 })
  )
  plaza.position.set(0, 0.05, 2)
  plaza.receiveShadow = true
  scene.add(rNS, rEW, plaza)

  // Parking bays near entrance
  const parkLot = new THREE.Mesh(
    new THREE.BoxGeometry(22, 0.09, 12),
    new THREE.MeshStandardMaterial({ color: 0x1e293b, roughness: 0.9 })
  )
  parkLot.position.set(-22, 0.03, 44)
  parkLot.receiveShadow = true
  scene.add(parkLot)

  // Instanced trees around campus perimeter & lawns
  const treeCoords: [number, number, number][] = [
    [-55, -38, 1.1], [-45, -42, 0.9], [-12, -40, 1.2], [14, -42, 1.0],
    [48, -40, 1.15], [56, -24, 0.95], [-56, -12, 1.1], [-55, 16, 1.0],
    [56, 14, 1.2], [54, 38, 1.0], [-52, 40, 0.95], [16, 44, 1.1],
    [-12, 16, 0.85], [12, -12, 0.9], [-12, -12, 0.85], [12, 16, 0.9],
  ]
  const trunkGeo = new THREE.CylinderGeometry(0.22, 0.32, 2.6, 8)
  const trunkMat = new THREE.MeshStandardMaterial({ color: 0x78350f, roughness: 0.9 })
  const crownGeo = new THREE.DodecahedronGeometry(1.75, 1)
  const crownMat = new THREE.MeshStandardMaterial({ color: 0x15803d, roughness: 0.85 })

  const trunks = new THREE.InstancedMesh(trunkGeo, trunkMat, treeCoords.length)
  const crowns = new THREE.InstancedMesh(crownGeo, crownMat, treeCoords.length)
  trunks.castShadow = true
  crowns.castShadow = true
  const dummy = new THREE.Object3D()
  treeCoords.forEach(([x, z, s], i) => {
    dummy.position.set(x, 1.3 * s, z)
    dummy.scale.set(s, s, s)
    dummy.updateMatrix()
    trunks.setMatrixAt(i, dummy.matrix)

    dummy.position.set(x, 3.2 * s, z)
    dummy.scale.set(s * 1.1, s * 1.2, s * 1.1)
    dummy.updateMatrix()
    crowns.setMatrixAt(i, dummy.matrix)
  })
  scene.add(trunks, crowns)

  // Expanded Streetlights along all avenues, plaza, and entrance
  const streetPositions: [number, number][] = [
    [-4.5, -36], [4.5, -36], [-4.5, -20], [4.5, -20],
    [-4.5, 18], [4.5, 18], [-4.5, 34], [4.5, 34],
    [-42, -2.5], [-22, -2.5], [22, -2.5], [42, -2.5],
    [-42, 6.5], [-22, 6.5], [22, 6.5], [42, 6.5],
  ]
  const poleGeo = new THREE.CylinderGeometry(0.1, 0.14, 5.2, 8)
  const poleMat = new THREE.MeshStandardMaterial({ color: 0x334155, metalness: 0.6, roughness: 0.4 })
  const bulbGeo = new THREE.SphereGeometry(0.3, 10, 10)
  const streetBulbs: THREE.MeshStandardMaterial[] = []
  const streetPointLights: THREE.PointLight[] = []

  streetPositions.forEach(([x, z], idx) => {
    const pole = new THREE.Mesh(poleGeo, poleMat)
    pole.position.set(x, 2.6, z)
    pole.castShadow = true
    const bulbMat = new THREE.MeshStandardMaterial({
      color: 0xfef3c7,
      emissive: 0xfbbf24,
      emissiveIntensity: 0.15,
    })
    streetBulbs.push(bulbMat)
    const bulb = new THREE.Mesh(bulbGeo, bulbMat)
    bulb.position.set(x, 5.3, z)
    scene.add(pole, bulb)

    if (idx % 2 === 0) {
      const pl = new THREE.PointLight(0xfde68a, 0, 22, 1.6)
      pl.position.set(x, 5.0, z)
      streetPointLights.push(pl)
      scene.add(pl)
    }
  })

  // Campus benches around central plaza
  const benchMat = new THREE.MeshStandardMaterial({ color: 0x92400e, roughness: 0.8 })
  ;[
    [5.8, 2, 0],
    [-5.8, 2, 0],
    [0, 7.8, Math.PI / 2],
    [0, -3.8, Math.PI / 2],
  ].forEach(([bx, bz, rot]) => {
    const bench = new THREE.Mesh(new THREE.BoxGeometry(0.7, 0.45, 2.1), benchMat)
    bench.position.set(bx, 0.3, bz)
    bench.rotation.y = rot
    scene.add(bench)
  })

  const applyDayNight = (isNight: boolean, sc: THREE.Scene) => {
    if (isNight) {
      // Night Mode: deep starry sky + Moon + glowing streetlights
      sc.background = new THREE.Color(0x050816)
      sc.fog = new THREE.FogExp2(0x050816, 0.0055)
      sunMesh.visible = false
      nightSkyGroup.visible = true
      hemiLight.intensity = 0.35
      hemiLight.color.setHex(0x64748b)
      sunLight.intensity = 0.4
      sunLight.color.setHex(0x93c5fd)
      streetBulbs.forEach((m) => {
        m.emissiveIntensity = 3.0
      })
      streetPointLights.forEach((pl) => {
        pl.intensity = 2.6
      })
    } else {
      // Day Mode: bright blue sky + visible Sun + crisp daylight
      sc.background = new THREE.Color(0x7dd3fc)
      sc.fog = new THREE.FogExp2(0xbae6fd, 0.0024)
      sunMesh.visible = true
      nightSkyGroup.visible = false
      hemiLight.intensity = 1.2
      hemiLight.color.setHex(0xe0f2fe)
      sunLight.intensity = 1.6
      sunLight.color.setHex(0xfffbeb)
      streetBulbs.forEach((m) => {
        m.emissiveIntensity = 0.1
      })
      streetPointLights.forEach((pl) => {
        pl.intensity = 0
      })
    }
  }

  applyDayNight(false, scene)
  return { hemiLight, sunLight, sunMesh, nightSkyGroup, streetBulbs, streetPointLights, applyDayNight }
}
