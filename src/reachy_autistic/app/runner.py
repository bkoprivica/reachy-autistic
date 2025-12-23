from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Dict, Tuple, Optional
import time

from reachy_autistic.hormones.network import AHSNetwork
from reachy_autistic.policy.coreg_policy import CoRegulationPolicy, ActionCommand
from reachy_autistic.hardware.reachy_adapter import ReachyAdapter


StimulusSample = Tuple[Dict[str, float], Dict[str, float]]
StimulusFn = Callable[[float], StimulusSample]


@dataclass
class RunnerConfig:
    dt_s: float = 0.1
    duration_s: float = 30.0
    dry_run: bool = False  # when True, do not actuate, only log


class AsciiMonitor:
    def __init__(self) -> None:
        self._last_print_t = 0.0

    def _bar(self, x: float, width: int = 20) -> str:
        x = max(0.0, min(1.0, float(x)))
        n = int(round(x * width))
        return "[" + ("#" * n) + (" " * (width - n)) + "]"

    def maybe_print(self, t: float, hormones: Dict[str, float], aux: Dict[str, float]) -> None:
        # print at 5 Hz
        if t - self._last_print_t < 0.2:
            return
        self._last_print_t = t

        a = hormones.get("arousal", 0.0)
        c = hormones.get("curiosity", 0.0)
        o = hormones.get("overwhelm", 0.0)
        k = hormones.get("calm", 0.0)
        intensity = aux.get("intensity", 0.0)
        direction = aux.get("direction", 0.0)

        print(
            f"t={t:5.1f}s  stim={intensity:0.2f} dir={direction:+0.2f}  "
            f"arousal {self._bar(a)} {a:0.2f}  "
            f"curiosity {self._bar(c)} {c:0.2f}  "
            f"overwhelm {self._bar(o)} {o:0.2f}  "
            f"calm {self._bar(k)} {k:0.2f}"
        )


def apply_action(adapter: ReachyAdapter, action: ActionCommand) -> None:
    if action.antenna_mode == "wiggle":
        adapter.antennas_wiggle()
    elif action.antenna_mode == "happy":
        adapter.antennas_happy()
    elif action.antenna_mode == "sad":
        adapter.antennas_sad()

    adapter.head_goto(
        yaw_deg=action.head_yaw_deg,
        pitch_deg=action.head_pitch_deg,
        roll_deg=action.head_roll_deg,
        z_mm=action.head_z_mm,
        duration_s=action.duration_s,
    )

    if action.speak:
        adapter.say(action.speak)


def run(
    stimulus_fn: StimulusFn,
    *,
    network: Optional[AHSNetwork] = None,
    policy: Optional[CoRegulationPolicy] = None,
    adapter: Optional[ReachyAdapter] = None,
    config: Optional[RunnerConfig] = None,
) -> None:
    network = network or AHSNetwork.from_simple_defaults(base_dt_s=0.1, rng_seed=7)
    policy = policy or CoRegulationPolicy()
    adapter = adapter or ReachyAdapter()
    config = config or RunnerConfig()

    monitor = AsciiMonitor()

    if not config.dry_run:
        adapter.connect()

    t0 = time.time()
    t = 0.0

    try:
        while t < config.duration_s:
            t = time.time() - t0

            stimuli, aux = stimulus_fn(t)

            # Step network once from external stimuli
            hormones = network.step(stimuli, dt_s=config.dt_s)

            # Choose action based on hormone state
            action = policy.decide(hormones, aux)

            # Internal injections (self-regulation) applied in the next step
            internal = policy.internal_inputs(hormones, action)
            if internal:
                # merge internal into the next step immediately to make the effect visible
                merged = dict(stimuli)
                for k, v in internal.items():
                    merged[k] = merged.get(k, 0.0) + float(v)
                hormones = network.step(merged, dt_s=config.dt_s)

            monitor.maybe_print(t, hormones, aux)

            if not config.dry_run:
                apply_action(adapter, action)

            time.sleep(config.dt_s)

    finally:
        if not config.dry_run:
            adapter.disconnect()
