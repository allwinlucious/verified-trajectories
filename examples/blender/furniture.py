"""The conveyor belts, as plain boxes: the scenes draw them, and the checks of the humanoid and the delta robot measure
distances to them. Lengths are in metres; these two loops use the same furniture at a larger scale.
"""
from dataclasses import dataclass


@dataclass
class Belt:
    """A belt along y with a hood at its outer end. `side` is -1 if it lies at negative y (left in the picture)."""
    name: str
    side: int
    x: float                                   # of its middle line
    top: float                                 # height of its surface
    meet: float | None = None                  # y of the light barrier, where the robot meets the belt, if there is one
    half: float = 0.055                        # half its width
    inner: float = 0.235                       # |y| of its inner end,
    mouth: float = 0.70                        # of the hood's opening,
    reach: float = 0.84                        # and of its outer end
    headroom: float = 0.095                    # from the belt to the hood's top
    below: float = 0.0                         # height of the hood's lower edge: 0 if it stands on the plate
    ribs: float = 0.01                         # distance between the ribs, a whole part of the distance between parts
    away: int = 1                              # it runs towards +y (1) or -y (-1)


def boxes(belt):
    """(name, lowest corner, highest corner, look, bevel) of everything on it that has straight edges."""
    x, half, top, side = belt.x, belt.half, belt.top, belt.side
    a, b = sorted((belt.inner * side, belt.reach * side))
    for s in (-1, 1):                          # side profiles with a groove, and legs
        edge = x + s * (half + 0.009)
        yield "side", (edge - 0.008, a + 0.004, top - 0.044), (edge + 0.008, b - 0.004, top + 0.004), "metal", 0.002
        yield "groove", (edge + s * 0.0065, a + 0.02, top - 0.024), (edge + s * 0.0085, b - 0.02, top - 0.016), "black", 0
        for y in (a + 0.10, b - 0.10):
            yield "leg", (edge - 0.008, y - 0.015, 0.006), (edge + 0.008, y + 0.015, top - 0.04), "metal", 0.002
            if abs(y) < belt.mouth or belt.below:      # the outer legs stand inside a hood that reaches down
                yield "foot", (edge - 0.02, y - 0.03, 0), (edge + 0.02, y + 0.03, 0.007), "black", 0.002
    # the hood at the outer end, open towards the robot
    near, far = belt.mouth * side, (belt.reach + 0.03) * side
    low, high = sorted((near, far))
    wide, tall, wall, below = half + 0.024, top + belt.headroom, 0.006, belt.below
    for s in (-1, 1):
        c = x + s * wide
        yield "hood side", (c - wall / 2, low, below), (c + wall / 2, high, tall), "hood", 0.002
    yield "hood top", (x - wide - wall / 2, low, tall - wall / 2), (x + wide + wall / 2, high, tall + wall / 2), "hood", 0.002
    yield "hood back", (x - wide, far - wall / 2, below), (x + wide, far + wall / 2, tall), "hood", 0.002
    for i in range(5):                         # vents
        z = below + 0.05 + 0.012 * i
        yield "vent", (x + wide + 0.001, low + 0.03, z), (x + wide + 0.0045, high - 0.03, z + 0.005), "black", 0
    yield "trim", (x - wide - 0.005, near - 0.004, tall - 0.012), (x + wide + 0.005, near + 0.004, tall + 0.006), "accent", 0.002
    if belt.meet is None:
        return
    # a light barrier where the robot meets the belt
    post = x - half - 0.034
    yield "post", (post - 0.005, belt.meet - 0.005, 0), (post + 0.005, belt.meet + 0.005, top + 0.045), "metal", 0.001
    yield "eye", (post - 0.009, belt.meet - 0.011, top + 0.02), (post + 0.013, belt.meet + 0.011, top + 0.055), "black", 0.003
