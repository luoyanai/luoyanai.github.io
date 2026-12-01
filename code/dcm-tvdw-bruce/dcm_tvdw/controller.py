import numpy as np

from dcm_tvdw.dcm import dcm_from_com, omega
from dcm_tvdw.platforms import Platform
from dcm_tvdw.qp import DCMGaitQP, GaitPlan
from dcm_tvdw.swing import swing_foot
from dcm_tvdw.vhs import VariableHeightStabilizer


class DCMTVDW:
    def __init__(self, platform: Platform) -> None:
        self.platform = platform
        self.vhs = VariableHeightStabilizer(platform.vhs_scale, platform.ankle_rate_thresh)
        self.qp = DCMGaitQP()
        self.qp.step_nom = np.array([platform.step_x, platform.step_y])
        self.qp.step_x = (-0.6 * platform.step_x, 2.3 * platform.step_x)
        self.qp.step_y = (-1.8 * platform.step_y, 1.8 * platform.step_y)
        self.vrp = np.zeros(2)
        self.phase = 0.0
        self.swing0 = np.array([0.0, -platform.step_y, 0.0])
        self.swing1 = self.swing0.copy()
        self.support = "left"

    def step(self, com, vel, heading, theta_deg, ankle_rate, cmd_xy) -> GaitPlan:
        h, swing_h = self.vhs.update(theta_deg, ankle_rate)
        xi = dcm_from_com(com, vel, h)
        plan = self.qp.solve(xi, self.vrp, heading, h, swing_h, vel, cmd_xy)
        duration = max(plan.t_stance + plan.t_flight, 0.2)
        self.phase += 0.02 / duration
        if self.phase >= 1.0:
            self.phase -= 1.0
            self.vrp = plan.vrp[0].copy()
            step = plan.steps[0]
            self.swing0 = self.swing1.copy()
            self.swing1 = np.array([self.vrp[0] + step[0], self.vrp[1] + step[1], 0.0])
            self.support = "right" if self.support == "left" else "left"
        foot, _ = swing_foot(self.swing0, self.swing1, self.phase, plan.swing_h)
        plan.swing_h = float(foot[2])
        return plan


def lipm_accel(com, vrp, h: float) -> np.ndarray:
    w = omega(h)
    return (w * w) * (np.asarray(com, dtype=np.float64)[:2] - np.asarray(vrp, dtype=np.float64)[:2])
