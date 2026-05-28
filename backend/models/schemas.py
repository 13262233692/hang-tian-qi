from pydantic import BaseModel
from typing import List, Optional


class OrbitalElements(BaseModel):
    semi_major_axis: float = 7000.0
    eccentricity: float = 0.01
    inclination: float = 28.5
    raan: float = 0.0
    arg_perigee: float = 0.0
    true_anomaly: float = 0.0


class SailParams(BaseModel):
    area: float = 1200.0
    mass: float = 5.0
    reflectivity: float = 0.9
    thickness: float = 2.5e-6
    elastic_modulus: float = 2.5e9
    poisson_ratio: float = 0.34
    pretension: float = 0.5


class SpacecraftParams(BaseModel):
    bus_mass: float = 100.0
    bus_size: List[float] = [1.0, 1.0, 1.5]
    sail_params: SailParams = SailParams()
    orbital_elements: OrbitalElements = OrbitalElements()


class SimulationConfig(BaseModel):
    dt: float = 1.0
    duration: float = 57600.0
    include_srp: bool = True
    include_deformation: bool = True
    include_j2: bool = True


class DeformationNode(BaseModel):
    x: float
    y: float
    z: float
    dx: float = 0.0
    dy: float = 0.0
    dz: float = 0.0


class AttitudeState(BaseModel):
    quaternion: List[float] = [1.0, 0.0, 0.0, 0.0]
    angular_velocity: List[float] = [0.0, 0.0, 0.0]
    euler_angles: List[float] = [0.0, 0.0, 0.0]


class ForceVector(BaseModel):
    fx: float = 0.0
    fy: float = 0.0
    fz: float = 0.0
    tx: float = 0.0
    ty: float = 0.0
    tz: float = 0.0


class SimulationFrame(BaseModel):
    time: float
    position: List[float]
    velocity: List[float]
    attitude: AttitudeState
    srp_force: ForceVector
    deformation: Optional[List[DeformationNode]] = None
    max_deformation: float = 0.0
    flux_density: Optional[List[float]] = None
    orbit_number: int = 0
