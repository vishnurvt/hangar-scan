import json
import unittest
import numpy as np
import trimesh
from main import ROOT
from layout import stations
from scanning import Hangar, scan
from simulator import Scene, install


class RegistrationTest(unittest.TestCase):
    def test_off_center_part(self):
        config = json.loads((ROOT / "sensor.json").read_text())
        mode = config["modes"]["low"]
        mesh = trimesh.load_mesh(ROOT / "Hangar_model.stl")
        part = trimesh.creation.box([.45, .30, .40])
        part.apply_transform(trimesh.transformations.rotation_matrix(.6, [0,0,1]))
        part.apply_translation([-20, 5, .2])
        nominal = next(stations())
        measure = install(Scene([mesh, part]), nominal, config, mode,
                          np.random.default_rng(5))
        batches = []
        scan(measure, Hangar(mesh), nominal, mode["pitch_mm_at_10m"], batches.append)
        points = np.vstack(batches)
        self.assertGreater(len(points), 30)
        self.assertTrue(np.all(np.linalg.norm(points-part.centroid, axis=1) < .4))
