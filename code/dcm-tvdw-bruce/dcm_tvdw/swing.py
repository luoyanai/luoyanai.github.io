import numpy as np


def swing_foot(p0, p1, phase: float, height: float):
    s = float(np.clip(phase, 0.0, 1.0))
    s2, s3, s4, s5 = s * s, s ** 3, s ** 4, s ** 5
    a = 10 * s3 - 15 * s4 + 6 * s5
    da = 30 * s2 - 60 * s3 + 30 * s4
    p0 = np.asarray(p0, dtype=np.float64)
    p1 = np.asarray(p1, dtype=np.float64)
    pos = (1.0 - a) * p0 + a * p1
    pos[2] = (1.0 - a) * p0[2] + a * p1[2] + height * np.sin(np.pi * s)
    vel = da * (p1 - p0)
    vel[2] = da * (p1[2] - p0[2]) + height * np.pi * np.cos(np.pi * s)
    return pos, vel
