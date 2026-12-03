"""Offline design study only. Never imported by acquisition or reconstruction.

Estimate visible surface area and return volume before noise, calibration,
mount occlusion or filtering. No reconstruction points are generated here.
"""
import sys
import numpy as np
import trimesh
from trimesh.ray.ray_pyembree import RayMeshIntersector
from layout import stations


def study(path):
    obj = trimesh.load_mesh(path)
    scene = RayMeshIntersector(trimesh.util.concatenate(
        [trimesh.load_mesh("Hangar_model.stl"), obj]))
    p, faces = trimesh.sample.sample_surface(obj, 30000, seed=42)
    seen = np.zeros(len(p), bool)
    density = np.zeros(len(p))
    print("stations   visible %    estimated fine returns    XYZ MB", flush=True)
    for i, origin in enumerate(stations(), 1):
        delta = p - origin
        distance = np.linalg.norm(delta, axis=1)
        direction = delta / distance[:, None]
        # Upright scanner, 30 degree blind cone around nadir.
        valid = ((distance >= .5) & (distance <= 65) &
                 (direction[:, 2] >= -np.cos(np.pi/6)))
        hits, ids, _ = scene.intersects_location(
            np.broadcast_to(origin, p.shape).copy(), direction, multiple_hits=False)
        ids = ids[valid[ids] & (np.linalg.norm(hits-p[ids], axis=1) < .001)]
        seen[ids] = True
        # Projected surface area per angular grid cell at 0.3 mrad pitch.
        incidence = abs(np.sum(obj.face_normals[faces[ids]]*direction[ids], axis=1))
        cos_elevation = np.linalg.norm(direction[ids, :2], axis=1)
        density[ids] += incidence / ((.0003*distance[ids])**2*cos_elevation)
        if i % 4 == 0:
            count = density.mean()*obj.area
            print(f"{i:8} {100*seen.mean():11.2f} {count:25,.0f} {12*count/1e6:9.1f}", flush=True)


if __name__ == "__main__":
    study(sys.argv[1])
