from dataclasses import dataclass

import numpy as np

from dcm_tvdw.dcm import capturable, flight_factor, invert_flight, invert_stance, stance_factor


@dataclass
class GaitPlan:
    vrp: np.ndarray
    bias: np.ndarray
    steps: np.ndarray
    t_stance: float
    t_flight: float
    h_com: float
    swing_h: float
    capturable: bool
    cost: float


def _solve(p, q, a_mat, l, u):
    n = p.shape[0]
    try:
        import osqp
        from scipy import sparse

        prob = osqp.OSQP()
        kw = dict(P=sparse.csc_matrix(p), q=q, A=sparse.csc_matrix(a_mat), l=l, u=u, verbose=False, eps_abs=1e-3, eps_rel=1e-3, max_iter=1000)
        try:
            prob.setup(**kw, warm_starting=True)
        except TypeError:
            prob.setup(**kw, warm_start=True)
        res = prob.solve()
        if res.x is not None and np.all(np.isfinite(res.x)):
            return np.asarray(res.x, dtype=np.float64)
    except Exception:
        pass
    from scipy.optimize import minimize

    eq_rows = []
    ineq = []
    for i in range(a_mat.shape[0]):
        if abs(l[i] - u[i]) < 1e-7:
            eq_rows.append(i)
        else:
            ineq.append(i)

    def fun(x):
        return 0.5 * x @ p @ x + q @ x

    cons = [{"type": "eq", "fun": lambda x, i=i: a_mat[i] @ x - l[i]} for i in eq_rows]
    for i in ineq:
        cons.append({"type": "ineq", "fun": lambda x, i=i: a_mat[i] @ x - l[i]})
        cons.append({"type": "ineq", "fun": lambda x, i=i: u[i] - a_mat[i] @ x})
    x0 = np.zeros(n)
    sol = minimize(fun, x0, method="SLSQP", constraints=cons, options={"maxiter": 200, "ftol": 1e-6})
    return np.asarray(sol.x, dtype=np.float64)


class DCMGaitQP:
    def __init__(self, n_preview: int = 3, q_step: float = 1.0, q_bias: float = 100.0, q_phase: float = 8.0) -> None:
        self.n = n_preview
        self.q_step = q_step
        self.q_bias = q_bias
        self.q_phase = q_phase
        self.t_st_range = (0.18, 0.42)
        self.t_fl_range = (0.0, 0.12)
        self.step_x = (-0.12, 0.28)
        self.step_y = (-0.18, 0.18)
        self.t_st_nom = 0.32
        self.t_fl_nom = 0.0
        self.step_nom = np.array([0.12, 0.10])
        self.bias_nom = np.array([0.02, 0.0])

    def solve(self, xi0, vrp_prev, heading, h_com, swing_h, com_vel, cmd_xy) -> GaitPlan:
        n = self.n
        xi0 = np.asarray(xi0, dtype=np.float64)[:2]
        vrp_prev = np.asarray(vrp_prev, dtype=np.float64)[:2]
        vel = np.asarray(com_vel, dtype=np.float64)[:2]
        cmd = np.asarray(cmd_xy, dtype=np.float64)[:2]
        c, s = np.cos(heading), np.sin(heading)
        rot = np.array([[c, -s], [s, c]])
        a_nom = stance_factor(self.t_st_nom, h_com)
        a_fl_nom = flight_factor(self.t_fl_nom, h_com)
        a_st_min = stance_factor(self.t_st_range[0], h_com)
        a_st_max = stance_factor(self.t_st_range[1], h_com)
        a_fl_min = flight_factor(self.t_fl_range[0], h_com)
        a_fl_max = flight_factor(self.t_fl_range[1], h_com)
        nv = 4 * n + 2
        p = np.eye(nv) * 1e-6
        qv = np.zeros(nv)
        for i in range(n):
            s_nom = rot @ np.array([cmd[0], ((-1) ** i) * self.step_nom[1]])
            ix, iy = 2 * i, 2 * i + 1
            px, py = (2 * (i - 1), 2 * (i - 1) + 1) if i else (None, None)
            if i == 0:
                p[ix, ix] += 2 * self.q_step
                p[iy, iy] += 2 * self.q_step
                qv[ix] += -2 * self.q_step * (vrp_prev[0] + s_nom[0])
                qv[iy] += -2 * self.q_step * (vrp_prev[1] + s_nom[1])
            else:
                for a, b, sn in ((ix, px, s_nom[0]), (iy, py, s_nom[1])):
                    p[a, a] += 2 * self.q_step
                    p[b, b] += 2 * self.q_step
                    p[a, b] -= 2 * self.q_step
                    p[b, a] -= 2 * self.q_step
                    qv[a] += -2 * self.q_step * sn
                    qv[b] += 2 * self.q_step * sn
            ibx, iby = 2 * n + 2 * i, 2 * n + 2 * i + 1
            p[ibx, ibx] += 2 * self.q_bias
            p[iby, iby] += 2 * self.q_bias
            qv[ibx] += -2 * self.q_bias * self.bias_nom[0]
            qv[iby] += -2 * self.q_bias * ((-1) ** i) * self.bias_nom[1]
        ia, ifl = nv - 2, nv - 1
        p[ia, ia] += 2 * self.q_phase
        p[ifl, ifl] += 2 * self.q_phase
        qv[ia] += -2 * self.q_phase * a_nom
        qv[ifl] += -2 * self.q_phase * a_fl_nom
        rows = []
        lo = []
        hi = []
        dx = xi0 - vrp_prev
        for k in range(2):
            row = np.zeros(nv)
            row[2 * n + k] = 1.0
            row[k] = a_nom
            row[ia] = -dx[k]
            row[ifl] = -vel[k]
            rows.append(row)
            rhs = a_nom * xi0[k] - dx[k] * a_nom
            lo.append(rhs)
            hi.append(rhs)
        for i in range(1, n):
            for k in range(2):
                row = np.zeros(nv)
                row[2 * n + 2 * i + k] = 1.0
                row[2 * n + 2 * (i - 1) + k] = -a_nom
                row[2 * (i - 1) + k] = -1.0
                row[2 * i + k] = 1.0
                rows.append(row)
                lo.append(0.0)
                hi.append(0.0)
        for i in range(n):
            prev = vrp_prev if i == 0 else None
            for k, (smin, smax) in enumerate((self.step_x, self.step_y)):
                row = np.zeros(nv)
                row[2 * i + k] = 1.0
                if i == 0:
                    rows.append(row)
                    lo.append(prev[k] + smin)
                    hi.append(prev[k] + smax)
                else:
                    row[2 * (i - 1) + k] = -1.0
                    rows.append(row)
                    lo.append(smin)
                    hi.append(smax)
        for i in range(n):
            for k, bound in enumerate((0.25, 0.20)):
                row = np.zeros(nv)
                row[2 * n + 2 * i + k] = 1.0
                rows.append(row)
                lo.append(-bound)
                hi.append(bound)
        for idx, (amin, amax) in ((ia, (a_st_min, a_st_max)), (ifl, (a_fl_min, a_fl_max))):
            row = np.zeros(nv)
            row[idx] = 1.0
            rows.append(row)
            lo.append(amin)
            hi.append(amax)
        a_mat = np.vstack(rows)
        x = _solve(p, qv, a_mat, np.asarray(lo), np.asarray(hi))
        if not np.all(np.isfinite(x)):
            x = np.zeros(nv)
            x[0] = vrp_prev[0] + cmd[0]
            x[1] = vrp_prev[1] + self.step_nom[1]
            x[ia] = a_nom
            x[ifl] = a_fl_nom
        x[ia] = float(np.clip(x[ia], a_st_min, a_st_max))
        x[ifl] = float(np.clip(x[ifl], a_fl_min, a_fl_max))
        vrp = x[: 2 * n].reshape(n, 2)
        bias = x[2 * n : 4 * n].reshape(n, 2)
        t_st = float(np.clip(invert_stance(x[ia], h_com), *self.t_st_range))
        t_fl = float(np.clip(invert_flight(x[ifl], h_com), *self.t_fl_range))
        steps = np.vstack([vrp[0] - vrp_prev, np.diff(vrp, axis=0)])
        cap = capturable(bias[0], np.array([self.step_x[1], self.step_y[1]]), stance_factor(t_st, h_com))
        cost = float(0.5 * x @ p @ x + qv @ x)
        return GaitPlan(vrp, bias, steps, t_st, t_fl, h_com, swing_h, cap, cost)
