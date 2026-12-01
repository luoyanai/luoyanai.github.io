import math
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import numpy as np

from dcm_tvdw.dcm import capture_bound, capturable, flight_factor, omega, stance_factor, stance_propagate
from dcm_tvdw.platforms import BOARD_LENGTH, BOARD_MAX_ANGLE_DEG, BOARD_SUPPORT_HEIGHT, BOARD_THICKNESS, BOARD_WIDTH, BRUCE, BRUCE_LOADS_KG, G, GAIT_PERIOD, G1, UNEVEN_HEIGHT
from dcm_tvdw.qp import DCMGaitQP
from dcm_tvdw.vhs import A0, A1, ALPHA3, BETA2, com_height, swing_height

failures = []


def check(name, ok):
    if not ok:
        failures.append(name)


h0 = com_height(0.0)
s0 = swing_height(0.0)
check("vhs com at 0 deg", abs(h0 - (A0 + A1)) < 1e-9)
check("vhs swing at 0 deg", abs(s0 - (ALPHA3 / BETA2)) < 1e-9)
check("vhs com drop within 45 deg is centimeter scale", 0.02 < (h0 - com_height(45.0)) < 0.10)
check("swing stays positive", swing_height(22.0) > 0.02 and swing_height(-22.0) > 0.02)
w = omega(0.78)
a = stance_factor(0.32, 0.78)
check("stance factor", abs(a - math.exp(w * 0.32)) < 1e-9)
check("flight factor zero", flight_factor(0.0, 0.78) == 0.0)
bound = capture_bound(np.array([0.28, 0.18]), a, 8)
check("capture bound positive", np.all(bound > 0))
check("inside bound capturable", capturable(0.5 * bound, np.array([0.28, 0.18]), a, 8))
xi = stance_propagate(np.array([0.1, 0.0]), np.array([0.0, 0.0]), 0.0, 0.78)
check("zero stance time keeps dcm", np.allclose(xi, np.array([0.1, 0.0])))
plan = DCMGaitQP().solve(np.array([0.05, 0.0]), np.zeros(2), 0.0, h0, s0, np.array([0.2, 0.0]), np.array([0.12, 0.0]))
check("qp finite", np.all(np.isfinite(plan.vrp)) and plan.t_stance > 0.0)
check("g1 mass", G1.mass_kg == 35.0 and G1.leg_joints == 12)
check("bruce spec", BRUCE.mass_kg == 4.8 and BRUCE.height_m == 0.70 and BRUCE.leg_joints == 10)
check("board spec", BOARD_LENGTH == 1.20 and BOARD_WIDTH == 0.40 and BOARD_THICKNESS == 0.01 and BOARD_SUPPORT_HEIGHT == 0.038 and BOARD_MAX_ANGLE_DEG == 22.0)
check("loads", BRUCE_LOADS_KG == (0.86, 1.59) and abs(0.86 / 4.8 - 0.18) < 0.01 and abs(1.59 / 4.8 - 0.33) < 0.01)
check("uneven and gait", UNEVEN_HEIGHT == 0.05 and GAIT_PERIOD == 0.8 and G == 9.81)
if failures:
    raise SystemExit("chapter 3 mismatch: " + ", ".join(failures))
print("chapter 3 verified", {"h0": round(h0, 6), "s0": round(s0, 6), "t_stance": round(plan.t_stance, 3)})
