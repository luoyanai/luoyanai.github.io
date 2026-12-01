import numpy as np

from dcm_tvdw.controller import DCMTVDW, lipm_accel
from dcm_tvdw.dcm import dcm_from_com
from dcm_tvdw.platforms import BOARD_LENGTH, BOARD_MAX_ANGLE_DEG, BOARD_SUPPORT_HEIGHT, GAIT_PERIOD, G, UNEVEN_HEIGHT, Platform


def board_angle(t: float, contact_t: float = 4.3) -> tuple[float, float]:
    if t < contact_t:
        return 0.0, 0.0
    tau = t - contact_t
    theta = BOARD_MAX_ANGLE_DEG * np.sin(2.0 * np.pi * tau / GAIT_PERIOD)
    rate = np.deg2rad(BOARD_MAX_ANGLE_DEG) * (2.0 * np.pi / GAIT_PERIOD) * np.cos(2.0 * np.pi * tau / GAIT_PERIOD)
    return float(theta), float(rate)


def simulate(platform: Platform, seconds: float = 8.0, cmd_x: float = 0.15, load_kg: float = 0.0, seed: int = 0) -> dict:
    rng = np.random.default_rng(seed)
    ctrl = DCMTVDW(platform)
    dt = 0.02
    n = int(seconds / dt)
    com = np.array([0.0, 0.0])
    vel = np.array([cmd_x, 0.0])
    ctrl.vrp = np.array([0.02, 0.0])
    mass = platform.mass_kg + load_kg
    log_h, log_bias, log_theta, log_cap = [], [], [], []
    for i in range(n):
        t = i * dt
        x = com[0]
        on_board = 0.55 <= x <= 0.55 + BOARD_LENGTH
        if on_board:
            theta, rate = board_angle(t, contact_t=0.55 / max(cmd_x, 0.05))
            tau = t - 0.55 / max(cmd_x, 0.05)
            alpha = -np.deg2rad(BOARD_MAX_ANGLE_DEG) * (2.0 * np.pi / GAIT_PERIOD) ** 2 * np.sin(2.0 * np.pi * max(tau, 0.0) / GAIT_PERIOD)
            board_acc = 0.5 * BOARD_LENGTH * alpha
        else:
            theta, rate, board_acc = 0.0, 0.0, 0.0
        if 1.9 < x < 2.4:
            theta += float(np.degrees(np.arctan(UNEVEN_HEIGHT / 0.20)))
            rate += 1.2
        plan = ctrl.step(com, vel, 0.0, theta, rate, np.array([cmd_x, 0.0]))
        acc = lipm_accel(com, plan.vrp[0], plan.h_com)
        acc[0] += (load_kg / mass) * board_acc
        v_des = np.array([cmd_x, 0.0]) - 1.2 * (dcm_from_com(com, vel, plan.h_com) - plan.vrp[0])
        vel = np.clip(0.82 * vel + 0.18 * v_des + acc * dt, -0.8, 0.8)
        com = com + vel * dt
        xi = dcm_from_com(com, vel, plan.h_com)
        bias = float(np.linalg.norm(xi - plan.vrp[0]))
        log_h.append(plan.h_com)
        log_bias.append(bias)
        log_theta.append(theta)
        log_cap.append(bool(plan.capturable))
    h = np.asarray(log_h)
    return {
        "platform": platform.name,
        "load_kg": load_kg,
        "support_height_m": BOARD_SUPPORT_HEIGHT,
        "mean_h": float(h.mean()),
        "h_span_m": float(h.max() - h.min()),
        "max_bias": float(np.max(log_bias)),
        "capturable_ratio": float(np.mean(log_cap)),
        "final_x": float(com[0]),
        "g": G,
    }
