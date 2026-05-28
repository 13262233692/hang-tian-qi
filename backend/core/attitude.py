import numpy as np
from typing import Tuple


class AttitudeDynamics:
    def __init__(self, inertia: np.ndarray, initial_quaternion: np.ndarray = None,
                 initial_omega: np.ndarray = None):
        self.I = np.array(inertia, dtype=float)
        self.I_inv = np.linalg.inv(self.I)
        self.q = np.array(initial_quaternion, dtype=float) if initial_quaternion is not None \
            else np.array([1.0, 0.0, 0.0, 0.0], dtype=float)
        self.omega = np.array(initial_omega, dtype=float) if initial_omega is not None \
            else np.array([0.0, 0.0, 0.0], dtype=float)
        self.I_diag = np.diag(self.I) if self.I.ndim == 2 else self.I

        self._max_omega = 1.0
        self._omega_saturation = 10.0
        self._numerical_damping = 1e-8
        self._recovery_count = 0
        self._last_valid_q = self.q.copy()
        self._last_valid_omega = self.omega.copy()
        self._consecutive_failures = 0

    def propagate(self, torque: np.ndarray, dt: float, max_substeps: int = 100) -> Tuple[np.ndarray, np.ndarray]:
        if dt <= 0:
            return self.q.copy(), self.omega.copy()

        original_dt = dt
        current_dt = dt
        substep_count = 0
        remaining_dt = dt

        min_effective_dt = dt / max_substeps
        max_omega_magnitude = self._max_omega

        while remaining_dt > 1e-12 and substep_count < max_substeps:
            try:
                omega_mag = np.linalg.norm(self.omega)
                if omega_mag > 1e-6:
                    max_omega_magnitude = max(max_omega_magnitude, omega_mag)
                    suggested_dt = 0.05 / omega_mag
                    current_dt = min(remaining_dt, suggested_dt)
                else:
                    current_dt = remaining_dt

                current_dt = max(current_dt, min_effective_dt)
                current_dt = min(current_dt, remaining_dt)

                self._single_step_integrate(torque, current_dt)

                self._apply_numerical_damping(current_dt)

                self._ensure_stability()

                remaining_dt -= current_dt
                substep_count += 1
                self._consecutive_failures = 0

            except Exception as e:
                self._consecutive_failures += 1
                if self._consecutive_failures > 3:
                    self._emergency_recovery()
                    remaining_dt = 0
                else:
                    current_dt *= 0.5
                    if current_dt < min_effective_dt:
                        self._emergency_recovery()
                        remaining_dt = 0

        if substep_count >= max_substeps and remaining_dt > 1e-12:
            self._emergency_recovery()

        self.q /= (np.linalg.norm(self.q) + 1e-15)
        if self.q[0] < 0:
            self.q = -self.q

        self._last_valid_q = self.q.copy()
        self._last_valid_omega = self.omega.copy()

        return self.q.copy(), self.omega.copy()

    def _single_step_integrate(self, torque: np.ndarray, dt: float):
        I = self.I
        omega = self.omega

        alpha = self.I_inv @ (torque - np.cross(omega, I @ omega))

        omega_new = omega + alpha * dt

        omega_avg = 0.5 * (omega + omega_new)
        omega_norm = np.linalg.norm(omega_avg)

        if omega_norm > 1e-12:
            theta = omega_norm * dt
            axis = omega_avg / omega_norm
            dq = self._axis_angle_to_quaternion(axis, theta)
            self.q = self._quaternion_multiply(dq, self.q)
        else:
            dq = np.array([
                1.0,
                0.5 * dt * omega_avg[0],
                0.5 * dt * omega_avg[1],
                0.5 * dt * omega_avg[2]
            ])
            self.q = self._quaternion_multiply(dq, self.q)

        self.omega = omega_new

        q_norm = np.linalg.norm(self.q)
        if q_norm > 1e-15:
            self.q /= q_norm

    def _apply_numerical_damping(self, dt: float):
        damping_coeff = self._numerical_damping
        self.omega *= (1.0 - damping_coeff * dt * 1e4)

        omega_mag = np.linalg.norm(self.omega)
        if omega_mag > self._omega_saturation:
            self.omega = self.omega * (self._omega_saturation / omega_mag)

    def _ensure_stability(self):
        q_norm = np.linalg.norm(self.q)
        if q_norm < 0.5 or q_norm > 2.0:
            self.q = self._last_valid_q.copy()
            self.omega = self._last_valid_omega.copy()
            self._recovery_count += 1
            return

        omega_mag = np.linalg.norm(self.omega)
        if omega_mag > self._omega_saturation * 10:
            self.omega = self.omega * (self._omega_saturation * 5 / omega_mag)

        if np.any(np.isnan(self.q)) or np.any(np.isnan(self.omega)) or \
           np.any(np.isinf(self.q)) or np.any(np.isinf(self.omega)):
            self._emergency_recovery()

    def _emergency_recovery(self):
        self.q = self._last_valid_q.copy()
        self.omega = np.clip(self._last_valid_omega.copy() * 0.5, -0.1, 0.1)
        self._recovery_count += 1

    def get_rotation_matrix(self) -> np.ndarray:
        w, x, y, z = self.q
        return np.array([
            [1 - 2 * (y ** 2 + z ** 2), 2 * (x * y - w * z), 2 * (x * z + w * y)],
            [2 * (x * y + w * z), 1 - 2 * (x ** 2 + z ** 2), 2 * (y * z - w * x)],
            [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x ** 2 + y ** 2)]
        ])

    def get_euler_angles(self) -> np.ndarray:
        w, x, y, z = self.q
        roll = np.arctan2(2 * (w * x + y * z), 1 - 2 * (x ** 2 + y ** 2))
        sinp = 2 * (w * y - z * x)
        pitch = np.arcsin(np.clip(sinp, -1, 1))
        yaw = np.arctan2(2 * (w * z + x * y), 1 - 2 * (y ** 2 + z ** 2))
        return np.array([np.degrees(roll), np.degrees(pitch), np.degrees(yaw)])

    def get_sail_normal_body(self) -> np.ndarray:
        R = self.get_rotation_matrix()
        return R @ np.array([0.0, 0.0, 1.0])

    @staticmethod
    def _quaternion_multiply(q1: np.ndarray, q2: np.ndarray) -> np.ndarray:
        w1, x1, y1, z1 = q1
        w2, x2, y2, z2 = q2
        return np.array([
            w1 * w2 - x1 * x2 - y1 * y2 - z1 * z2,
            w1 * x2 + x1 * w2 + y1 * z2 - z1 * y2,
            w1 * y2 - x1 * z2 + y1 * w2 + z1 * x2,
            w1 * z2 + x1 * y2 - y1 * x2 + z1 * w2
        ], dtype=float)

    @staticmethod
    def _axis_angle_to_quaternion(axis: np.ndarray, angle: float) -> np.ndarray:
        ha = angle / 2
        return np.array([np.cos(ha), *(axis * np.sin(ha))], dtype=float)
