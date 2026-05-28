import numpy as np


class SRPModel:
    SOLAR_CONSTANT = 1361.0
    SPEED_OF_LIGHT = 2.998e8

    def __init__(self, sail_area: float, reflectivity: float, mass: float):
        self.area = sail_area
        self.reflectivity = reflectivity
        self.mass = mass
        self.pressure_nominal = self.SOLAR_CONSTANT / self.SPEED_OF_LIGHT

    def compute_srp_force(self, sun_dir: np.ndarray, sail_normal: np.ndarray) -> np.ndarray:
        cos_theta = np.dot(sun_dir, sail_normal)
        cos_theta = np.clip(cos_theta, 0.0, 1.0)

        rho = self.reflectivity
        f_specular = 2 * rho * cos_theta ** 2
        f_diffuse = (1 - rho) * cos_theta
        f_total_magnitude = self.pressure_nominal * self.area * (f_specular + f_diffuse)

        specular_dir = 2 * cos_theta * sail_normal - sun_dir
        specular_dir_norm = np.linalg.norm(specular_dir)
        if specular_dir_norm > 1e-15:
            specular_dir = specular_dir / specular_dir_norm

        diffuse_dir = sail_normal.copy()
        force_dir = rho * specular_dir + (1 - rho) * diffuse_dir
        force_dir_norm = np.linalg.norm(force_dir)
        if force_dir_norm > 1e-15:
            force_dir = force_dir / force_dir_norm

        return f_total_magnitude * force_dir * cos_theta

    def compute_srp_torque(self, srp_force: np.ndarray,
                           cop_offset: np.ndarray) -> np.ndarray:
        return np.cross(cop_offset, srp_force)

    def compute_center_of_pressure_offset(self, deformation: np.ndarray,
                                          sail_nodes: np.ndarray) -> np.ndarray:
        if deformation is None or len(deformation) == 0:
            return np.array([0.0, 0.0, 0.0])

        displaced = sail_nodes + deformation
        cop = np.mean(displaced, axis=0)
        com = np.mean(sail_nodes, axis=0)
        return cop - com

    def compute_shadow_factor(self, position: np.ndarray,
                              sun_dir: np.ndarray,
                              transition_width: float = 500.0) -> tuple:
        proj = np.dot(position, sun_dir)

        if proj > 0:
            return 1.0, 1.0

        perp_dist = np.linalg.norm(position - proj * sun_dir)
        shadow_radius = self._earth_shadow_radius(position, sun_dir)

        dist_from_edge = perp_dist - shadow_radius

        smooth_shadow = 1.0 / (1.0 + np.exp(-dist_from_edge / transition_width))

        penumbra_radius_outer = shadow_radius + transition_width
        penumbra_radius_inner = shadow_radius - transition_width

        if perp_dist > penumbra_radius_outer:
            penumbra_factor = 1.0
        elif perp_dist < penumbra_radius_inner:
            penumbra_factor = 0.0
        else:
            t = (perp_dist - penumbra_radius_inner) / (2 * transition_width)
            penumbra_factor = 0.5 + 0.5 * np.sin(np.pi * (t - 0.5))

        final_factor = np.clip(smooth_shadow * penumbra_factor, 0.0, 1.0)
        final_factor = float(final_factor)

        is_near_transition = abs(dist_from_edge) < transition_width * 2.5

        return final_factor, is_near_transition

    def shadow_gradient_magnitude(self, position: np.ndarray,
                                   sun_dir: np.ndarray,
                                   velocity: np.ndarray,
                                   transition_width: float = 500.0) -> float:
        perp_pos = position - np.dot(position, sun_dir) * sun_dir
        perp_vel = velocity - np.dot(velocity, sun_dir) * sun_dir
        perp_speed = np.linalg.norm(perp_vel)

        gradient = 1.0 / transition_width
        return gradient * perp_speed

    def compute_node_flux_density(self,
                                  sun_dir: np.ndarray,
                                  sail_nodes: np.ndarray,
                                  deformation: np.ndarray,
                                  attitude_quaternion: np.ndarray,
                                  shadow_factor: float,
                                  n_divisions: int) -> np.ndarray:
        n_nodes = sail_nodes.shape[0]
        flux = np.zeros(n_nodes)

        if shadow_factor < 1e-6:
            return flux

        q = attitude_quaternion / (np.linalg.norm(attitude_quaternion) + 1e-15)
        R = self._quaternion_to_rotation(q)
        sun_local = R.T @ sun_dir
        sun_local_norm = np.linalg.norm(sun_local)
        if sun_local_norm > 1e-15:
            sun_local = sun_local / sun_local_norm

        nominal_flux = self.SOLAR_CONSTANT

        displaced = sail_nodes + deformation

        grid_size = n_divisions + 1
        node_normals = np.zeros((n_nodes, 3))

        for i in range(grid_size):
            for j in range(grid_size):
                idx = i * grid_size + j

                i_prev = max(i - 1, 0)
                i_next = min(i + 1, n_divisions)
                j_prev = max(j - 1, 0)
                j_next = min(j + 1, n_divisions)

                idx_ip = i_prev * grid_size + j
                idx_in = i_next * grid_size + j
                idx_jp = i * grid_size + j_prev
                idx_jn = i * grid_size + j_next

                dx = displaced[idx_in] - displaced[idx_ip]
                dy = displaced[idx_jn] - displaced[idx_jp]

                normal = np.cross(dx, dy)
                n_len = np.linalg.norm(normal)
                if n_len > 1e-15:
                    normal = normal / n_len
                else:
                    normal = np.array([0.0, 0.0, 1.0])

                node_normals[idx] = normal

        for idx in range(n_nodes):
            normal = node_normals[idx]
            cos_incidence = np.dot(sun_local, normal)

            if cos_incidence > 0:
                cos_incidence = 0.0

            abs_cos = abs(cos_incidence)

            rho = self.reflectivity
            absorbed_flux = nominal_flux * abs_cos * (1 - rho)
            total_flux = nominal_flux * abs_cos

            flux[idx] = total_flux * shadow_factor

        center = np.mean(sail_nodes, axis=0)
        for idx in range(n_nodes):
            node_pos = displaced[idx] - center
            radial_dist = np.sqrt(node_pos[0] ** 2 + node_pos[1] ** 2)
            max_radial = np.max(np.abs(sail_nodes[:, :2] - center[:2]))
            if max_radial > 1e-10:
                edge_factor = 1.0 - 0.15 * (radial_dist / max_radial) ** 2
                flux[idx] *= edge_factor

        return flux

    def _quaternion_to_rotation(self, q: np.ndarray) -> np.ndarray:
        w, x, y, z = q
        return np.array([
            [1 - 2 * (y ** 2 + z ** 2), 2 * (x * y - w * z), 2 * (x * z + w * y)],
            [2 * (x * y + w * z), 1 - 2 * (x ** 2 + z ** 2), 2 * (y * z - w * x)],
            [2 * (x * z - w * y), 2 * (y * z + w * x), 1 - 2 * (x ** 2 + y ** 2)]
        ])

    def _earth_shadow_radius(self, position: np.ndarray,
                             sun_dir: np.ndarray) -> float:
        r = np.linalg.norm(position)
        if r < 6371.0:
            return 6371.0
        sun_distance = 1.496e8
        penumbra_angle = np.arctan((6371.0 + 80.0) / sun_distance)
        return r * np.tan(penumbra_angle) + 6371.0
