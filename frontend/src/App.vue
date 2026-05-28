<script setup lang="ts">
import { ref, onUnmounted } from 'vue'
import SceneViewer from './components/SceneViewer.vue'
import ControlPanel from './components/ControlPanel.vue'
import TelemetryPanel from './components/TelemetryPanel.vue'
import { createSimulationWebSocket, fetchOrbitPoints } from './services/api'
import type { SimulationFrame, SpacecraftParams, SimulationConfig } from './types'

const currentFrame = ref<SimulationFrame | null>(null)
const orbitPoints = ref<number[][]>([])
const running = ref(false)
let ws: WebSocket | null = null

async function handleStart(data: { params: SpacecraftParams; config: SimulationConfig }) {
  running.value = true
  currentFrame.value = null

  try {
    const points = await fetchOrbitPoints(data.params)
    orbitPoints.value = points
  } catch (e) {
    console.error('Failed to fetch orbit points:', e)
  }

  ws = createSimulationWebSocket(
    data.params,
    data.config,
    (frame: SimulationFrame) => {
      currentFrame.value = frame
    },
    (err) => {
      console.error('WebSocket error:', err)
      running.value = false
    },
    10
  )
}

function handleStop() {
  if (ws) {
    ws.close()
    ws = null
  }
  running.value = false
}

onUnmounted(() => {
  if (ws) ws.close()
})
</script>

<template>
  <div class="app-layout">
    <header class="app-header">
      <div class="header-left">
        <h1>航天器柔性薄膜帆太阳光压仿真</h1>
        <span class="subtitle">OrbitPropagator · SRP Nonlinear Deformation</span>
      </div>
      <div class="header-status" :class="{ active: running }">
        <span class="status-dot"></span>
        {{ running ? '仿真运行中' : '待机' }}
      </div>
    </header>

    <main class="app-main">
      <aside class="panel panel-left">
        <ControlPanel
          :running="running"
          @start="handleStart"
          @stop="handleStop"
        />
      </aside>

      <section class="viewport">
        <SceneViewer
          :frame="currentFrame"
          :orbit-points="orbitPoints"
        />
      </section>

      <aside class="panel panel-right">
        <TelemetryPanel :frame="currentFrame" />
      </aside>
    </main>
  </div>
</template>
