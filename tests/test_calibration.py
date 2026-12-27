import unittest

import numpy as np
from scipy.spatial.transform import Rotation

from tests.calibration import evaluate


class CalibrationMetricsTest(unittest.TestCase):
    def test_pose_errors_and_skipped_stations(self):
        truth = np.eye(4)
        truth[:3, 3] = [-39.5, .003, .654]
        truth[:3, :3] = Rotation.from_euler("z", 2, degrees=True).as_matrix()
        estimate = truth.copy()
        estimate[0, 3] += .001
        log = {"status": "complete", "stations": [
            {"name": "S1", "display_pose": truth, "registration": estimate},
            {"name": "S2", "stopped": True},
        ]}
        result = evaluate(log)
        self.assertEqual(result["skipped"], ["S2"])
        self.assertEqual(result["stations"], 1)
        self.assertAlmostEqual(result["position_rmse_mm"]["nominal"], 5)
        self.assertAlmostEqual(result["position_rmse_mm"]["registered"], 1)
        self.assertAlmostEqual(result["rotation_rmse_deg"]["nominal"], 2)
        self.assertAlmostEqual(result["rotation_rmse_deg"]["registered"], 0)

    def test_missing_estimates(self):
        with self.assertRaisesRegex(ValueError, "No registration"):
            evaluate({"status": "complete", "stations": [{"name": "S1"}]})
