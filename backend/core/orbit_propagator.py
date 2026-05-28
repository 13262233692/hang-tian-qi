import numpy as np
from typing import Tuple


class OrbitPropagator:
    MU_EARTH = 3.986004418e5
    R_EARTH = 6371.0
    J2 = 1.08263e-3
    OMEGA_EARTH = 7.2921159e-5

    def __init__(self, semi_major_axis: float, eccentricity: float,
                 inclination: float, raan: float, arg_perigee: float,
                 true_anomaly: float):
        self.a = semi_major_axis
        self.e = eccentricity
        self.i = np.radians(inclination)
        self.raan = np.radians(raan)
        self.w = np.radians(arg_perigee)
        self.nu = np.radians(true_anomaly)
        self.n = np.sqrt(self.MU_EARTH / self.a ** 3)
        self.period = 2 * np.pi / self.n

    def orbital_to_cartesian(self, nu: float = None) -> Tuple[np.ndarray, np.ndarray]:
        if nu is None:
            nu = self.nu
        p = self.a * (1 - self.e ** 2)
        r = p / (1 + self.e * np.cos(nu))

        r_pqw = np.array([r * np.cos(nu), r * np.sin(nu), 0.0])
        v_pqw = np.sqrt(self.MU_EARTH / p) * np.array([-np.sin(nu), self.e + np.cos(nu), 0.0])

        R = self._rotation_matrix()
        return R @ r_pqw, R @ v_pqw

    def _rotation_matrix(self) -> np.ndarray:
        cos_raan, sin_raan = np.cos(self.raan), np.sin(self.raan)
        cos_w, sin_w = np.cos(self.w), np.sin(self.w)
        cos_i, sin_i = np.cos(self.i), np.sin(self.i)

        R3_raan = np.array([
            [cos_raan, -sin_raan, 0],
            [sin_raan, cos_raan, 0],
            [0, 0, 1]
        ])
        R1_i = np.array([
            [1, 0, 0],
            [0, cos_i, -sin_i],
            [0, sin_i, cos_i]
        ])
        R3_w = np.array([
            [cos_w, -sin_w, 0],
            [sin_w, cos_w, 0],
            [0, 0, 1]
        ])
        return R3_raan @ R1_i @ R3_w

    def kepler_equation(self, M: float, tol: float = 1e-12) -> float:
        E = M
        for _ in range(100):
            dE = (M - E + self.e * np.sin(E)) / (1 - self.e * np.cos(E))
            E += dE
            if abs(dE) < tol:
                break
        return E

    def propagate(self, dt: float, include_j2: bool = True) -> Tuple[np.ndarray, np.ndarray]:
        E0 = 2 * np.arctan2(
            np.sqrt(1 - self.e) * np.sin(self.nu / 2),
            np.sqrt(1 + self.e) * np.cos(self.nu / 2)
        )
        M0 = E0 - self.e * np.sin(E0)
        M = M0 + self.n * dt

        E = self.kepler_equation(M)
        nu = 2 * np.arctan2(
            np.sqrt(1 + self.e) * np.sin(E / 2),
            np.sqrt(1 - self.e) * np.cos(E / 2)
        )

        if include_j2:
            self._apply_j2_perturbation(dt)

        self.nu = nu
        return self.orbital_to_cartesian(nu)

    def _apply_j2_perturbation(self, dt: float) -> None:
        p = self.a * (1 - self.e ** 2)
        n = self.n

        raan_dot = -3 / 2 * n * self.J2 * (self.R_EARTH / p) ** 2 * np.cos(self.i)
        w_dot = 3 / 4 * n * self.J2 * (self.R_EARTH / p) ** 2 * (5 * np.cos(self.i) ** 2 - 1)

        self.raan += raan_dot * dt
        self.w += w_dot * dt

    def get_sun_direction(self, time_seconds: float) -> np.ndarray:
        earth_sun_angle = self.OMEGA_EARTH * time_seconds * (365.25 / 366.25)
        sun_dir = np.array([np.cos(earth_sun_angle), np.sin(earth_sun_angle), 0.0])
        return sun_dir / np.linalg.norm(sun_dir)

    def get_orbit_points(self, n_points: int = 200) -> np.ndarray:
        nus = np.linspace(0, 2 * np.pi, n_points)
        points = np.zeros((n_points, 3))
        for idx, nu_val in enumerate(nus):
            pos, _ = self.orbital_to_cartesian(nu_val)
            points[idx] = pos
        return points
