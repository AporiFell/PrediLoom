"""Reproduce the deterministic PL-02 experiments."""

import argparse
from pathlib import Path

from . import budget, constraints, cost, domain, joint


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    lock = joint.read_lock()
    for study in (joint, cost, constraints, budget):
        joint.dump(args.output, f"{study.__name__.split('.')[-1]}.json", study.run(lock))
    joint.dump(args.output, "filtering.json", domain.run())


if __name__ == "__main__":
    main()
