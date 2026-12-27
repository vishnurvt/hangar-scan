import unittest
import numpy as np
import trimesh
from tests.evaluate import score


class EvaluationTest(unittest.TestCase):
    def test_thresholds_and_exclusion(self):
        mesh = trimesh.Trimesh([[0,0,0],[.001,0,0],[0,.001,0]], [[0,1,2]])
        points = np.array([[0.,0.,.002],[0.,0.,.05],[0.,0.,.2]])
        result = score(mesh, points, 1000)
        self.assertEqual(result["coverage_3mm_pct"], 100)
        self.assertEqual(result["excluded"], 1)
        self.assertAlmostEqual(result["rms_mm"], np.sqrt((2**2+50**2)/2))
        result = score(mesh, points[1:], 1000)
        self.assertEqual(result["coverage_3mm_pct"], 0)
        self.assertEqual(result["coverage_100mm_pct"], 100)
        self.assertIsNone(score(mesh, points[2:], 1000)["rms_mm"])
