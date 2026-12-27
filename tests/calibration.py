"""Measure station pose errors after a simulated scan has finished."""
import argparse
import json
from pathlib import Path

import numpy as np
from scipy.spatial.transform import Rotation

from layout import stations


def errors(pose, truth):
    distance = np.linalg.norm(pose[:3, 3] - truth[:3, 3])
    relative = pose[:3, :3] @ truth[:3, :3].T
    return 1000 * distance, np.degrees(Rotation.from_matrix(relative).magnitude())


def evaluate(log):
    if log["status"] != "complete":
        raise ValueError("Expected a completed run report")
    mounts = {f"S{i}": xyz for i, xyz in enumerate(stations(), 1)}
    results = {}
    skipped = []
    for station in log["stations"]:
        name = station["name"]
        if "registration" not in station:
            skipped.append(name)
            continue
        nominal = np.eye(4)
        nominal[:3, 3] = mounts[name]
        # Only this offline comparison uses simulated poses as ground truth.
        truth = np.asarray(station["display_pose"])
        results[name] = [errors(nominal, truth),
                         errors(np.asarray(station["registration"]), truth)]
    if not results:
        raise ValueError("No registration estimates in this report")

    before, after = np.sqrt(np.mean(np.square(list(results.values())), axis=0))
    return {
        "stations": len(results),
        "skipped": skipped,
        "position_rmse_mm": {"nominal": before[0], "registered": after[0]},
        "rotation_rmse_deg": {"nominal": before[1], "registered": after[1]},
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("report", type=Path)
    args = parser.parse_args()
    print(json.dumps(evaluate(json.loads(args.report.read_text())), indent=2))
