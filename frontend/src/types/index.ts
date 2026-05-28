export interface OrbitalElements {
  semi_major_axis: number
  eccentricity: number
  inclination: number
  raan: number
  arg_perigee: number
  true_anomaly: number
}

export interface SailParams {
  area: number
  mass: number
  reflectivity: number
  thickness: number
  elastic_modulus: number
  poisson_ratio: number
  pretension: number
}

export interface SpacecraftParams {
  bus_mass: number
  bus_size: number[]
  sail_params: SailParams
  orbital_elements: OrbitalElements
}

export interface SimulationConfig {
  dt: number
  duration: number
  include_srp: boolean
  include_deformation: boolean
  include_j2: boolean
}

export interface DeformationNode {
  x: number
  y: number
  z: number
  dx: number
  dy: number
  dz: number
}

export interface AttitudeState {
  quaternion: number[]
  angular_velocity: number[]
  euler_angles: number[]
}

export interface ForceVector {
  fx: number
  fy: number
  fz: number
  tx: number
  ty: number
  tz: number
}

export interface SimulationFrame {
  time: number
  position: number[]
  velocity: number[]
  attitude: AttitudeState
  srp_force: ForceVector
  deformation: DeformationNode[] | null
  max_deformation: number
  flux_density: number[] | null
  orbit_number: number
}
