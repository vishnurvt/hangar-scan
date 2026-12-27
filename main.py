"""Reconstruct a positioned STL with eight simulated LiDAR stations."""
import argparse
import json
from pathlib import Path
from time import perf_counter
import numpy as np
import trimesh
from layout import stations
from scanning import Hangar, scan, CalibrationError
from simulator import Scene, install, physical_pose
from hardware import head, bracket, swept
from collisions import installation_contacts

ROOT = Path(__file__).resolve().parent


def run(obj, output, density="high"):
    start = perf_counter()
    config = json.loads((ROOT/"sensor.json").read_text())
    mode = config["modes"][density]
    mesh = trimesh.load_mesh(ROOT/"Hangar_model.stl")
    target = trimesh.load_mesh(obj)
    output = Path(output)
    report = output.with_suffix(".json")
    if output.exists() or report.exists():
        raise FileExistsError("Choose a new output filename")
    locations = list(stations())[:8]
    model = head()
    mounts, bodies, clearance, drawings, instruments = {}, {}, {}, [], []
    for index, nominal in enumerate(locations, 1):
        rng = np.random.default_rng(index)
        pose = physical_pose(nominal, config, rng)
        name = f"S{index}"
        mounts[name+" mount"] = bracket(pose[:3,3])
        bodies[name] = model.copy().apply_transform(pose)
        clearance[name+" scanner"] = swept(pose)
        drawings.extend([bracket(nominal), model.copy().apply_translation(nominal)])
        instruments.append((name,nominal,pose,rng))
    events = installation_contacts({**mounts,**clearance},mesh,target,set(bodies))
    log = dict(product=config["product"], density=density, seconds=mode["seconds"],
               collisions=events, stations=[], status="running")
    report.write_text(json.dumps(log,indent=2))
    hangar = Hangar(mesh,trimesh.util.concatenate(drawings))
    total = 0
    header = ("ply\nformat binary_little_endian 1.0\nelement vertex %12d\n"
              "property float x\nproperty float y\nproperty float z\nend_header\n")
    with Path(output).open("xb") as stream:
        stream.write((header % 0).encode())
        def emit(points):
            stream.write(points.astype("<f4").tobytes())

        for name, nominal, pose, rng in instruments:
            # The emitting head's own aperture is represented by its angular limits.
            # Other heads occlude rays at their initial orientation.
            scene = Scene([mesh,target,*mounts.values(),
                           *(body for key,body in bodies.items() if key != name)])
            measure = install(scene, nominal, config, mode, rng, pose)
            # A blocked installation cannot turn. The simulator withholds that
            # station's data. No collision geometry enters registration.
            stopped = any(any(part.startswith(name+" ") for part in event["parts"])
                          for event in events)
            reason = "Installation conflict" if stopped else None
            n = 0
            registration = {}
            if not stopped:
                try:
                    n = scan(measure, hangar, nominal, mode["pitch_mm_at_10m"], emit,
                             lambda matrix: registration.update(registration=matrix))
                except CalibrationError as exc:
                    reason = str(exc)
            total += n
            log["stations"].append(dict(name=name,points=n,stopped=stopped,
                                        reason=reason,display_pose=pose.tolist(),**registration))
            report.write_text(json.dumps(log,indent=2))
            print(f"{name}: {n:,} points ({perf_counter()-start:.1f}s elapsed)", flush=True)
        stream.seek(0)
        stream.write((header % total).encode())
    log.update(status="complete",points=total,wall_seconds=round(perf_counter()-start,2))
    report.write_text(json.dumps(log,indent=2))
    print(f"{total:,} points. Parallel sweep duration {mode['seconds']} s.")
    return log


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("object")
    parser.add_argument("output")
    parser.add_argument("--density", choices=["low","medium","high"], default="high")
    args = parser.parse_args()
    run(args.object, args.output, args.density)
