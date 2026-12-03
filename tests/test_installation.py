import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import numpy as np
import trimesh

from hardware import head
from main import run


class InstallationTest(unittest.TestCase):
    def test_envelope(self):
        np.testing.assert_allclose(head().extents, [.240, .120, .230])

    def test_blocked_station_does_not_abort_remaining_scan(self):
        with tempfile.TemporaryDirectory() as tmp:
            obj = Path(tmp)/"part.stl"
            out = Path(tmp)/"result.ply"
            trimesh.creation.box([.6,.6,1]).apply_translation([-39.5,0,.5]).export(obj)
            with patch("main.stations", return_value=[(-39.5,0,.65),(0,-35.5,.65)]):
                log = run(obj,out,"low")
            self.assertTrue(log["stations"][0]["stopped"])
            self.assertFalse(log["stations"][1]["stopped"])
            self.assertEqual({tuple(e["parts"]) for e in log["collisions"]},
                             {("S1 mount","object"), ("S1 scanner","object")})
            self.assertGreater(log["points"],0)
            self.assertEqual(len(trimesh.load(out).vertices),log["points"])
