import unittest
from trimesh.creation import box
from collisions import installation_contacts, touches


class CollisionTest(unittest.TestCase):
    def test_enclosed_and_separated(self):
        self.assertTrue(touches(box(), box([3,3,3])))
        self.assertFalse(touches(box(), box().apply_translation([2,0,0])))

    def test_all_contact_types(self):
        equipment = {"a": box(), "b": box().apply_translation([1,0,0])}
        events = installation_contacts(equipment, box().apply_translation([-0.8,0,0]),
                                      box().apply_translation([1.8,0,0]))
        self.assertEqual([e["parts"] for e in events],
                         [["a","hangar"], ["b","object"], ["a","b"]])
        self.assertTrue(all(e["seconds"] == 0 for e in events))
