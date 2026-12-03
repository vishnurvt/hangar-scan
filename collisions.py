"""Physical scene checks for rigid, stationary equipment."""
import itertools
import igl
from igl.copyleft.cgal import intersect_other
import numpy as np


def touches(a, b):
    if np.any(a.bounds[1] < b.bounds[0]) or np.any(b.bounds[1] < a.bounds[0]):
        return False
    pairs, *_ = intersect_other(a.vertices, a.faces, b.vertices, b.faces,
                                detect_only=True, first_only=True)
    if len(pairs):
        return True
    # Entirely enclosed parts can overlap without intersecting surface triangles.
    for solid, other in ((a, b), (b, a)):
        if solid.is_watertight:
            winding = igl.fast_winding_number(solid.vertices, solid.faces, other.vertices)
            if np.any(abs(winding) > .5):
                return True
    return False


def installation_contacts(equipment, hangar, obj, anchors=()):
    """Return one event per touching pair at installation time."""
    pairs = itertools.chain(
        itertools.product(equipment.items(), [("hangar", hangar), ("object", obj)]),
        itertools.combinations(equipment.items(), 2))
    events = []
    for (left, a), (right, b) in pairs:
        if left.split()[0] in anchors and right == "hangar" and left.endswith("mount"):
            # Exempt only the underside resting on the floor or catwalk.
            a = a.copy()
            a.vertices[:,2] = np.maximum(a.vertices[:,2], a.bounds[0,2]+.00001)
        if (left.split()[0] in anchors and right.split()[0] == left.split()[0]):
            continue  # fixed scanner-to-bracket interface
        if touches(a, b):
            events.append(dict(seconds=0, parts=[left,right]))
    return events
