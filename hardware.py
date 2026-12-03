"""RTC360 exterior reconstructed from the Leica sheet in sensor.json.
Housing envelope is specified. Detail proportions and optical centre are estimates.
All dimensions below are metres except the millimetre drawing inside head().
"""
import itertools
import numpy as np
import trimesh

steel = [91, 106, 118, 255]


def painted(mesh, color):
    mesh.visual.face_colors = color
    return mesh


def head():
    white, dark = [228,231,231,255], [45,47,52,255]
    black, glass = [15,16,19,255], [57,114,147,255]
    pieces = []

    def shell(size, centre, radius, color):
        # Rounded cast housings, built as the convex hull of eight corner radii.
        corners = np.array(list(itertools.product([-1,1], repeat=3)))
        offsets = corners*(np.array(size)/2-radius)
        sphere = trimesh.creation.icosphere(subdivisions=1, radius=radius)
        vertices = (sphere.vertices[:,None,:]+offsets).reshape(-1,3)
        part = trimesh.convex.convex_hull(vertices).apply_translation(centre)
        pieces.append(painted(part, color))

    def disc(radius, start, end, color):
        pieces.append(painted(trimesh.creation.cylinder(radius, segment=[start,end]), color))

    disc(48, [0,0,-160], [0,0,-152], steel)
    disc(39, [0,0,-152], [0,0,-124], black)
    shell([206,116,50], [0,0,-103], 12, dark)
    for side in (-1,1):
        shell([68,118,204], [side*68,0,-23], 11, dark)
        shell([32,120,206], [side*104,0,-23], 9, white)
        for z in range(-80,43,8):
            shell([19,2,2], [side*104,-59,z], .8, steel)
        disc(8,[side*104,-58,55],[side*104,-60,55],black)
        disc(4,[side*104,-60,55],[side*104,-60.2,55],glass)
        disc(10,[side*60,-58,34],[side*60,-60,34],black)
    disc(47,[-35,0,0],[35,0,0],black)
    disc(16,[0,-43,0],[0,-48,0],steel)
    disc(13,[0,-48,0],[0,-49,0],glass)
    shell([4,91,167],[-119,0,-20],2,dark)
    shell([2,69,93],[-121,0,10],1,glass)
    disc(12,[-121,0,-65],[-123,0,-65],[196,24,48,255])
    for z in range(-80,40,9):
        shell([2,76,4],[120,0,z],1,dark)
    model = trimesh.util.concatenate(pieces)
    model.apply_translation(-model.bounds.mean(axis=0))
    model.apply_scale(np.array([.240,.120,.230])/model.extents)
    return model.apply_translation([0,0,-.045])


def bracket(position):
    # Floor pedestal or catwalk pedestal with a horizontal arm above the rail.
    p = np.asarray(position)
    upper = p[2] > 10
    foot = p.copy()
    foot[2] = 12 if upper else 0
    if upper:
        axis = np.argmax(abs(p[:2]))
        foot[axis] += np.sign(p[axis])*.8
    end = p - [0,0,.25]
    top = np.array([foot[0],foot[1],end[2]])
    plate = trimesh.creation.box([.24,.24,.02]).apply_translation(foot+[0,0,.01])
    segments = [(foot+[0,0,.02],top), (end,p-[0,0,.16])]
    if upper:
        segments.append((top,end))
    tubes = [trimesh.creation.cylinder(.045,segment=s) for s in segments]
    return painted(trimesh.util.concatenate([plate,*tubes]), steel)


def swept(pose):
    # Conservative clearance for every azimuth during the stationary sweep.
    body = trimesh.creation.cylinder(.136, height=.230, sections=64)
    return body.apply_translation([0,0,-.045]).apply_transform(pose)
