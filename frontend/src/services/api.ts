import type { SpacecraftParams, SimulationConfig, SimulationFrame } from '../types'

const API_BASE = '/api'

export async function fetchOrbitPoints(params: SpacecraftParams): Promise<number[][]> {
  const res = await fetch(`${API_BASE}/simulate/orbit_points`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(params),
  })
  const data = await res.json()
  return data.points
}

export async function fetchSailMesh(params: SpacecraftParams): Promise<any> {
  const res = await fetch(`${API_BASE}/simulate/sail_mesh`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(params),
  })
  return res.json()
}

export async function fetchBatchFrames(
  params: SpacecraftParams,
  config: SimulationConfig,
  nFrames: number = 100
): Promise<SimulationFrame[]> {
  const res = await fetch(`${API_BASE}/simulate/batch?n_frames=${nFrames}`, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ params, config }),
  })
  return res.json()
}

export function createSimulationWebSocket(
  params: SpacecraftParams,
  config: SimulationConfig,
  onFrame: (frame: SimulationFrame) => void,
  onError?: (err: Event) => void,
  frameSkip: number = 10
): WebSocket {
  const wsProtocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
  const wsUrl = `${wsProtocol}//${window.location.host}/ws/simulate`
  const ws = new WebSocket(wsUrl)

  ws.onopen = () => {
    ws.send(JSON.stringify({ params, config, frame_skip: frameSkip }))
  }

  ws.onmessage = (event) => {
    try {
      const frame = JSON.parse(event.data) as SimulationFrame
      onFrame(frame)
    } catch (e) {
      console.error('Failed to parse frame:', e)
    }
  }

  ws.onerror = (event) => {
    if (onError) onError(event)
  }

  return ws
}
