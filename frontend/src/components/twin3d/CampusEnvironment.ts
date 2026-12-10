import * as THREE from 'three'

export interface EnvironmentRig {
  hemiLight: THREE.HemisphereLight
  sunLight: THREE.DirectionalLight
  streetBulbs: THREE.MeshStandardMaterial[]
  applyDayNight: (isNight: boolean, scene: THREE.Scene) => void
}

export function buildCampusEnvironment(scene: THREE.Scene): EnvironmentRig {
  const hemiLight = new THREE.HemisphereLight(0xe0f2fe, 0x1e293b, 1.0)
  scene.add(hemiLight)

  const sunLight = new THREE.DirectionalLight(0xfffbeb, 1.35)
  sunLight.position.set(42, 62, 34)
  sunLight.castShadow = true
  sunLight.shadow.mapSize.set(2048, 2048)
  sunLight.shadow.camera.near = 10
  sunLight.shadow.camera.far = 180
  const d = 75
  sunLight.shadow.camera.left = -d
  sunLight.shadow.camera.right = d
  sunLight.shadow.camera.top = d
  sunLight.shadow.camera.bottom = -d
  sunLight.shadow.bias = -0.0005
  scene.add(sunLight)

  // Outer terrain & campus green lawn
  const terrain = new THREE.Mesh(
    new THREE.PlaneGeometry(220, 180),
    new THREE.MeshStandardMaterial({ color: 0x14532d, roughness: 0.95 })
  )
  terrain.rotation.x = -Math.PI / 2
  terrain.position.y = -0.02
  terrain.receiveShadow = true
  scene.add(terrain)

  const lawn = new THREE.Mesh(
    new THREE.BoxGeometry(132, 0.08, 104),
    new THREE.MeshStandardMaterial({ color: 0x166534, roughness: 0.9 })
  )
  lawn.position.set(0, 0, 2)
  lawn.receiveShadow = true
  scene.add(lawn)

  // Boundary walls & main entrance gate
  const wallMat = new THREE.MeshStandardMaterial({ color: 0x475569, roughness: 0.85 })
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
  const pillarMat = new THREE.MeshStandardMaterial({ color: 0xcbd5e1, roughness: 0.6 })
  const pL = new THREE.Mesh(new THREE.BoxGeometry(1.4, 4.2, 1.4), pillarMat)
  pL.position.set(-8.5, 2.1, 54.5)
  const pR = new THREE.Mesh(new THREE.BoxGeometry(1.4, 4.2, 1.4), pillarMat)
  pR.position.set(8.5, 2.1, 54.5)
  const arch = new THREE.Mesh(
    new THREE.BoxGeometry(19, 0.9, 1.6),
    new THREE.MeshStandardMaterial({ color: 0x0f172a, roughness: 0.5 })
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
    new THREE.MeshStandardMaterial({ color: 0x64748b, roughness: 0.8 })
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

  // Streetlights along main avenues
  const streetPositions: [number, number][] = [
    [-4.5, -24], [4.5, -24], [-4.5, 28], [4.5, 28],
    [-26, -2.5], [26, -2.5], [-26, 6.5], [26, 6.5],
  ]
  const poleGeo = new THREE.CylinderGeometry(0.1, 0.14, 5.0, 8)
  const poleMat = new THREE.MeshStandardMaterial({ color: 0x334155, metalness: 0.6, roughness: 0.4 })
  const bulbGeo = new THREE.SphereGeometry(0.28, 10, 10)
  const streetBulbs: THREE.MeshStandardMaterial[] = []

  streetPositions.forEach(([x, z]) => {
    const pole = new THREE.Mesh(poleGeo, poleMat)
    pole.position.set(x, 2.5, z)
    pole.castShadow = true
    const bulbMat = new THREE.MeshStandardMaterial({
      color: 0xfef3c7,
      emissive: 0xfbbf24,
      emissiveIntensity: 0.15,
    })
    streetBulbs.push(bulbMat)
    const bulb = new THREE.Mesh(bulbGeo, bulbMat)
    bulb.position.set(x, 5.1, z)
    scene.add(pole, bulb)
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
      sc.background = new THREE.Color(0x050816)
      sc.fog = new THREE.FogExp2(0x050816, 0.006)
      hemiLight.intensity = 0.35
      hemiLight.color.setHex(0x64748b)
      sunLight.intensity = 0.45
      sunLight.color.setHex(0x93c5fd)
      streetBulbs.forEach((m) => {
        m.emissiveIntensity = 2.2
      })
    } else {
      sc.background = new THREE.Color(0x0f172a)
      sc.fog = new THREE.FogExp2(0x0f172a, 0.0038)
      hemiLight.intensity = 1.05
      hemiLight.color.setHex(0xe0f2fe)
      sunLight.intensity = 1.35
      sunLight.color.setHex(0xfffbeb)
      streetBulbs.forEach((m) => {
        m.emissiveIntensity = 0.15
      })
    }
  }

  applyDayNight(false, scene)
  return { hemiLight, sunLight, streetBulbs, applyDayNight }
}
