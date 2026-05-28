<script setup lang="ts">
import { ref, onMounted, onUnmounted, watch } from 'vue'
import {
  Engine, Scene, ArcRotateCamera, Vector3, Color3, Color4,
  MeshBuilder, StandardMaterial, LinesMesh, VertexData, Mesh,
  DirectionalLight, HemisphericLight, Quaternion, Matrix,
  DynamicTexture, Texture
} from '@babylonjs/core'
import type { SimulationFrame } from '../types'

const SCALE = 1 / 7000

const props = defineProps<{
  frame: SimulationFrame | null
  orbitPoints: number[][]
}>()

const emit = defineEmits<{
  'scene-ready': []
}>()

const canvasRef = ref<HTMLCanvasElement | null>(null)
let engine: Engine | null = null
let scene: Scene | null = null
let spacecraftNode: Mesh | null = null
let sailMesh: Mesh | null = null
let orbitLine: LinesMesh | null = null
let sailBasePositions: Float32Array | null = null
let heatmapTexture: DynamicTexture | null = null
const nSailDivisions = 8

function fluxToColor(t: number): [number, number, number] {
  t = Math.max(0, Math.min(1, t))

  if (t < 0.2) {
    const s = t / 0.2
    return [0.0, 0.0, 0.3 + 0.5 * s]
  } else if (t < 0.4) {
    const s = (t - 0.2) / 0.2
    return [0.0, 0.3 * s, 0.8 + 0.2 * s]
  } else if (t < 0.6) {
    const s = (t - 0.4) / 0.2
    return [0.0, 0.3 + 0.5 * s, 1.0 - 0.3 * s]
  } else if (t < 0.8) {
    const s = (t - 0.6) / 0.2
    return [0.6 * s, 0.8 + 0.2 * s, 0.7 - 0.7 * s]
  } else {
    const s = (t - 0.8) / 0.2
    return [0.6 + 0.4 * s, 1.0, 0.0 + 0.3 * s]
  }
}

function updateHeatmapTexture(fluxData: number[]) {
  if (!heatmapTexture) return

  const n = nSailDivisions
  const gridSize = n + 1
  const texSize = heatmapTexture.getSize()

  const maxFlux = Math.max(...fluxData, 1e-10)

  const ctx = heatmapTexture.getContext()
  const cellW = texSize.width / n
  const cellH = texSize.height / n

  ctx.clearRect(0, 0, texSize.width, texSize.height)

  for (let i = 0; i < n; i++) {
    for (let j = 0; j < n; j++) {
      const idx00 = i * gridSize + j
      const idx10 = (i + 1) * gridSize + j
      const idx01 = i * gridSize + (j + 1)
      const idx11 = (i + 1) * gridSize + (j + 1)

      const avgFlux = (fluxData[idx00] + fluxData[idx10] + fluxData[idx01] + fluxData[idx11]) / 4
      const t = avgFlux / maxFlux

      const [r, g, b] = fluxToColor(t)

      ctx.fillStyle = `rgb(${Math.round(r * 255)},${Math.round(g * 255)},${Math.round(b * 255)})`
      ctx.fillRect(j * cellW, (n - 1 - i) * cellH, cellW + 1, cellH + 1)
    }
  }

  heatmapTexture.update()
}

function createScene(eng: Engine): Scene {
  const sc = new Scene(eng)
  sc.clearColor = new Color4(0.015, 0.015, 0.04, 1)
  sc.ambientColor = new Color3(0.08, 0.08, 0.12)

  const camera = new ArcRotateCamera('cam', Math.PI / 4, Math.PI / 3, 2.5, Vector3.Zero(), sc)
  camera.attachControl(eng.getRenderingCanvas()!, true)
  camera.wheelPrecision = 30
  camera.minZ = 0.001
  camera.panningSensibility = 80
  camera.lowerRadiusLimit = 0.3
  camera.upperRadiusLimit = 20

  const sunLight = new DirectionalLight('sun', new Vector3(-1, -0.3, -0.8), sc)
  sunLight.intensity = 1.5
  sunLight.diffuse = new Color3(1.0, 0.97, 0.9)

  const hemiLight = new HemisphericLight('hemi', new Vector3(0, 1, 0), sc)
  hemiLight.intensity = 0.25
  hemiLight.diffuse = new Color3(0.5, 0.55, 0.7)
  hemiLight.groundColor = new Color3(0.08, 0.08, 0.12)

  const earth = MeshBuilder.CreateSphere('earth', { diameter: 1, segments: 48 }, sc)
  const earthMat = new StandardMaterial('earthMat', sc)
  earthMat.diffuseColor = new Color3(0.12, 0.28, 0.55)
  earthMat.specularColor = new Color3(0.3, 0.4, 0.6)
  earthMat.emissiveColor = new Color3(0.02, 0.05, 0.1)
  earthMat.specularPower = 64
  earth.material = earthMat

  const atmo = MeshBuilder.CreateSphere('atmo', { diameter: 1.06, segments: 32 }, sc)
  const atmoMat = new StandardMaterial('atmoMat', sc)
  atmoMat.diffuseColor = new Color3(0.3, 0.5, 0.9)
  atmoMat.emissiveColor = new Color3(0.04, 0.08, 0.18)
  atmoMat.alpha = 0.12
  atmoMat.backFaceCulling = true
  atmo.material = atmoMat

  spacecraftNode = new Mesh('spacecraftRoot', sc)
  spacecraftNode.rotationQuaternion = Quaternion.Identity()

  const busMesh = MeshBuilder.CreateBox('bus', { width: 0.035, height: 0.035, depth: 0.05 }, sc)
  const busMat = new StandardMaterial('busMat', sc)
  busMat.diffuseColor = new Color3(0.65, 0.65, 0.7)
  busMat.specularColor = new Color3(0.5, 0.5, 0.5)
  busMat.emissiveColor = new Color3(0.02, 0.02, 0.03)
  busMesh.material = busMat
  busMesh.parent = spacecraftNode

  createSupportStruts(sc)
  createSailMesh(sc)
  createStarField(sc)

  return sc
}

function createSupportStruts(sc: Scene) {
  const strutMat = new StandardMaterial('strutMat', sc)
  strutMat.diffuseColor = new Color3(0.5, 0.5, 0.55)
  strutMat.specularColor = new Color3(0.3, 0.3, 0.3)

  const directions = [
    { pos: new Vector3(0.25, 0.25, 0), rot: Math.PI / 4 },
    { pos: new Vector3(-0.25, 0.25, 0), rot: -Math.PI / 4 },
    { pos: new Vector3(0.25, -0.25, 0), rot: -Math.PI / 4 },
    { pos: new Vector3(-0.25, -0.25, 0), rot: Math.PI / 4 },
  ]

  directions.forEach((d, idx) => {
    const strut = MeshBuilder.CreateCylinder(`strut${idx}`, {
      height: 0.36, diameter: 0.004, tessellation: 6
    }, sc)
    strut.position = d.pos
    strut.rotation.z = d.rot
    strut.material = strutMat
    strut.parent = spacecraftNode
  })
}

function createSailMesh(sc: Scene) {
  const sailSide = 0.5
  const n = nSailDivisions
  const positions: number[] = []
  const indices: number[] = []
  const normals: number[] = []
  const uvs: number[] = []

  for (let i = 0; i <= n; i++) {
    for (let j = 0; j <= n; j++) {
      const x = (i / n - 0.5) * sailSide
      const y = (j / n - 0.5) * sailSide
      positions.push(x, y, 0.0)
      normals.push(0, 0, 1)
      uvs.push(j / n, 1.0 - i / n)
    }
  }

  for (let i = 0; i < n; i++) {
    for (let j = 0; j < n; j++) {
      const a = i * (n + 1) + j
      const b = a + 1
      const c = (i + 1) * (n + 1) + j
      const d = c + 1
      indices.push(a, c, b)
      indices.push(b, c, d)
    }
  }

  sailBasePositions = new Float32Array(positions)

  if (sailMesh) sailMesh.dispose()

  sailMesh = new Mesh('sail', sc)
  const vertexData = new VertexData()
  vertexData.positions = positions
  vertexData.indices = indices
  vertexData.normals = normals
  vertexData.uvs = uvs
  vertexData.applyToMesh(sailMesh, true)

  const texSize = 256
  heatmapTexture = new DynamicTexture('heatmapTex', texSize, sc, true)
  heatmapTexture.hasAlpha = false

  const ctx = heatmapTexture.getContext()
  ctx.fillStyle = 'rgb(0, 0, 77)'
  ctx.fillRect(0, 0, texSize, texSize)
  heatmapTexture.update()

  const sailMat = new StandardMaterial('sailMat', sc)
  sailMat.diffuseColor = new Color3(0.4, 0.4, 0.45)
  sailMat.specularColor = new Color3(0.3, 0.3, 0.3)
  sailMat.specularPower = 32
  sailMat.emissiveColor = new Color3(0.5, 0.5, 0.5)
  sailMat.alpha = 0.92
  sailMat.backFaceCulling = false
  sailMat.diffuseTexture = heatmapTexture
  sailMat.emissiveTexture = heatmapTexture
  sailMat.useAlphaFromDiffuseTexture = false
  sailMesh.material = sailMat
  sailMesh.parent = spacecraftNode
}

function createStarField(sc: Scene) {
  const starCount = 400
  const starMat = new StandardMaterial('starMat', sc)
  starMat.emissiveColor = new Color3(1, 1, 1)
  starMat.disableLighting = true
  const starBase = MeshBuilder.CreateSphere('starBase', { diameter: 0.08, segments: 4 }, sc)
  starBase.material = starMat
  starBase.isVisible = false

  const matricesData = new Float32Array(16 * starCount)
  for (let i = 0; i < starCount; i++) {
    const theta = Math.random() * Math.PI * 2
    const phi = Math.acos(2 * Math.random() - 1)
    const r = 40 + Math.random() * 60
    const x = r * Math.sin(phi) * Math.cos(theta)
    const y = r * Math.sin(phi) * Math.sin(theta)
    const z = r * Math.cos(phi)
    const scale = 0.3 + Math.random() * 1.5
    const matrix = Matrix.Compose(
      new Vector3(scale, scale, scale),
      Quaternion.Identity(),
      new Vector3(x, y, z)
    )
    matrix.copyToArray(matricesData, i * 16)
  }
  starBase.thinInstanceSetBuffer('matrix', matricesData)
}

function updateFromFrame(frame: SimulationFrame) {
  if (!spacecraftNode || !scene) return

  const [px, py, pz] = frame.position
  spacecraftNode.position.set(px * SCALE, py * SCALE, pz * SCALE)

  const [qw, qx, qy, qz] = frame.attitude.quaternion
  spacecraftNode.rotationQuaternion = new Quaternion(qx, qy, qz, qw)

  if (sailMesh && frame.deformation && sailBasePositions) {
    const positions = sailMesh.getVerticesData(VertexData.PositionKind)
    if (positions) {
      const deformScale = 500
      const nodeCount = Math.min(frame.deformation.length, positions.length / 3)
      for (let i = 0; i < nodeCount; i++) {
        const node = frame.deformation[i]
        positions[i * 3]     = sailBasePositions[i * 3]     + node.dx * deformScale
        positions[i * 3 + 1] = sailBasePositions[i * 3 + 1] + node.dy * deformScale
        positions[i * 3 + 2] = sailBasePositions[i * 3 + 2] + node.dz * deformScale
      }
      sailMesh.updateVerticesData(VertexData.PositionKind, positions)

      const normData = sailMesh.getVerticesData(VertexData.NormalKind)
      if (normData) {
        VertexData.ComputeNormals(positions, sailMesh.getIndices()!, normData)
        sailMesh.updateVerticesData(VertexData.NormalKind, normData)
      }
    }
  }

  if (frame.flux_density && frame.flux_density.length > 0 && heatmapTexture) {
    updateHeatmapTexture(frame.flux_density)
  } else if (heatmapTexture) {
    const n = nSailDivisions
    const gridSize = n + 1
    const nNodes = gridSize * gridSize
    const zeroFlux = new Array(nNodes).fill(0)
    updateHeatmapTexture(zeroFlux)
  }
}

function updateOrbitLine(points: number[][]) {
  if (!scene) return
  if (orbitLine) orbitLine.dispose()
  if (points.length < 2) return

  const babylonPoints = points.map(p => new Vector3(p[0] * SCALE, p[1] * SCALE, p[2] * SCALE))
  orbitLine = MeshBuilder.CreateLines('orbit', { points: babylonPoints }, scene)
  orbitLine.color = new Color3(0.2, 0.4, 0.85)
}

watch(() => props.frame, (newFrame) => {
  if (newFrame) updateFromFrame(newFrame)
}, { deep: true })

watch(() => props.orbitPoints, (points) => {
  updateOrbitLine(points)
}, { deep: true })

onMounted(() => {
  if (!canvasRef.value) return
  engine = new Engine(canvasRef.value, true, {
    preserveDrawingBuffer: true,
    stencil: true,
    antialias: true
  })
  scene = createScene(engine)

  engine.runRenderLoop(() => {
    scene?.render()
  })

  const onResize = () => engine?.resize()
  window.addEventListener('resize', onResize)

  emit('scene-ready')
})

onUnmounted(() => {
  scene?.dispose()
  engine?.dispose()
})
</script>

<template>
  <canvas ref="canvasRef" style="width:100%;height:100%;display:block;outline:none;"></canvas>
</template>
