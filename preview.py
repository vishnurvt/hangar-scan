"""Build a bounded replay from the finished XYZ file, without opening either STL."""
import tempfile
from pathlib import Path

import numpy as np
from layout import stations

BINS = 1000
LIMIT = 40000  # per station


def build(folder, log):
    # Station blocks in the PLY follow processing order. Reconstruct simultaneous
    # sweep time from the local beam direction, modulo the two sides of the fan.
    counts = np.zeros(BINS, dtype="<u4")
    samples = []
    rng = np.random.default_rng(42)
    nominal = list(stations())
    with (folder/"scan.ply").open("rb") as stream:
        while (line := stream.readline()).strip() != b"end_header":
            if not line or stream.tell() > 4096:
                raise ValueError("Unexpected scan header")
        for i, station in enumerate(log["stations"]):
            n = station["points"]
            if not n:
                continue
            pose = np.eye(4)
            pose[:3,3] = nominal[i]  # older reports lack registration estimates
            pose = np.asarray(station.get("registration", pose))
            selected = np.sort(rng.choice(n, min(n,LIMIT), replace=False))
            for start in range(0,n,200000):
                size = min(200000,n-start)
                xyz = np.fromfile(stream, dtype="<f4", count=3*size).reshape(size,3)
                local = (xyz-pose[:3,3]) @ pose[:3,:3]
                angle = np.arctan2(local[:,0], -local[:,1]) % np.pi
                bins = np.minimum(((angle/np.pi)*BINS).astype(int), BINS-1)
                counts += np.bincount(bins,minlength=BINS).astype("<u4")
                idx = selected[(selected>=start)&(selected<start+size)]-start
                samples.append(np.column_stack((xyz[idx],np.full(len(idx),i),bins[idx])))
    points = np.vstack(samples) if samples else np.empty((0,5))
    # Binary layout: 1000 uint32 counts followed by float32 XYZ, station, bin.
    with tempfile.NamedTemporaryFile(dir=folder,delete=False) as out:
        counts.tofile(out)
        points[np.argsort(points[:,4])].astype("<f4").tofile(out)
    Path(out.name).replace(folder/"preview.bin")
