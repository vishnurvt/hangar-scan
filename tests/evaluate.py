"""Offline only. Compare a finished world-frame PLY to the development STL."""
import argparse
import json

import numpy as np
from scipy.spatial import cKDTree
import trimesh
import igl


def score(mesh, points, samples=200000):
    if not len(points):
        raise ValueError("Expected a nonempty cloud of finite XYZ measurements")
    # Surface to cloud measures coverage. Keep all samples in the denominator.
    surface, _ = trimesh.sample.sample_surface(mesh, samples, seed=42)
    distances = np.full(samples, np.inf)

    # Reverse direction for accuracy. Use exact triangle distance, even on large faces.
    tree = igl.AABB()
    tree.init(mesh.vertices, mesh.faces)
    count = 0
    total = 0.0
    for start in range(0, len(points), 500000):
        batch = np.asarray(points[start:start+500000], dtype=float)
        if not np.isfinite(batch).all():
            raise ValueError("Nonfinite point in cloud")
        nearest = cKDTree(batch).query(surface, distance_upper_bound=.100001)[0]
        np.minimum(distances, nearest, out=distances)
        squared, _, _ = tree.squared_distance(mesh.vertices, mesh.faces, batch)
        accepted = squared[squared <= .1**2]
        count += len(accepted)
        total += float(accepted.sum())
    return dict(samples=samples, points=len(points), excluded=len(points)-count,
                coverage_3mm_pct=100*float(np.mean(distances <= .003)),
                coverage_100mm_pct=100*float(np.mean(distances <= .1)),
                rms_mm=1000*(total/count)**.5 if count else None)


def read_points(path):
    # Memory-map our packed XYZ output. Other layouts (e.g. the sample with
    # sensor tags) use the general PLY loader.
    with open(path, "rb") as stream:
        lines = [stream.readline().strip() for _ in range(7)]
        if (lines[:2] == [b"ply", b"format binary_little_endian 1.0"]
                and lines[2].startswith(b"element vertex ")
                and lines[3:] == [b"property float x", b"property float y",
                                  b"property float z", b"end_header"]):
            return np.memmap(path, dtype="<f4", mode="r", offset=stream.tell(),
                             shape=(int(lines[2].split()[-1]), 3))
    return trimesh.load(path).vertices


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("truth_stl")
    parser.add_argument("result_ply")
    args = parser.parse_args()
    print(json.dumps(score(trimesh.load_mesh(args.truth_stl),
                           read_points(args.result_ply)), indent=2))
