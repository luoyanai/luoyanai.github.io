import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from dcm_tvdw.platforms import BRUCE, BRUCE_LOADS_KG, G1
from dcm_tvdw.sim_walk import simulate


def main() -> None:
    cases = [simulate(G1, cmd_x=0.20), simulate(BRUCE, cmd_x=0.10, load_kg=0.0)]
    cases += [simulate(BRUCE, cmd_x=0.10, load_kg=load, seed=i + 1) for i, load in enumerate(BRUCE_LOADS_KG)]
    for row in cases:
        print(row)


if __name__ == "__main__":
    main()
