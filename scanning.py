"""Perception uses the published map, nominal mounts and local laser returns."""
import numpy as np
import igl
from scipy.spatial.transform import Rotation
from trimesh.ray.ray_pyembree import RayMeshIntersector


class CalibrationError(ValueError):
    pass


def directions(pixels, shape):
    az, el = ((pixels + .5) / shape * [2*np.pi, np.deg2rad(150)]).T
    el -= np.deg2rad(60)
    return np.column_stack((np.cos(el)*np.cos(az), np.cos(el)*np.sin(az), np.sin(el)))


class Hangar:
    def __init__(self, mesh, fixtures=None):
        self.mesh = mesh
        self.map = RayMeshIntersector(mesh)
        self.surface = igl.AABB()
        self.surface.init(mesh.vertices, mesh.faces)
        self.fixtures = fixtures
        if fixtures is not None:
            self.hardware = igl.AABB()
            self.hardware.init(fixtures.vertices, fixtures.faces)

    def compare(self, local, rotation, origin):
        relative = local @ rotation.T
        hits, ids, faces = self.map.intersects_location(
            np.broadcast_to(origin, relative.shape).copy(), relative, multiple_hits=False)
        normals = self.mesh.face_normals[faces]
        residual = np.sum((relative[ids]+origin-hits)*normals, axis=1)
        return relative, ids, hits, normals, residual

    def calibrate(self, local, nominal):
        # Register the station to the same surveyed map as every other station.
        # Reject large residuals from foreground objects and mismatched edges.
        rotation = np.eye(3)
        origin = np.array(nominal, dtype=float)
        for gate in (.15, .06, .02, .01):
            relative, ids, _, normals, error = self.compare(local, rotation, origin)
            keep = abs(error) < gate
            jac = np.column_stack((np.cross(relative[ids], normals), normals))
            step, _, rank, _ = np.linalg.lstsq(jac[keep], -error[keep], rcond=None)
            if rank < 6:
                raise CalibrationError("Insufficient visible hangar geometry for calibration")
            rotation = Rotation.from_rotvec(step[:3]).as_matrix() @ rotation
            origin += step[3:]
        return rotation, origin

    def foreground(self, local, rotation, origin):
        relative, ids, hits, _, error = self.compare(local, rotation, origin)
        depth = np.linalg.norm(relative[ids], axis=1)
        ahead = np.linalg.norm(hits-origin, axis=1)-depth
        selected = (ahead > .015) & (abs(error) > .01)
        # Near silhouettes, pointing error can put a wall return in front of
        # the predicted background. Check distance to the entire known map.
        ids = ids[selected]
        points = relative[ids] + origin
        if not len(ids):
            return ids, points
        squared, _, _ = self.surface.squared_distance(
            self.mesh.vertices, self.mesh.faces, points)
        keep = squared > (.008 + .00028*depth[selected])**2
        if self.fixtures is not None:
            # Only the nominal installation drawing is available to perception.
            # All fixtures lie in narrow perimeter bands of the published map.
            near = (abs(points[:,0]) > 37) | (abs(points[:,1]) > 33)
            if near.any():
                d2, _, _ = self.hardware.squared_distance(
                    self.fixtures.vertices, self.fixtures.faces, points[near])
                keep[near] &= d2 > .08**2
        return ids[keep], points[keep]


def scan(measure, hangar, nominal, pitch_mm, emit, record_pose=None):
    # Simulate selected samples of a full physical sweep. Search the whole dome
    # on a sparse grid, then retain native-resolution samples in detected tiles.
    pitch = pitch_mm / 10000
    shape = np.ceil(np.deg2rad([360, 150])/pitch).astype(int)
    stride = round(.0048/pitch)
    pixels = np.indices((shape+stride-1)//stride).reshape(2,-1).T * stride
    local = measure(directions(pixels, shape))
    pose = hangar.calibrate(local, nominal)
    if record_pose is not None:
        transform = np.eye(4)
        transform[:3,:3], transform[:3,3] = pose
        record_pose(transform.tolist())
    ids, coarse = hangar.foreground(local, *pose)
    if not len(ids):
        return 0
    # Recover angular bins from measured directions, including across azimuth zero.
    v = local[ids]
    az = np.arctan2(v[:,1], v[:,0]) % (2*np.pi)
    el = np.arctan2(v[:,2], np.linalg.norm(v[:,:2], axis=1)) + np.deg2rad(60)
    bins = np.column_stack((az, el))/np.deg2rad([360,150])*shape
    centers = np.floor(bins/stride).astype(int)
    neighbors = np.indices((3,3)).reshape(2,-1).T-1
    tiles = (centers[:,None,:]+neighbors).reshape(-1,2)
    tiles[:,0] %= (shape[0]+stride-1)//stride
    tiles = np.unique(tiles, axis=0)
    emit(coarse)
    count = len(coarse)
    offsets = np.indices((stride,stride)).reshape(2,-1).T[1:]
    batch = max(1, 65536//len(offsets))
    for start in range(0,len(tiles),batch):
        pixels = (tiles[start:start+batch,None,:]*stride+offsets).reshape(-1,2)
        pixels = pixels[np.all((pixels >= 0) & (pixels < shape), axis=1)]
        _, points = hangar.foreground(measure(directions(pixels, shape)), *pose)
        emit(points)
        count += len(points)
    return count
