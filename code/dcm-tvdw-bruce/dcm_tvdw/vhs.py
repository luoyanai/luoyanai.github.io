import math

import numpy as np

# G1 offline fit, theta in degrees. Figure 3-6.
A0 = 0.772861
A1 = 0.0347666
B1 = 0.0358764
KS = 0.0698132
ALPHA1 = 3.2538e-05
ALPHA2 = -0.00111835
ALPHA3 = 86.4838
BETA1 = -39.0928
BETA2 = 888.498
THETA_LIMIT_DEG = 45.0
ANKLE_RATE_THRESH = 1.0
DH_COM_MAX = 0.012
DH_SWING_MAX = 0.010


def com_height(theta_deg: float) -> float:
    th = float(np.clip(theta_deg, -THETA_LIMIT_DEG, THETA_LIMIT_DEG))
    return A0 + A1 * math.cos(KS * th) + B1 * math.sin(KS * th)


def swing_height(theta_deg: float) -> float:
    th = float(np.clip(theta_deg, -THETA_LIMIT_DEG, THETA_LIMIT_DEG))
    denom = th * th + BETA1 * th + BETA2
    return ALPHA1 * th * th + ALPHA2 * th + ALPHA3 / denom


class VariableHeightStabilizer:
    def __init__(self, scale: float = 1.0, ankle_rate_thresh: float = ANKLE_RATE_THRESH) -> None:
        self.scale = float(scale)
        self.thresh = float(ankle_rate_thresh)
        self.h = self.scale * com_height(0.0)
        self.swing = self.scale * swing_height(0.0)
        self.h_range = (self.scale * 0.68, self.scale * 0.86)
        self.s_range = (0.02, 0.20)

    def update(self, theta_deg: float, ankle_rate: float) -> tuple[float, float]:
        if abs(ankle_rate) >= self.thresh:
            h_tgt = self.scale * com_height(theta_deg)
            s_tgt = self.scale * swing_height(theta_deg)
        else:
            h_tgt = self.h
            s_tgt = self.swing
        self.h = float(np.clip(np.clip(h_tgt, self.h - DH_COM_MAX, self.h + DH_COM_MAX), *self.h_range))
        self.swing = float(np.clip(np.clip(s_tgt, self.swing - DH_SWING_MAX, self.swing + DH_SWING_MAX), *self.s_range))
        return self.h, self.swing
