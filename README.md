# LiDAR Simulation and 3D Reconstruction

Reconstruct an object from noisy laser measurements, inspect where the scans overlap, and measure how much surface the scanners missed. This Python pipeline estimates each scanner’s position and orientation, separates the object from its surroundings, and fuses the returns into one XYZ point cloud.

![Oblique view of the 787-10 point cloud, with the wings, engines and fuselage colored by contributing scanner](docs/aircraft.png)

*Eight simulated LiDAR stations captured 35.6 million object points on this 787-10 model. The plot shows 650,000 of those points, colored by station.*

[Run a scan](#run-a-scan) · [See registration in action](#what-registration-corrects) · [Compare results](#benchmarks) · [Explore the pipeline](#how-it-works)

## Run a scan

```sh
git clone https://github.com/vishnurvt/lidar-reconstruction.git
cd lidar-reconstruction
docker build -t lidar-reconstruction .
docker run --rm -p 127.0.0.1:8766:8000 -v lidar-runs:/app/runs lidar-reconstruction
```

Open [localhost:8766](http://127.0.0.1:8766) and select **Start scan**. The default example is a flanged pipe. It took about 22 seconds to process on the test machine.

- **Inspect a blind spot.** Look down the pipe and toggle **Object** to compare the reference mesh with the measured cloud. The rim blocks sightlines into the bore.
- **Trace a measurement.** Select **Hangar overview** and press **Replay**. The colored lines connect each instrument to recent returns. Scrub the timeline or select a station to inspect its sweep.
- **Export the result.** Download the full binary PLY and the JSON run report. The browser draws up to 40,000 points per station. The PLY retains every registered point.

Try the rotated block for a small part, or the aircraft for a large scan. For **Upload STL**, use metres and position the object inside the [reference hangar](Hangar_model.stl). The 80 × 72 m floor is centered at the origin with Z pointing up. The simulator preserves the input coordinates.

## What registration corrects

Small mounting errors shift each station’s view of the same surface. The plot below looks down at a **45 cm block rotated 32°**. Both panels use the same returns from the sides of the block. Only the transforms that place those returns in world coordinates change.

![Top-down comparison of offset station measurements before registration and four aligned block edges after registration](docs/registration.png)

The left panel uses the mounting plan. On the right, each scanner estimates its six-degree-of-freedom pose from the hangar surfaces it can see. The block itself is unknown to the registration algorithm.

| Block scan · 8 stations | Nominal mounts | After registration |
| --- | ---: | ---: |
| Position RMSE | 21.08 mm | 0.50 mm |
| Orientation RMSE | 0.0948° | 0.0014° |

These are **scanner pose errors** in one seeded simulation. The [offline calibration check](tests/calibration.py) compares estimates with the simulated installation after the scan. The table below measures the separate question of how closely the reconstructed points follow the object.

## Benchmarks

| Object | Density | Registered points | Coverage ≤ 3 mm | Coverage ≤ 100 mm | Surface RMS | Sweep | Processing |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| [Rotated block](examples/block.stl) | High | 16,566 | 30.99% | 97.08% | 2.20 mm | 100 s | 22 s |
| [Flanged pipe](examples/pipe.stl) | High | 277,662 | 15.25% | 72.79% | 2.53 mm | 100 s | 22 s |
| [787-10](b787_10.stl) | Low | 2,226,650 | 2.13% | 97.53% | 1.92 mm | 25 s | 37 s |
| [787-10](b787_10.stl) | High | 35,596,188 | 24.83% | 99.12% | 1.93 mm | 100 s | 201 s |

**Density and accuracy answer different questions.** Increasing aircraft scan density produced about 16 times as many points and raised 3 mm coverage from 2.13% to 24.83%. The average spacing narrowed while the RMS error of the measured points stayed near 1.9 mm. More samples along visible surfaces still leave occluded areas unmeasured.

The [evaluator](tests/evaluate.py) samples 200,000 positions on each mesh in proportion to surface area. **Coverage** counts the fraction within the stated distance of a scan point. **Surface RMS** measures the reverse distance, from each scan point to its nearest mesh triangle. The 100 mm RMS cutoff excluded one point in the low-density aircraft run and none in the other runs.

**Sweep** is the simulated acquisition time with all eight scanners operating concurrently. **Processing** is one observed wall-clock run per configuration, with stations computed sequentially, excluding evaluation and downloads. Hardware and load affect these times. The high-density aircraft file is about 427 MB.

## How it works

The hangar serves two purposes. Its walls and roof give the scanners a common reference for registration. Once aligned, those same surfaces provide the expected background for detecting the object.

| Stage | Method |
| --- | --- |
| [Simulate measurements](simulator.py) | Trimesh and Embree trace each ray to its first intersection. A seeded model perturbs installation poses, beam directions and ranges, including a shared range bias per station. |
| [Estimate poses](scanning.py) | NumPy and SciPy solve four point-to-plane least-squares updates. Residual limits tighten from 150 to 10 mm to reject foreground and mismatched surfaces. A rank-deficient system skips the station. |
| [Isolate the object](scanning.py) | A sparse sweep identifies returns ahead of the expected background. The simulator samples those angular regions and their neighbors at native resolution. Distance queries against the known structure and mounts reject stray returns. |
| [Fuse and export](main.py) | Each station transforms its retained measurements into the same world frame. The writer streams batches directly to a binary XYZ PLY without filling gaps. |
| [Inspect the scan](preview.py) | A FastAPI background worker runs the same pipeline as the CLI. The Three.js viewer replays a bounded sample of the completed cloud using beam angles to reconstruct sweep timing. |

The simulator uses the object STL for ray intersections and [collision checks](collisions.py). The viewer uses it for comparison. **Reconstruction receives local measurements, a known map and nominal mounts.** It never receives object triangles, hit labels or true poses.

### Reference installation

The [layout](layout.py) places four Leica RTC360 scanners at 0.65 m for low sightlines and four at 13.6 m for overhead views. A separate [visibility study](tests/visibility.py) estimated that adding the upper stations increased visible aircraft area from 80.4% to 98.6% before measurement noise, mount occlusion and filtering.

The [sensor configuration](sensor.json) documents range, resolution and noise assumptions. The [hardware notes](BOM.pdf) cover mounting, power and estimated installation costs. The scanner exterior and optical center are approximations. Clearance checks use a conservative rotation envelope, and other scanners stay at their initial angles during ray tests.

The layout assumes a known environment and stationary objects. Small features can fall between search rays, and filtering can remove points close to walls or the floor. These benchmarks describe simulated geometry and sensor errors. Physical scanner performance has not been validated.

## Python CLI and verification

Use Python 3.12 in an activated virtual environment. Node.js is only needed for the browser viewer.

```sh
python -m pip install -r requirements.txt
python main.py examples/block.stl block.ply --density high
python -m tests.calibration block.json
python -m tests.evaluate examples/block.stl block.ply
python -m unittest discover -s tests
```

Select `low`, `medium` or `high` (default) and use a new output name for each run. The PLY stores little-endian float32 XYZ coordinates in metres. The JSON report records timing, station counts, registration matrices, display poses and conflicts. The evaluator memory-maps the cloud and processes batches of 500,000 points.

<details>
<summary>Run the viewer without Docker</summary>

```sh
npm ci
python -m uvicorn server:app --port 8766
```

The [server](server.py) processes one scan at a time. Use one worker and one replica. Save the run URL to return to a result. Uploads and results persist in `runs/` or the Docker volume until removed. Anyone with a run URL and access to the server can retrieve the files, so keep it on a trusted network.

</details>
