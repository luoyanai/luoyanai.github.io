# BRUCE-OP walking source

The four files in `Play/Walking/` come from the archived BRUCE-OP 0.0.3 research checkout used for the SJ-Bruce experiments. Each retains the original notice, Copyright 2023 Westwood Robotics Corporation. The research checkout includes local gait and simulation adaptations dated December 2023 in the archive. The files are reproduced byte for byte from that snapshot.

The archived BRUCE-OP README states that the work in that repository is under GNU General Public License version 3. The accompanying [GPLv3 license](LICENSE) is preserved verbatim and applies to this overlay. For current platform distributions, see [Westwood Robotics BRUCE-OP](https://github.com/Westwood-Robotics/BRUCE-OP).

## Runtime dependencies

Use a compatible BRUCE-OP 0.0.3 checkout on Linux. These source modules use its `Settings`, `Startups`, `Util`, `Play.initialize`, and `Library` components, including shared memory, ahead-of-time compiled kinematics, and the Gazebo bridge for simulation. The walking modules also import NumPy, SciPy, OSQP, and termcolor. Use the platform checkout's dependency versions and setup. Physical trials additionally use the robot's configured actuation and sensing interfaces.
