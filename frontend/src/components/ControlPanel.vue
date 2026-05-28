<script setup lang="ts">
import { reactive } from 'vue'
import type { SpacecraftParams, SimulationConfig } from '../types'

const props = defineProps<{
  running: boolean
}>()

const emit = defineEmits<{
  start: [data: { params: SpacecraftParams; config: SimulationConfig }]
  stop: []
}>()

const params = reactive<SpacecraftParams>({
  bus_mass: 100,
  bus_size: [1.0, 1.0, 1.5],
  sail_params: {
    area: 1200,
    mass: 5,
    reflectivity: 0.9,
    thickness: 2.5e-6,
    elastic_modulus: 2.5e9,
    poisson_ratio: 0.34,
    pretension: 0.5,
  },
  orbital_elements: {
    semi_major_axis: 7000,
    eccentricity: 0.01,
    inclination: 28.5,
    raan: 0,
    arg_perigee: 0,
    true_anomaly: 0,
  },
})

const config = reactive<SimulationConfig>({
  dt: 1.0,
  duration: 57600,
  include_srp: true,
  include_deformation: true,
  include_j2: true,
})

function handleStart() {
  emit('start', { params: { ...params }, config: { ...config } })
}

function handleStop() {
  emit('stop')
}
</script>

<template>
  <div class="control-panel">
    <h2>仿真控制</h2>

    <div class="section">
      <h3>轨道参数</h3>
      <div class="field">
        <label>半长轴 (km)</label>
        <input type="number" v-model.number="params.orbital_elements.semi_major_axis" step="100" />
      </div>
      <div class="field">
        <label>偏心率</label>
        <input type="number" v-model.number="params.orbital_elements.eccentricity" step="0.001" min="0" max="0.9" />
      </div>
      <div class="field">
        <label>轨道倾角 (°)</label>
        <input type="number" v-model.number="params.orbital_elements.inclination" step="0.5" />
      </div>
      <div class="field">
        <label>升交点赤经 (°)</label>
        <input type="number" v-model.number="params.orbital_elements.raan" step="1" />
      </div>
      <div class="field">
        <label>近地点幅角 (°)</label>
        <input type="number" v-model.number="params.orbital_elements.arg_perigee" step="1" />
      </div>
      <div class="field">
        <label>真近点角 (°)</label>
        <input type="number" v-model.number="params.orbital_elements.true_anomaly" step="1" />
      </div>
    </div>

    <div class="section">
      <h3>帆面参数</h3>
      <div class="field">
        <label>面积 (m²)</label>
        <input type="number" v-model.number="params.sail_params.area" step="10" />
      </div>
      <div class="field">
        <label>质量 (kg)</label>
        <input type="number" v-model.number="params.sail_params.mass" step="0.5" />
      </div>
      <div class="field">
        <label>反射率</label>
        <input type="number" v-model.number="params.sail_params.reflectivity" step="0.05" min="0" max="1" />
      </div>
      <div class="field">
        <label>膜厚 (μm)</label>
        <input type="number" v-model.number="params.sail_params.thickness" step="0.1e-6" />
      </div>
      <div class="field">
        <label>弹性模量 (GPa)</label>
        <input type="number" v-model.number="params.sail_params.elastic_modulus" step="0.1e9" />
      </div>
      <div class="field">
        <label>泊松比</label>
        <input type="number" v-model.number="params.sail_params.poisson_ratio" step="0.01" />
      </div>
      <div class="field">
        <label>预张力 (N/m)</label>
        <input type="number" v-model.number="params.sail_params.pretension" step="0.1" />
      </div>
    </div>

    <div class="section">
      <h3>仿真配置</h3>
      <div class="field">
        <label>时间步长 (s)</label>
        <input type="number" v-model.number="config.dt" step="0.5" min="0.1" />
      </div>
      <div class="field check">
        <label><input type="checkbox" v-model="config.include_srp" /> 太阳光压</label>
      </div>
      <div class="field check">
        <label><input type="checkbox" v-model="config.include_deformation" /> 帆面形变</label>
      </div>
      <div class="field check">
        <label><input type="checkbox" v-model="config.include_j2" /> J2摄动</label>
      </div>
    </div>

    <div class="actions">
      <button v-if="!running" class="btn-start" @click="handleStart">▶ 启动仿真</button>
      <button v-else class="btn-stop" @click="handleStop">■ 停止</button>
    </div>
  </div>
</template>
