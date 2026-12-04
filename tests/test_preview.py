import tempfile
import unittest
from pathlib import Path
import numpy as np
from preview import build, BINS


class PreviewTest(unittest.TestCase):
    def test_parallel_sweep_and_real_coordinates(self):
        pose = np.eye(4)
        pose[:3,3] = [2,3,4]
        # Opposite directions belong to the same vertical scan plane.
        points = np.array([[3,3,4],[2,2,4],[2,4,4]], dtype="<f4")
        log = {"stations":[{"points":n,"registration":pose.tolist()} for n in (2,1)]}
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            ply = path/"scan.ply"
            raw = b"ply\nend_header\n"+points.tobytes()
            ply.write_bytes(raw)
            build(path,log)
            self.assertEqual(ply.read_bytes(),raw)
            data = (path/"preview.bin").read_bytes()
            counts = np.frombuffer(data,"<u4",count=BINS)
            rows = np.frombuffer(data,"<f4",offset=BINS*4).reshape(-1,5)
            self.assertEqual(counts.sum(),3)
            self.assertEqual(counts[0],2)
            self.assertEqual(counts[BINS//2],1)
            for x,y,z,station,step in rows:
                self.assertIn([x,y,z],points.tolist())
                self.assertEqual(station,int(y==4))
                self.assertEqual(step,BINS//2 if x==3 else 0)
