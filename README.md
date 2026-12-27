# Hangar Scan

Hangar Scan simulates eight fixed laser scanners reconstructing an object inside an aircraft hangar. It uses the walls, floor and roof to estimate where each scanner is, then removes those surfaces to isolate the object. The result is a single 3D point cloud you can inspect in a browser or download as a binary PLY.

![Oblique view of a Boeing 787-10 point cloud with the wings, nacelles, tail and landing gear visible in different station colors](docs/aircraft.png)

*Boeing 787-10 reconstruction. Each color identifies a scanner. The plot shows 650,000 of the 35.6 million simulated returns retained in the full scan.*

## Run a scan

Start with the included [787-10 model](b787_10.stl). For your own STL, position the object in metres inside the [hangar](Hangar_model.stl). The floor spans 80 × 72 m, with its center at the origin and Z pointing up. The simulator preserves the coordinates in the file.

```sh
git clone https://github.com/vishnurvt/hangar-scan.git
cd hangar-scan
```

### Browser with Docker

```sh
docker build -t hangar-scan .
docker run --rm -p 127.0.0.1:8766:8000 -v hangar-runs:/app/runs hangar-scan
```

Open [localhost:8766](http://127.0.0.1:8766), select `b787_10.stl` and click **Start scan**. The browser uses high density. Allow a few minutes for processing and about 427 MB for the aircraft PLY. Save the run URL to return to the results. The Docker volume keeps uploads and results across restarts.

Once the scan finishes, select **Jump to end** and turn off **Object** to see what the scanners measured. Drag the timeline back to watch the cloud build up. Select a station to inspect the rotating head and its scan plane.

### Python command line

With a Python 3.12 virtual environment active, try a smaller scan first.

```sh
python -m pip install -r requirements.txt
python main.py b787_10.stl aircraft.ply --density low
```

- `aircraft.ply` contains the registered XYZ coordinates in metres as little-endian 32-bit floats.
- `aircraft.json` records per-station counts, pose estimates, clearance conflicts, simulated sweep duration and elapsed processing time.

Choose a fresh output name for each run. Density options are `low`, `medium` and `high` (default).

To run the browser interface without Docker, install Node.js and run these commands in the same environment.

```sh
npm ci
python -m uvicorn server:app --port 8766
```

The [FastAPI server](server.py) processes one scan at a time and saves each run under `runs/`. Use one worker and one replica. Anyone with a run URL can retrieve the input and outputs, so keep the service on a trusted network.

## How it works

Four simulated Leica RTC360 scanners sit 0.65 m above the floor to see under overhangs. Four more sit at 13.6 m, just above the upper catwalk rails. All eight sweep concurrently in simulated time. The Python process handles the stations in sequence.

1. **Simulate the returns.** [The simulator](simulator.py) perturbs each mount position and orientation, then traces rays against the object, hangar and equipment. Only the first surface along each ray can produce a measurement. The [sensor model](sensor.json) includes angular error, a range bias per station and distance-dependent noise.
2. **Estimate station poses.** [The registration code](scanning.py) starts from nominal mount positions and aligns sparse measurements to the known hangar. Four point-to-plane least-squares updates narrow the rejection threshold from 150 mm to 10 mm. This keeps foreground returns from pulling the alignment toward the object.
3. **Find the object.** Returns closer than the expected hangar surface identify parts of the sweep worth sampling at full resolution. The simulator also samples neighboring directions to catch edges. Skipping empty regions saves computation while preserving the modeled sweep duration.
4. **Merge the scans.** Each station filters out returns near the hangar and mounts. [The pipeline](main.py) streams the remaining points into one file in hangar coordinates. Registration uses the estimated poses. The object mesh and true scanner poses stay on the simulation and display side.
5. **Replay the sweep.** [The preview](preview.py) samples up to 40,000 points per station from the completed PLY and estimates acquisition time from each beam angle. The [Three.js viewer](web/viewer.js) shows this smaller sample alongside the full registered count.

## Aircraft benchmark

Both runs used the same 787-10 model and station layout. Sweep time describes the simulated instruments. Processing time depends on the host machine and excludes offline evaluation.

| Density | Sweep | Processing | Points | Coverage at 3 mm | Coverage at 100 mm | RMS error |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Low | 25 s | 37 s | 2,226,650 | 2.13% | 97.53% | 1.92 mm |
| High | 100 s | 222 s | 35,596,188 | 24.83% | 99.12% | 1.93 mm |

**Why does coverage change so much while RMS stays almost constant?** A point can land very close to the aircraft skin and still be several centimeters from the next point. Higher density closes those gaps. It has little effect on the range noise of individual returns.

The [offline evaluator](tests/evaluate.py) measures coverage by sampling 200,000 positions on the reference mesh in proportion to surface area and finding the nearest scan point. RMS measures the reverse distance, from each scan point to the closest triangle. The evaluator excludes distances over 100 mm from RMS. It excluded one point in the low-density run and none in the high-density run.

```sh
python -m unittest discover -s tests
python tests/evaluate.py b787_10.stl aircraft.ply
```

## Limits of the model

- Fixed stations cannot see around every obstruction. The sparse search can miss small features, and the background filter can remove points close to walls or the floor. The pipeline leaves gaps unfilled.
- The [scanner geometry](hardware.py) approximates the housing and optical center from product dimensions and photos. Other scanner heads stay at their initial orientations during ray tests.
- [Clearance checks](collisions.py) use the full rotation envelope and can flag potential contact even if the head would clear an obstacle at a particular angle. A blocked station or one without enough visible hangar geometry for calibration contributes no points.

See the [hardware cost estimate and engineering notes](BOM.pdf) for the proposed mounts, power supplies and layout tradeoffs. The results above are from simulation.
