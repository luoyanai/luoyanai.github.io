# UR5 visual servoing demo

This project contains the MuJoCo simulation and ModernGL renderer behind the UR5 workpiece-alignment demo associated with *Image Foreground Segmentation Based on Small Data Set for Visual Servo Applications* (IEEE/ASME AIM 2023). The reconstruction uses a nominal classic UR5, an assumed tool mounting, and a pinhole camera. It projects idealized landmarks on the workpiece and uses the resulting image error in a feedback controller. The AIM paper describes the separate foreground-segmentation and feature-matching experiments. [Watch the website demo](https://luoyanai.github.io/projects/visual-servo/).


To check out only this project from GitHub, run:

```sh
git clone --depth 1 --filter=blob:none --sparse https://github.com/luoyanai/luoyanai.github.io.git yan-luo-research
cd yan-luo-research
git sparse-checkout set code/aim-ur5-visual-servo
cd code/aim-ur5-visual-servo
```

## Run the demo

Use Python 3.10 or newer. Rendering needs an OpenGL 3.3 context. Movie encoding also needs FFmpeg on your PATH with the libx264 encoder.

```sh
python -m pip install -r requirements.txt
python ur5-revision/dynamics/simulate.py
python ur5-photo/render/render.py --preview
```

The simulation runs at 600 Hz and saves 480 trajectory samples, camera observations, and validation metrics under `ur5-revision/dynamics/`. The preview command saves four views and a contact sheet under `ur5-photo/render/`. To encode all 480 samples into a 16-second, 1080p video, run the following command.

```sh
python ur5-photo/render/render.py --movie
```

On Linux systems with an EGL driver, set `UR5_GL_BACKEND=egl` if the default OpenGL context is unavailable. The first render generates a lighting cache and a workpiece mesh cache locally.

## Source layout

| Path | Purpose |
| --- | --- |
| `ur5-revision/dynamics/simulate.py` | Nominal dynamics, pinhole projection, inverse dynamics control, and trajectory checks |
| `ur5-revision/dynamics/ur5_sim.xml` | Portable MuJoCo scene generated from the classic UR5 model |
| `ur5-revision/model/` | Nominal UR5 description, collision meshes, and model provenance |
| `ur5-photo/render/render.py` | Final renderer, camera views, target and current contours, and video encoding |
| `ur5-photo/geometry/`, `ur5-photo/lab/`, `ur5-photo/shading/` | Arm surfaces, workcell geometry, and lighting |

## Render assets

The public demo uses procedural lighting, a rendered 3D backdrop, and a nominal workpiece outline. These substitutions change the appearance of the published video while preserving the simulated motion and visual feedback. The renderer can also read the optional, locally supplied `background.png`, `figure-4.png`, `fig3b.jpg`, and `metal.png` under `ur5-photo/assets/`. Supported Blender studio lights are `interior.exr` and `studio.exr` under `ur5-photo/assets/studio-lights/`. Optional assets and generated outputs are ignored by Git.

The nominal UR5 model and collision meshes come from the historical ROS-Industrial `ur_description` package as distributed with MATLAB Robotics System Toolbox R2023b. The original redistribution notice is in [universalRobots.rights](ur5-revision/model/universalRobots.rights), and asset details are in [provenance.json](ur5-revision/model/provenance.json). See the [upstream model repository](https://github.com/ros-industrial/universal_robot/tree/melodic-devel/ur_description) for the ROS package.

## Citation

Yan Luo, Gaoming Chen, Chao Liu, and Zhenhua Xiong, “Image Foreground Segmentation Based on Small Data Set for Visual Servo Applications,” IEEE/ASME International Conference on Advanced Intelligent Mechatronics (AIM), 2023, pp. 715–720. [DOI 10.1109/AIM46323.2023.10196269](https://doi.org/10.1109/AIM46323.2023.10196269).
