import asyncio
import json
import numpy as np
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from models.schemas import (
    SpacecraftParams, SimulationConfig, SimulationFrame,
    AttitudeState, ForceVector, DeformationNode
)
from core.orbit_propagator import OrbitPropagator
from core.srp_model import SRPModel
from core.sail_deformation import SailDeformation
from core.attitude import AttitudeDynamics

router = APIRouter()


class TorqueRateLimiter:
    def __init__(self, max_rate: float = 1e-6, time_constant: float = 10.0):
        self.max_rate = max_rate
        self.time_constant = time_constant
        self.last_torque = np.zeros(3)
        self._smoothed_torque = np.zeros(3)

    def apply(self, target_torque: np.ndarray, dt: float) -> np.ndarray:
        tau = max(self.time_constant, dt)
        alpha = dt / tau
        self._smoothed_torque = (1 - alpha) * self._smoothed_torque + alpha * target_torque

        max_change = self.max_rate * dt
        torque_change = self._smoothed_torque - self.last_torque
        change_mag = np.linalg.norm(torque_change)

        if change_mag > max_change and change_mag > 1e-20:
            limited_change = torque_change * (max_change / change_mag)
            self._smoothed_torque = self.last_torque + limited_change

        self.last_torque = self._smoothed_torque.copy()
        return self._smoothed_torque

    def reset(self):
        self.last_torque = np.zeros(3)
        self._smoothed_torque = np.zeros(3)


class SimulationEngine:
    def __init__(self, params: SpacecraftParams, config: SimulationConfig):
        self.params = params
        self.config = config
        self.orbit = OrbitPropagator(
            semi_major_axis=params.orbital_elements.semi_major_axis,
            eccentricity=params.orbital_elements.eccentricity,
            inclination=params.orbital_elements.inclination,
            raan=params.orbital_elements.raan,
            arg_perigee=params.orbital_elements.arg_perigee,
            true_anomaly=params.orbital_elements.true_anomaly
        )
        self.srp = SRPModel(
            sail_area=params.sail_params.area,
            reflectivity=params.sail_params.reflectivity,
            mass=params.sail_params.mass + params.bus_mass
        )
        sail_side = np.sqrt(params.sail_params.area)
        self.sail = SailDeformation(
            side_length=sail_side,
            n_divisions=8,
            thickness=params.sail_params.thickness,
            elastic_modulus=params.sail_params.elastic_modulus,
            poisson_ratio=params.sail_params.poisson_ratio,
            pretension=params.sail_params.pretension
        )
        bus_size = params.bus_size
        Ix = params.bus_mass / 12 * (bus_size[1] ** 2 + bus_size[2] ** 2)
        Iy = params.bus_mass / 12 * (bus_size[0] ** 2 + bus_size[2] ** 2)
        Iz = params.bus_mass / 12 * (bus_size[0] ** 2 + bus_size[1] ** 2)
        sail_I = params.sail_params.mass * params.sail_params.area / 6

        inertia = np.diag([
            Ix + sail_I * 0.5,
            Iy + sail_I * 0.5,
            Iz + sail_I
        ])
        init_tilt = np.radians(15.0)
        init_quat = np.array([
            np.cos(init_tilt / 2),
            np.sin(init_tilt / 2) * 0.0,
            np.sin(init_tilt / 2) * 1.0,
            0.0
        ])
        init_quat /= np.linalg.norm(init_quat)
        self.attitude = AttitudeDynamics(inertia, initial_quaternion=init_quat)
        self.time = 0.0
        self.orbit_number = 0

        self._torque_limiter = TorqueRateLimiter(max_rate=1e-5, time_constant=5.0)
        self._last_shadow_factor = 1.0
        self._consecutive_errors = 0

    def step(self) -> SimulationFrame:
        nominal_dt = self.config.dt
        effective_dt = nominal_dt
        effective_substeps = 1

        try:
            position, velocity = self.orbit.propagate(nominal_dt, include_j2=self.config.include_j2)
        except Exception as e:
            self._consecutive_errors += 1
            position = self.orbit.orbital_to_cartesian()[0]
            velocity = np.zeros(3)

        sun_dir = self.orbit.get_sun_direction(self.time)

        shadow_factor, near_transition = self.srp.compute_shadow_factor(position, sun_dir)

        if near_transition:
            effective_dt = nominal_dt * 0.2
            effective_substeps = 5

        dt_per_substep = effective_dt / max(1, effective_substeps)

        sail_normal = self.attitude.get_sail_normal_body()

        srp_force = np.zeros(3)
        srp_torque = np.zeros(3)
        deformation_data = None
        max_deformation = 0.0
        flux_density_data = None
        deformation = np.zeros((self.sail.n_nodes, 3))

        if self.config.include_srp and shadow_factor > 1e-6:
            srp_force_raw = self.srp.compute_srp_force(sun_dir, sail_normal) * shadow_factor

            if self.config.include_deformation:
                try:
                    deformation = self.sail.compute_nonlinear_deformation(
                        srp_force_raw, sail_normal, self.attitude.q
                    )
                    cop_offset = self.srp.compute_center_of_pressure_offset(
                        deformation, self.sail.nodes
                    )
                    srp_torque_raw = self.srp.compute_srp_torque(srp_force_raw, cop_offset)
                    max_deformation = float(np.max(np.linalg.norm(deformation, axis=1)))

                    deformation_data = []
                    for k in range(len(self.sail.nodes)):
                        deformation_data.append(DeformationNode(
                            x=float(self.sail.nodes[k, 0]),
                            y=float(self.sail.nodes[k, 1]),
                            z=float(self.sail.nodes[k, 2]),
                            dx=float(deformation[k, 0]),
                            dy=float(deformation[k, 1]),
                            dz=float(deformation[k, 2])
                        ))
                except Exception:
                    deformation = np.zeros((self.sail.n_nodes, 3))
                    cop_offset = np.array([0.0, 0.01, 0.0])
                    srp_torque_raw = self.srp.compute_srp_torque(srp_force_raw, cop_offset)
                    max_deformation = 0.0
            else:
                cop_offset = np.array([0.0, 0.01, 0.0])
                srp_torque_raw = self.srp.compute_srp_torque(srp_force_raw, cop_offset)

            srp_torque_limited = self._torque_limiter.apply(srp_torque_raw, dt_per_substep)
            srp_force = srp_force_raw
            srp_torque = srp_torque_limited

            try:
                flux_density = self.srp.compute_node_flux_density(
                    sun_dir, self.sail.nodes, deformation,
                    self.attitude.q, shadow_factor, self.sail.n
                )
                flux_density_data = flux_density.tolist()
            except Exception:
                flux_density_data = None

            try:
                for _ in range(effective_substeps):
                    self.attitude.propagate(srp_torque_limited, dt_per_substep)
            except Exception:
                pass
        else:
            srp_force = np.zeros(3)
            srp_torque = np.zeros(3)
            zero_torque = self._torque_limiter.apply(np.zeros(3), dt_per_substep)
            try:
                for _ in range(effective_substeps):
                    self.attitude.propagate(zero_torque, dt_per_substep)
            except Exception:
                pass

        self._last_shadow_factor = shadow_factor
        self.time += nominal_dt

        period = self.orbit.period
        self.orbit_number = int(self.time / period)

        srp_torque_final = self._torque_limiter.last_torque

        return SimulationFrame(
            time=self.time,
            position=position.tolist(),
            velocity=velocity.tolist(),
            attitude=AttitudeState(
                quaternion=self.attitude.q.tolist(),
                angular_velocity=self.attitude.omega.tolist(),
                euler_angles=self.attitude.get_euler_angles().tolist()
            ),
            srp_force=ForceVector(
                fx=float(srp_force[0]),
                fy=float(srp_force[1]),
                fz=float(srp_force[2]),
                tx=float(srp_torque_final[0]),
                ty=float(srp_torque_final[1]),
                tz=float(srp_torque_final[2])
            ),
            deformation=deformation_data,
            max_deformation=max_deformation,
            flux_density=flux_density_data,
            orbit_number=self.orbit_number
        )


@router.post("/simulate/frame")
async def simulate_single_frame(params: SpacecraftParams, config: SimulationConfig):
    engine = SimulationEngine(params, config)
    frame = engine.step()
    return frame


@router.post("/simulate/batch")
async def simulate_batch(params: SpacecraftParams, config: SimulationConfig,
                         n_frames: int = 100):
    engine = SimulationEngine(params, config)
    frames = []
    for _ in range(n_frames):
        frames.append(engine.step())
    return frames


@router.post("/simulate/orbit_points")
async def get_orbit_points(params: SpacecraftParams):
    orbit = OrbitPropagator(
        semi_major_axis=params.orbital_elements.semi_major_axis,
        eccentricity=params.orbital_elements.eccentricity,
        inclination=params.orbital_elements.inclination,
        raan=params.orbital_elements.raan,
        arg_perigee=params.orbital_elements.arg_perigee,
        true_anomaly=params.orbital_elements.true_anomaly
    )
    points = orbit.get_orbit_points(200)
    return {"points": points.tolist()}


@router.post("/simulate/sail_mesh")
async def get_sail_mesh(params: SpacecraftParams):
    sail_side = np.sqrt(params.sail_params.area)
    sail = SailDeformation(
        side_length=sail_side,
        n_divisions=8,
        thickness=params.sail_params.thickness,
        elastic_modulus=params.sail_params.elastic_modulus,
        poisson_ratio=params.sail_params.poisson_ratio,
        pretension=params.sail_params.pretension
    )
    return sail.get_mesh_data()


@router.websocket("/ws/simulate")
async def websocket_simulate(websocket: WebSocket):
    await websocket.accept()

    try:
        init_data = await asyncio.wait_for(websocket.receive_text(), timeout=30.0)
        init = json.loads(init_data)

        params = SpacecraftParams(**init.get("params", {}))
        config = SimulationConfig(**init.get("config", {}))
        engine = SimulationEngine(params, config)

        frame_skip = init.get("frame_skip", 10)
        running = True
        consecutive_errors = 0

        while running and consecutive_errors < 100:
            try:
                try:
                    ctrl = await asyncio.wait_for(websocket.receive_text(), timeout=0.005)
                    ctrl_msg = json.loads(ctrl)
                    if ctrl_msg.get("action") == "stop":
                        break
                    elif ctrl_msg.get("action") == "update":
                        if "config" in ctrl_msg:
                            for k, v in ctrl_msg["config"].items():
                                if hasattr(engine.config, k):
                                    setattr(engine.config, k, v)
                except asyncio.TimeoutError:
                    pass

                for _ in range(frame_skip):
                    frame = engine.step()

                frame_dict = frame.model_dump()
                await websocket.send_json(frame_dict)
                consecutive_errors = 0

            except WebSocketDisconnect:
                break
            except Exception as e:
                consecutive_errors += 1
                await asyncio.sleep(0.01)

    except WebSocketDisconnect:
        pass
    except Exception as e:
        try:
            await websocket.send_json({"error": str(e)})
        except Exception:
            pass
    finally:
        try:
            await websocket.close()
        except Exception:
            pass
