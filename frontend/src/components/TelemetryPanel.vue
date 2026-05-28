<script setup lang="ts">
import { computed } from 'vue'
import type { SimulationFrame } from '../types'

const props = defineProps<{
  frame: SimulationFrame | null
}>()

const timeStr = computed(() => {
  if (!props.frame) return '--:--:--'
  const t = props.frame.time
  const h = Math.floor(t / 3600)
  const m = Math.floor((t % 3600) / 60)
  const s = Math.floor(t % 60)
  return `${String(h).padStart(2, '0')}:${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`
})

const altitude = computed(() => {
  if (!props.frame) return '0'
  const r = Math.sqrt(
    props.frame.position[0] ** 2 +
    props.frame.position[1] ** 2 +
    props.frame.position[2] ** 2
  )
  return (r - 6371).toFixed(1)
})

const velocity = computed(() => {
  if (!props.frame) return '0'
  const v = Math.sqrt(
    props.frame.velocity[0] ** 2 +
    props.frame.velocity[1] ** 2 +
    props.frame.velocity[2] ** 2
  )
  return v.toFixed(3)
})

const srpMagnitude = computed(() => {
  if (!props.frame) return '0'
  const f = props.frame.srp_force
  return Math.sqrt(f.fx ** 2 + f.fy ** 2 + f.fz ** 2).toExponential(3)
})

const torqueMagnitude = computed(() => {
  if (!props.frame) return '0'
  const t = props.frame.srp_force
  return Math.sqrt(t.tx ** 2 + t.ty ** 2 + t.tz ** 2).toExponential(3)
})

const angularRate = computed(() => {
  if (!props.frame) return '0'
  const w = props.frame.attitude.angular_velocity
  const deg = Math.sqrt(w[0] ** 2 + w[1] ** 2 + w[2] ** 2)
  return (deg * 180 / Math.PI).toFixed(6)
})

const eulerStr = computed(() => {
  if (!props.frame) return '0.00 / 0.00 / 0.00'
  const e = props.frame.attitude.euler_angles
  return `${e[0].toFixed(3)} / ${e[1].toFixed(3)} / ${e[2].toFixed(3)}`
})

const maxDeform = computed(() => {
  if (!props.frame) return '0'
  return props.frame.max_deformation.toExponential(3)
})

const quatStr = computed(() => {
  if (!props.frame) return '--'
  return props.frame.attitude.quaternion.map(q => q.toFixed(4)).join(', ')
})
</script>

<template>
  <div class="telemetry-panel">
    <h2>遥测数据</h2>

    <div class="section">
      <h3>轨道状态</h3>
      <div class="telem-row">
        <span class="label">仿真时间</span>
        <span class="value">{{ timeStr }}</span>
      </div>
      <div class="telem-row">
        <span class="label">轨道圈数</span>
        <span class="value">{{ frame?.orbit_number ?? 0 }}</span>
      </div>
      <div class="telem-row">
        <span class="label">轨道高度</span>
        <span class="value">{{ altitude }} km</span>
      </div>
      <div class="telem-row">
        <span class="label">速度</span>
        <span class="value">{{ velocity }} km/s</span>
      </div>
    </div>

    <div class="section">
      <h3>姿态状态</h3>
      <div class="telem-row">
        <span class="label">欧拉角 (R/P/Y)</span>
        <span class="value mono">{{ eulerStr }}°</span>
      </div>
      <div class="telem-row">
        <span class="label">角速率</span>
        <span class="value">{{ angularRate }} °/s</span>
      </div>
      <div class="telem-row">
        <span class="label">四元数</span>
        <span class="value mono">{{ quatStr }}</span>
      </div>
    </div>

    <div class="section">
      <h3>太阳光压</h3>
      <div class="telem-row">
        <span class="label">SRP 力</span>
        <span class="value">{{ srpMagnitude }} N</span>
      </div>
      <div class="telem-row">
        <span class="label">SRP 力矩</span>
        <span class="value">{{ torqueMagnitude }} N·m</span>
      </div>
    </div>

    <div class="section">
      <h3>帆面形变</h3>
      <div class="telem-row">
        <span class="label">最大形变量</span>
        <span class="value">{{ maxDeform }} m</span>
      </div>
    </div>
  </div>
</template>
