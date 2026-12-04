# Hangar Scan Challenge

The same Python pipeline serves the browser and command line. Each run produces a binary PLY and a JSON report with station counts, timings and installation conflicts.

See the [hardware budget and system write-up](BOM.pdf) and [scanner specifications](sensor.json).

## Run locally

Use Python 3.12 in a virtual environment. From this directory, run the following commands with the environment active.

```sh
python -m pip install -r requirements.txt
python main.py b787_10.stl result.ply --density high
```

For the browser interface install Node.js and run the following from the same directory.

```sh
npm ci
python -m uvicorn server:app --port 8766
```

Open http://127.0.0.1:8766, upload an STL and keep the resulting run URL. Processing continues in the background. Download the PLY and report after completion. Select a station for a close-up, drag the timeline to pause and inspect the sweep, or jump to the end. Hide Object to see the reconstruction. Hide Hangar, Scanners and Scan planes to isolate the cloud.

The browser preview samples up to 40,000 actual PLY points per station. Colors identify stations. The registered count includes all retained measurements. The preview count includes only displayed samples. Cyan fans show the active vertical plane at a shortened radius. Colored lines connect stations to recent measurements. Mounts are stationary.

Replay timing is modeled in 1,000 equal intervals of a simultaneous half-turn. The preview uses the estimated registration transform to recover each point's local beam angle. Older runs use nominal mount coordinates and display a timing notice. The preview reads the completed PLY and report independently of reconstruction. It never changes the downloaded cloud.

For container hosting, build the included Dockerfile on Linux x86-64. The server reads PORT (default 8000). Use one process and one replica. Runs queue serially and stay in the runs directory. Provision storage for uploads and outputs, avoid redeploying during judging, and keep the service available for at least 120 hours after submission. Files on ephemeral storage can disappear on restart. Treat each run URL as private to its recipients.

Replace the input with an object STL already positioned in the hangar world frame (metres, Z up). Choose a new output filename for each run. For a smaller smoke test use `--density low`. All stations use the same setting for every object in a given configuration. The output is a binary XYZ PLY in metres.

## How the scan works

Eight fixed Leica RTC360 stations cover the four walls at two heights. Low stations look under overhangs and upper stations look down from the catwalk level. The proposed installation uses the external AC adapter. The scanner settings, uncertainty assumptions and references are in [sensor.json](sensor.json).

1. The simulator places each instrument with a repeatable random installation error. It casts rays against the hangar and object together, keeping only the first return. It models angular uncertainty, station range bias and random range noise.
2. The scanner observes a sparse subset of its full dome grid. Starting from nominal mount coordinates, it estimates pose by aligning measured background returns to the known hangar. Four point-to-plane least squares iterations tighten the rejection threshold to exclude foreground and mismatched surfaces.
3. Returns significantly ahead of the expected background identify angular regions to retain at native resolution. The simulator skips unused samples to save computation. It charges the full physical sweep time. The same sweep supplies discovery and detail samples.
4. The pipeline rejects points close to the known structure and transforms the remaining local returns into the shared hangar frame. Registration to this common map allows direct merging. The writer streams the points without synthesizing additional samples.

Only the physical scene receives the object mesh during acquisition. The perception code in [scanning.py](scanning.py) receives local returns and uses the published map and nominal installation layout. It never receives simulator poses or object labels.

The sparse search can miss small isolated features. Background rejection can remove object points close to the floor or walls. Occluded surfaces remain unmeasured. Parallel sweep time excludes computation and transfer.

The exterior model in hardware.py follows the Leica datasheet dimensions and product photograph. Detail proportions and optical centre are approximations. Mounts and other scanners occlude measurements. Other heads are held at their starting orientation for ray tests. Replay poses come from the simulator and are isolated from reconstruction. A conservative full rotation envelope checks clearance before scanning, so potential contacts can be overreported. The floor and deck attachment faces and each head's own rigid mounting interface are intentional. Conflicts are recorded at time zero and stop affected stations. A station that cannot estimate its pose contributes no points.

## Development checks

The mounted Boeing high-density run used eight simultaneous stations. Wall time excludes offline evaluation.

| Density | Sweep | Wall time | Points | Within 3 mm | Within 100 mm | RMS |
|---|---:|---:|---:|---:|---:|---:|
| High (default) | 100 s | 222 s | 35,596,188 | 24.83% | 99.12% | 1.93 mm |

No points exceeded the 100 mm exclusion threshold. High density produces about 427 MB of binary XYZ output on this object. Coverage depends on point spacing as well as range accuracy. These measurements apply only to the supplied development aircraft.

```sh
python -m unittest discover -s tests
python tests/evaluate.py b787_10.stl result.ply
```

The evaluator alone compares the finished cloud against a known test mesh. It samples 200,000 surface positions by area and reports coverage within 3 mm and 100 mm. RMS uses the reverse distance from each output point to its nearest triangle, excluding errors over 100 mm. The separate visibility study in tests estimates unobstructed area before sensor errors. Neither study feeds acquisition.
