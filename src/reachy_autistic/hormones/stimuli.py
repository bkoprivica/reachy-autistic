from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional, Tuple
import math
import random
import sys
import time
import select
import termios
import tty


Stimulus = Dict[str, float]


@dataclass
class BurstyStimulus:
    """
    Produces bursts of stimulus, separated by quiet periods.
    Intended to show that hormone dynamics smooth response and prevent twitching.
    """
    burst_prob_per_step: float = 0.03
    burst_duration_s: float = 1.2
    quiet_base: float = 0.05
    burst_level: float = 0.8
    jitter: float = 0.05
    rng_seed: int = 42

    def __post_init__(self) -> None:
        self._rng = random.Random(self.rng_seed)
        self._burst_until_t: float = 0.0

    def sample(self, t: float) -> Tuple[Stimulus, Dict[str, float]]:
        if t < self._burst_until_t:
            level = self.burst_level
        else:
            if self._rng.random() < self.burst_prob_per_step:
                self._burst_until_t = t + self.burst_duration_s
                level = self.burst_level
            else:
                level = self.quiet_base

        level = max(0.0, min(1.0, level + self._rng.uniform(-self.jitter, self.jitter)))

        # We inject intensity into arousal and curiosity (slightly different gains)
        stimuli = {
            "arousal": 0.65 * level,
            "curiosity": 0.50 * level,
        }
        aux = {
            "intensity": level,
            "direction": self._rng.uniform(-1.0, 1.0),  # synthetic "sound direction"
        }
        return stimuli, aux


class KeyboardPulseStimulus:
    """
    Press 's' to inject a startle pulse.
    Press 'q' to stop.
    """
    def __init__(self, pulse_level: float = 1.0, pulse_decay_s: float = 0.8) -> None:
        self.pulse_level = float(max(0.0, min(1.0, pulse_level)))
        self.pulse_decay_s = float(max(0.1, pulse_decay_s))
        self._last_pulse_t: Optional[float] = None
        self._old_term_settings = None

    def __enter__(self) -> "KeyboardPulseStimulus":
        self._old_term_settings = termios.tcgetattr(sys.stdin)
        tty.setcbreak(sys.stdin.fileno())
        return self

    def __exit__(self, exc_type, exc, tb) -> None:
        if self._old_term_settings is not None:
            termios.tcsetattr(sys.stdin, termios.TCSADRAIN, self._old_term_settings)

    def _read_key(self) -> Optional[str]:
        dr, _, _ = select.select([sys.stdin], [], [], 0)
        if dr:
            ch = sys.stdin.read(1)
            return ch
        return None

    def sample(self, t: float) -> Tuple[Stimulus, Dict[str, float]]:
        key = self._read_key()
        if key == "s":
            self._last_pulse_t = t
        if key == "q":
            raise KeyboardInterrupt

        level = 0.0
        if self._last_pulse_t is not None:
            dt = t - self._last_pulse_t
            level = self.pulse_level * math.exp(-dt / self.pulse_decay_s)

        stimuli = {
            "arousal": 0.9 * level,
            "curiosity": 0.2 * level,
        }
        aux = {
            "intensity": level,
            "direction": 0.0,
            "key": key or "",
        }
        return stimuli, aux


@dataclass
class MovingTargetStimulus:
    """
    Creates a slowly moving point-of-interest direction plus mild stimulus intensity.
    Intended to show shared-attention style smooth tracking with hormone-modulated gains.
    """
    period_s: float = 6.0
    intensity: float = 0.25

    def sample(self, t: float) -> Tuple[Stimulus, Dict[str, float]]:
        phase = (2.0 * math.pi) * (t / self.period_s)
        direction = math.sin(phase)  # -1..1
        stimuli = {
            "arousal": 0.40 * self.intensity,
            "curiosity": 0.60 * self.intensity,
        }
        aux = {
            "intensity": self.intensity,
            "direction": direction,
        }
        return stimuli, aux
