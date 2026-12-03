import unittest
import numpy as np
import trimesh
from simulator import Scene


class SensorTest(unittest.TestCase):
    def test_first_return_range_and_local_coordinates(self):
        blocks = [trimesh.creation.box().apply_translation([x, 2, 0]) for x in (4, 8)]
        scene = Scene(blocks)
        pose = np.eye(4)
        pose[:3, 3] = [1, 2, 0]

        def scan(limits):
            return scene.measure(pose, [[1,0,0],[-1,0,0]], limits,
                                 lambda distance, rng: .001, 0, np.random.default_rng(1))

        np.testing.assert_allclose(scan((.5, 10)), [[2.501, 0, 0]])
        self.assertEqual(scan((3, 10)).shape, (0, 3))
        self.assertEqual(scan((.5, 2)).shape, (0, 3))
