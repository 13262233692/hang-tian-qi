import numpy as np
from scipy import sparse
from scipy.sparse.linalg import spsolve


class SailDeformation:
    def __init__(self, side_length: float, n_divisions: int,
                 thickness: float, elastic_modulus: float,
                 poisson_ratio: float, pretension: float,
                 density: float = 1420.0):
        self.side = side_length
        self.n = n_divisions
        self.thickness = thickness
        self.E = elastic_modulus
        self.nu_p = poisson_ratio
        self.T0 = pretension
        self.density = density
        self.dx = side_length / n_divisions
        self.n_nodes = (n_divisions + 1) ** 2
        self.nodes = self._generate_nodes()
        self.h = thickness

    def _generate_nodes(self) -> np.ndarray:
        x = np.linspace(-self.side / 2, self.side / 2, self.n + 1)
        y = np.linspace(-self.side / 2, self.side / 2, self.n + 1)
        xx, yy = np.meshgrid(x, y)
        nodes = np.zeros((self.n_nodes, 3))
        nodes[:, 0] = xx.flatten()
        nodes[:, 1] = yy.flatten()
        return nodes

    def _node_index(self, i: int, j: int) -> int:
        return i * (self.n + 1) + j

    def compute_nonlinear_deformation(self, pressure: np.ndarray,
                                      sail_normal: np.ndarray,
                                      attitude_quaternion: np.ndarray) -> np.ndarray:
        pressure_magnitude = np.linalg.norm(pressure)
        if pressure_magnitude < 1e-15:
            return np.zeros((self.n_nodes, 3))

        q = attitude_quaternion / (np.linalg.norm(attitude_quaternion) + 1e-15)
        R = self._quaternion_to_rotation(q)

        pressure_local = R.T @ pressure
        qz = abs(pressure_local[2]) / (pressure_magnitude + 1e-15)

        effective_pressure = pressure_magnitude * qz

        deformation = self._solve_membrane_deformation(effective_pressure)

        if deformation is not None and len(deformation) > 0:
            nonlinear_factor = self._nonlinear_correction(deformation)
            deformation *= nonlinear_factor

        world_deformation = np.zeros((self.n_nodes, 3))
        if deformation is not None:
            for i in range(self.n_nodes):
                local_disp = np.array([0.0, 0.0, deformation[i]])
                world_deformation[i] = R @ local_disp

        return world_deformation

    def _solve_membrane_deformation(self, pressure: float) -> np.ndarray:
        n_free = 0
        free_map = {}
        for i in range(self.n + 1):
            for j in range(self.n + 1):
                is_edge = (i == 0 or i == self.n or j == 0 or j == self.n)
                if not is_edge:
                    free_map[(i, j)] = n_free
                    n_free += 1

        if n_free == 0:
            return np.zeros(self.n_nodes)

        D = self.E * self.h ** 3 / (12 * (1 - self.nu_p ** 2))
        T = self.T0 * self.h
        dx = self.dx
        q = pressure

        rows, cols, vals = [], [], []
        rhs = np.zeros(n_free)
        q_scaled = q * dx ** 4 / D

        T_factor = T * dx ** 2 / D

        for (i, j), idx in free_map.items():
            diag = 20.0 + 8.0 * T_factor
            rhs[idx] = q_scaled

            neighbors = [
                (i - 1, j, -8.0),
                (i + 1, j, -8.0),
                (i, j - 1, -8.0),
                (i, j + 1, -8.0),
                (i - 1, j - 1, 2.0),
                (i - 1, j + 1, 2.0),
                (i + 1, j - 1, 2.0),
                (i + 1, j + 1, 2.0),
                (i - 2, j, 1.0),
                (i + 2, j, 1.0),
                (i, j - 2, 1.0),
                (i, j + 2, 1.0),
            ]

            for ni, nj, coeff in neighbors:
                if (ni, nj) in free_map:
                    rows.append(idx)
                    cols.append(free_map[(ni, nj)])
                    if abs(coeff) > 2.0:
                        vals.append(coeff)
                    else:
                        vals.append(coeff - T_factor * 0.5)
                else:
                    diag -= coeff
                    if abs(coeff) <= 2.0:
                        diag += T_factor * 0.5

            rows.append(idx)
            cols.append(idx)
            vals.append(diag)

        A = sparse.csr_matrix((vals, (rows, cols)), shape=(n_free, n_free))

        try:
            w = spsolve(A, rhs)
        except Exception:
            w = np.zeros(n_free)

        result = np.zeros(self.n_nodes)
        for (i, j), idx in free_map.items():
            node_idx = self._node_index(i, j)
            result[node_idx] = w[idx]

        return result

    def _nonlinear_correction(self, deformation: np.ndarray) -> float:
        max_def = np.max(np.abs(deformation))
        if max_def < 1e-10:
            return 1.0

        ratio = max_def / self.thickness
        if ratio > 10:
            return 1.0 / (1.0 + 0.3 * ratio ** 2)
        elif ratio > 1:
            return 1.0 / (1.0 + 0.05 * ratio ** 2)
        return 1.0

    def _quaternion_to_rotation(self, q: np.ndarray) -> np.ndarray:
        w, x, y, z = q
        return np.array([
            [1 - 2 * (y ** 2 + z ** 2), 2 * (x * y - w * z), 2 * (x * z + w * y)],
            [2 * (x * y + w * z), 1 - 2 * (x ** 2 + z ** 2), 2 * (y * z - w * x)],
            [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x ** 2 + y ** 2)]
        ])

    def get_mesh_data(self) -> dict:
        return {
            "nodes": self.nodes.tolist(),
            "n_divisions": self.n,
            "side_length": self.side
        }
