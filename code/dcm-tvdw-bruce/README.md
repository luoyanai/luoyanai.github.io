# DCM-TVDW: Humanoid Walking on Moving Terrain

Research code and SJ-Bruce experiment materials for *DCM-Based Dynamic Stable Walking under Terrain-Induced Time-Varying Disturbances for Humanoid Robots*. The method combines divergent component of motion (DCM) planning, multi-step capturability, and variable-height stabilization to adjust center-of-mass height and swing-foot clearance under changing terrain. [Paper](https://doi.org/10.1007/s11431-024-2872-7) · [Project and video](https://luoyanai.github.io/projects/dcm-tvdw/)


To check out only this project from GitHub, run:

```sh
git clone --depth 1 --filter=blob:none --sparse https://github.com/luoyanai/luoyanai.github.io.git yan-luo-research
cd yan-luo-research
git sparse-checkout set code/dcm-tvdw-bruce
cd code/dcm-tvdw-bruce
```

## Run the simulation

Run the following from this project directory with Python 3.10. The Python code uses a reduced-order locomotion model, so it runs without Gazebo or robot hardware.

```bash
python -m pip install -r requirements.txt
python verify_chapter3.py
python run_chapter3.py
```

The verification checks the height fits, capture bounds, gait optimization, and platform parameters. The example prints simulation metrics for Unitree G1 and three SJ-Bruce load cases. The metrics describe these simulations. The paper and project video document the physical experiments.

## Repository contents

| Path | Contents |
| --- | --- |
| [`dcm_tvdw/`](dcm_tvdw/) | DCM propagation and capture bounds, gait optimization, variable-height stabilization, swing trajectories, and reduced-order simulation from the thesis code archive. |
| [`bruce_experiments/bruce-op-overlay/`](bruce_experiments/bruce-op-overlay/) | Archived BRUCE-OP 0.0.3 walking source for the SJ-Bruce experiments, including footstep planning, whole-body control, keyboard commands, and gait parameters. |
| [`bruce_experiments/matlab/`](bruce_experiments/matlab/) | MATLAB plotting and curve-fit scripts from the SJ-Bruce experiment archive. `analysis5.m`, `analysis5_com.m`, and `analysis5_stride.m` embed their inputs. The other scripts use recorded trial variables such as `suc`, `failed`, `joint`, `trag`, and `woodstep`. `analysis2.m` requires MATLAB spline functions. |
| [`bruce_experiments/gazebo/`](bruce_experiments/gazebo/) | Wooden-board model definitions extracted from the `complex.world` and `obstacle.world` research scenes. To reuse one in Gazebo Classic, copy its `<model>` element into the target scene's `<world>` element. |

## Use the BRUCE-OP walking source

The four walking modules are distributed under the archived BRUCE-OP GPLv3 terms. Copy the modules from `bruce_experiments/bruce-op-overlay/Play/Walking/` into the matching `Play/Walking/` directory of a separate, compatible BRUCE-OP 0.0.3 runtime checkout. The checkout supplies the Linux process and shared-memory components, robot model, and simulator or hardware interfaces. The archived configuration selects simulation with `sim = True` in `walking_macros.py`. Follow the platform setup for your checkout. [Overlay notices and dependencies](bruce_experiments/bruce-op-overlay/NOTICE.md) · [BRUCE platform documentation](https://wiki.bruce-op.com/)

The MATLAB workspace variables for recorded trials and the full Gazebo scenes are separate from this code release.

## Citation

```bibtex
@article{luo2025dcm,
  title   = {DCM-Based Dynamic Stable Walking under Terrain-Induced Time-Varying Disturbances for Humanoid Robots},
  author  = {Luo, Yan and Liu, Chao and Wu, Jianhua and Xiong, Zhenhua and Ding, Han},
  journal = {Science China Technological Sciences},
  year    = {2025},
  volume  = {68},
  number  = {4},
  pages   = {1420301},
  doi     = {10.1007/s11431-024-2872-7}
}
```
