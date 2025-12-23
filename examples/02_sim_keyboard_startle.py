#!/usr/bin/env python3
from __future__ import annotations

import argparse
import os

from reachy_autistic.hormones.stimuli import KeyboardPulseStimulus
from reachy_autistic.app.runner import run, RunnerConfig
from reachy_autistic.hardware.reachy_adapter import ReachyAdapter


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Reachy Autistic demo 02: press 's' to inject startle pulses, 'q' to quit"
    )
    parser.add_argument("--duration", type=float, default=60.0)
    parser.add_argument("--dt", type=float, default=0.1)
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--base-url", type=str, default=os.environ.get("REACHY_MINI_BASE_URL", "http://localhost:8000"))
    args = parser.parse_args()

    adapter = ReachyAdapter(base_url=args.base_url)

    with KeyboardPulseStimulus() as stim:
        def stimulus_fn(t: float):
            return stim.sample(t)

        run(
            stimulus_fn,
            adapter=adapter,
            config=RunnerConfig(dt_s=args.dt, duration_s=args.duration, dry_run=args.dry_run),
        )


if __name__ == "__main__":
    main()
