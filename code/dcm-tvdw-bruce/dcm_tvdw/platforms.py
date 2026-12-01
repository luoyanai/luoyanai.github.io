from dataclasses import dataclass


@dataclass(frozen=True)
class Platform:
    name: str
    mass_kg: float
    height_m: float
    leg_joints: int
    vhs_scale: float
    step_x: float
    step_y: float
    ankle_rate_thresh: float


G1 = Platform("g1", 35.0, 1.27, 12, 1.0, 0.12, 0.10, 1.0)
BRUCE = Platform("sj_bruce", 4.8, 0.70, 10, 0.70 / 1.27, 0.06, 0.05, 1.0)

BOARD_LENGTH = 1.20
BOARD_WIDTH = 0.40
BOARD_THICKNESS = 0.01
BOARD_SUPPORT_HEIGHT = 0.038
BOARD_MAX_ANGLE_DEG = 22.0
UNEVEN_HEIGHT = 0.05
BRUCE_LOADS_KG = (0.86, 1.59)
G = 9.81
AIR_DRAG = 0.064
GAIT_PERIOD = 0.8
LIPM_HEIGHT = 0.78
