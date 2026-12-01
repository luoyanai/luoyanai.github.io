import numpy as np

from dcm_tvdw.platforms import AIR_DRAG, G


def omega(h: float, g: float = G) -> float:
    return float(np.sqrt(g / max(h, 0.25)))


def dcm_from_com(com_xy, vel_xy, h: float) -> np.ndarray:
    w = omega(h)
    return np.asarray(com_xy, dtype=np.float64)[:2] + np.asarray(vel_xy, dtype=np.float64)[:2] / w


def stance_factor(t_st: float, h: float) -> float:
    return float(np.exp(omega(h) * t_st))


def flight_factor(t_fl: float, h: float) -> float:
    w = omega(h)
    return float((1.0 / w) * (1.0 - np.exp(-w * max(t_fl, 0.0))))


def invert_stance(a_st: float, h: float) -> float:
    return float(np.log(max(a_st, 1.0001)) / omega(h))


def invert_flight(a_fl: float, h: float) -> float:
    w = omega(h)
    inside = 1.0 - np.clip(a_fl * w, 0.0, 0.999)
    return float(-np.log(inside) / w)


def stance_propagate(xi, vrp, t_st: float, h: float) -> np.ndarray:
    a = stance_factor(t_st, h)
    xi = np.asarray(xi, dtype=np.float64)[:2]
    vrp = np.asarray(vrp, dtype=np.float64)[:2]
    return vrp + a * (xi - vrp)


def flight_offset(vel_xy, t_fl: float, h: float, drag: float = AIR_DRAG) -> np.ndarray:
    v = np.asarray(vel_xy, dtype=np.float64)[:2] * np.exp(-drag * max(t_fl, 0.0))
    return v * flight_factor(t_fl, h)


def bias_step(bias, step, a: float, flight_delta) -> np.ndarray:
    return a * np.asarray(bias, dtype=np.float64)[:2] - np.asarray(step, dtype=np.float64)[:2] + np.asarray(flight_delta, dtype=np.float64)[:2]


def capture_bound(step_max, a: float, n: int = 8) -> np.ndarray:
    a = float(max(a, 1.02))
    s = np.asarray(step_max, dtype=np.float64)[:2]
    return np.abs(s) * (1.0 - a ** (-n)) / (a - 1.0)


def capturable(bias, step_max, a: float, n: int = 8) -> bool:
    bound = capture_bound(step_max, a, n)
    return bool(np.all(np.abs(np.asarray(bias)[:2]) <= bound + 1e-6))


def lateral_capture_bound(step_y: float, a: float, n: int = 8) -> float:
    a = float(max(a, 1.02))
    total = 0.0
    sign = 1.0
    for k in range(1, n + 1):
        total += (a ** (-k)) * sign * step_y
        sign *= -1.0
    return abs(total)
