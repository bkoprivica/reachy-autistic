from __future__ import annotations

from dataclasses import dataclass
from typing import Callable, Dict, List, Optional, Tuple
import math
import random

import numpy as np


ActivationFn = Callable[[float], float]


def _relu(x: float) -> float:
    return x if x > 0.0 else 0.0


def _tanh(x: float) -> float:
    return math.tanh(x)


def _sigmoid(x: float) -> float:
    # numerically stable sigmoid
    if x >= 0:
        z = math.exp(-x)
        return 1.0 / (1.0 + z)
    z = math.exp(x)
    return z / (1.0 + z)


_ACTIVATIONS: Dict[str, ActivationFn] = {
    "identity": lambda x: x,
    "relu": _relu,
    "tanh": _tanh,
    "sigmoid": _sigmoid,
}


@dataclass(frozen=True)
class HormoneSpec:
    """
    One hormone node in an Artificial Hormone System.

    Update rule (per discrete step):
      h_t = clamp(
              h_{t-1} * decay
            + leak
            + external_input
            + sum_edges(weight * activation(source_delayed))
            + noise
          )

    Notes:
    - decay in (0, 1] is per-step retention.
    - leak is a constant baseline injection.
    - noise is Gaussian, with sigma per step.
    """
    name: str
    baseline: float = 0.0
    decay: float = 0.95
    leak: float = 0.0
    noise_sigma: float = 0.0
    min_value: float = 0.0
    max_value: float = 1.0


@dataclass(frozen=True)
class EdgeSpec:
    """
    Directed influence between hormones, with an optional delay.

    delay_steps = 0 means instantaneous (within the same discrete step, using previous value).
    In practice, we implement delay by buffering source values and reading an older sample.
    """
    source: str
    target: str
    weight: float
    delay_steps: int = 0
    activation: str = "identity"


class AHSNetwork:
    """
    Minimal Artificial Hormone System (AHS) network:
    - nodes: HormoneSpec with internal value
    - edges: delayed propagation, excitatory or inhibitory
    - stimuli: external inputs injected per hormone name (or per configured alias)

    Designed to be:
    - deterministic when seeded (except noise)
    - safe: clamped outputs
    - easy to inspect and log
    """

    def __init__(
        self,
        nodes: List[HormoneSpec],
        edges: List[EdgeSpec],
        *,
        base_dt_s: float = 0.1,
        rng_seed: Optional[int] = None,
    ) -> None:
        if base_dt_s <= 0:
            raise ValueError("base_dt_s must be > 0")

        self.base_dt_s = float(base_dt_s)
        self._rng = random.Random(rng_seed)

        self.nodes: Dict[str, HormoneSpec] = {n.name: n for n in nodes}
        if len(self.nodes) != len(nodes):
            raise ValueError("Duplicate hormone names detected")

        self.edges: List[EdgeSpec] = edges[:]

        # current values
        self.values: Dict[str, float] = {name: spec.baseline for name, spec in self.nodes.items()}

        # ring buffers per edge for delayed propagation
        # buffer length is delay_steps + 1, we push current source at each step, read oldest.
        self._edge_buffers: List[List[float]] = []
        for e in self.edges:
            if e.source not in self.nodes:
                raise ValueError(f"Edge source '{e.source}' not in nodes")
            if e.target not in self.nodes:
                raise ValueError(f"Edge target '{e.target}' not in nodes")
            if e.delay_steps < 0:
                raise ValueError("delay_steps must be >= 0")
            self._edge_buffers.append([self.values[e.source]] * (e.delay_steps + 1))

    def reset(self) -> None:
        for name, spec in self.nodes.items():
            self.values[name] = spec.baseline
        for idx, e in enumerate(self.edges):
            self._edge_buffers[idx] = [self.values[e.source]] * (e.delay_steps + 1)

    def state(self) -> Dict[str, float]:
        return dict(self.values)

    def _decay_for_dt(self, decay_per_base_step: float, dt_s: float) -> float:
        """
        Convert a per-base-step decay to an equivalent decay for dt_s.
        If dt_s == base_dt_s -> same decay.
        """
        if decay_per_base_step <= 0.0 or decay_per_base_step > 1.0:
            # still allow 1.0 (no decay), and reject invalid
            raise ValueError("decay must be in (0, 1]")
        ratio = dt_s / self.base_dt_s
        return decay_per_base_step ** ratio

    def step(self, stimuli: Optional[Dict[str, float]] = None, *, dt_s: Optional[float] = None) -> Dict[str, float]:
        """
        Advance the hormone network by one step.

        stimuli:
          Dict of external inputs. Keys are hormone names. Values are typically 0..1.
          Inputs are added before clamping.

        dt_s:
          Override step duration. This rescales decay to preserve time constants.
        """
        if stimuli is None:
            stimuli = {}
        dt_s = self.base_dt_s if dt_s is None else float(dt_s)
        if dt_s <= 0:
            raise ValueError("dt_s must be > 0")

        prev = dict(self.values)

        # update delay buffers with previous source values, so edges read delayed prev states
        for idx, e in enumerate(self.edges):
            buf = self._edge_buffers[idx]
            buf.pop(0)
            buf.append(prev[e.source])
            self._edge_buffers[idx] = buf

        # accumulate edge contributions per target
        edge_sum: Dict[str, float] = {name: 0.0 for name in self.nodes.keys()}
        for idx, e in enumerate(self.edges):
            activation = _ACTIVATIONS.get(e.activation)
            if activation is None:
                raise ValueError(f"Unknown activation '{e.activation}' for edge {e.source}->{e.target}")
            delayed_source_value = self._edge_buffers[idx][0]
            edge_sum[e.target] += e.weight * activation(delayed_source_value)

        # compute new values
        for name, spec in self.nodes.items():
            decay = self._decay_for_dt(spec.decay, dt_s)
            ext = float(stimuli.get(name, 0.0))

            noise = 0.0
            if spec.noise_sigma > 0.0:
                # Gaussian via numpy using deterministic per-step seed derived from RNG
                # This keeps numpy out of global RNG state.
                seed = self._rng.randint(0, 2**32 - 1)
                rs = np.random.RandomState(seed)
                noise = float(rs.normal(0.0, spec.noise_sigma))

            v = prev[name] * decay + spec.leak + ext + edge_sum[name] + noise
            v = float(np.clip(v, spec.min_value, spec.max_value))
            self.values[name] = v

        return self.state()

    @staticmethod
    def from_simple_defaults(*, base_dt_s: float = 0.1, rng_seed: Optional[int] = 7) -> "AHSNetwork":
        """
        A ready-to-use AHS network with four hormones:
          - arousal: rises with stimulus, inhibited by calm
          - curiosity: rises with stimulus, slightly inhibited by overwhelm
          - overwhelm: rises when arousal is high, inhibits motion
          - calm: rises slowly, inhibited by arousal, helps recovery

        This is not intended to be biologically accurate.
        It is intended to be a simple, inspectable, stable control substrate.
        """
        nodes = [
            HormoneSpec("arousal", baseline=0.05, decay=0.93, leak=0.0, noise_sigma=0.01),
            HormoneSpec("curiosity", baseline=0.05, decay=0.95, leak=0.0, noise_sigma=0.01),
            HormoneSpec("overwhelm", baseline=0.0, decay=0.97, leak=0.0, noise_sigma=0.0),
            HormoneSpec("calm", baseline=0.15, decay=0.98, leak=0.005, noise_sigma=0.0),
        ]
        edges = [
            # calm inhibits arousal
            EdgeSpec("calm", "arousal", weight=-0.25, delay_steps=2, activation="identity"),
            # arousal feeds overwhelm (rectified)
            EdgeSpec("arousal", "overwhelm", weight=0.60, delay_steps=1, activation="relu"),
            # overwhelm inhibits curiosity a bit
            EdgeSpec("overwhelm", "curiosity", weight=-0.15, delay_steps=1, activation="identity"),
            # arousal inhibits calm (recovery is harder when aroused)
            EdgeSpec("arousal", "calm", weight=-0.10, delay_steps=1, activation="identity"),
        ]
        return AHSNetwork(nodes=nodes, edges=edges, base_dt_s=base_dt_s, rng_seed=rng_seed)
