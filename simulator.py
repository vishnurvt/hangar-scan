"""Scene-side sensing. Only local measurements cross into reconstruction."""
import numpy as np
import trimesh
from scipy.spatial.transform import Rotation
from trimesh.ray.ray_pyembree import RayMeshIntersector


class Scene:
    def __init__(self, geometry):
        self.rays = RayMeshIntersector(trimesh.util.concatenate(geometry))

    def measure(self, pose, directions, limits, range_error, pointing_sigma, rng):
        """One batch of commanded unit directions. Distances in metres, angles in radians.

        pose maps physical sensor coordinates to world coordinates inside simulation.
        range_error maps true distances and the generator to signed measurement errors.
        """
        directions = np.array(directions, dtype=float, copy=True).reshape(-1, 3)
        directions /= np.linalg.norm(directions, axis=1, keepdims=True)
        actual = directions + rng.normal(0, pointing_sigma, directions.shape)
        actual /= np.linalg.norm(actual, axis=1, keepdims=True)
        origin = pose[:3, 3]
        hits, indices, _ = self.rays.intersects_location(
            np.broadcast_to(origin, actual.shape).copy(),
            actual @ pose[:3, :3].T, multiple_hits=False
        )
        if not len(indices):
            return np.empty((0, 3))
        # Apply range limits after occlusion. Even a too-close obstacle blocks the beam.
        distance = np.linalg.norm(hits - origin, axis=1)
        valid = (distance >= limits[0]) & (distance <= limits[1])
        distance = distance[valid]
        measured = distance + range_error(distance, rng)
        return directions[indices[valid]] * measured[:, None]


def physical_pose(nominal, config, rng):
    pose = np.eye(4)
    pose[:3, 3] = nominal + rng.normal(0, config["mount_sigma_m"], 3)
    tilt = rng.normal(0, np.deg2rad(config["mount_sigma_deg"]), 3)
    pose[:3, :3] = Rotation.from_rotvec(tilt).as_matrix()
    return pose


def install(scene, nominal, config, mode, rng, pose=None):
    """Expose only a local measurement function to the scan pipeline."""
    if pose is None:
        pose = physical_pose(nominal, config, rng)
    bias = rng.normal()
    angular = np.deg2rad(config["angular_arcsec"] / 3600)
    limits = config["min_m"], mode["max_m"]

    def error(d, generator):
        a, b = config["range_noise_mm_at_10_20m"]
        noise = a + (b-a)*(d-10)/10
        systematic = config["range_accuracy_mm"] + d*config["range_ppm"]/1000
        return .001*(bias*systematic + generator.normal(size=len(d))*noise)

    return lambda rays: scene.measure(pose, rays, limits, error, angular, rng)
