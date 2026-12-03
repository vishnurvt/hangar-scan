"""Candidate mounting positions in the published hangar frame (metres)."""

def stations():
    # Low wall mounts, then high mounts just inside the upper catwalk rails.
    for height, x, y in [(0.65, 39.5, 35.5), (13.6, 38.2, 34.2)]:
        for sign in (-1, 1):
            yield (sign*x, 0, height)
            yield (0, sign*y, height)
    for height, y in [(0.65, 35.5), (13.6, 34.2)]:
        for sign in (-1, 1):
            for x in (-24, 24):
                yield (x, sign*y, height)
    for sign in (-1, 1):
        for y in (-20, 20):
            yield (sign*38.2, y, 13.6)
