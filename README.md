# Reach Autistic
Hormonal co-regulation loops for Reachy Mini (simulation, Lite, Wireless).

This is a small, runnable research prototype: an Artificial Hormone System (AHS) layer that continuously modulates Reachy Mini’s behavior based on sensory stimuli and internal drive variables (arousal, curiosity, overwhelm, calm). The point is not to diagnose autism or replace therapy. The point is to demonstrate a concrete, embodied mechanism for bridging perception, emotion-like state, and action selection, in a way that a developer can run in Reachy Mini simulation.

## What you get
- A minimal AHS hormone network with decay, leakage, noise, delayed propagation, and inhibitory or excitatory edges
- A Reachy Mini adapter that talks to the local daemon (simulation or Lite) through the official `reachy_mini` Python SDK
- Three runnable examples that show why hormones are useful:
  1. Bursty stimulus: the robot ramps up, then automatically self-stabilizes instead of jittering
  2. Keyboard-triggered startle: repeated triggers build overwhelm and force calming behavior
  3. Shared attention (synthetic target): the robot smoothly tracks a moving point of interest while regulating its own motion speed

## Why hormonal computing is a good fit
Hormones are slow, global modulators. They sit between perception and action and change thresholds and gains. In many AHS designs, hormones implement:
- homeostasis (keep internal variables in safe ranges)
- urgency and salience (what deserves attention now)
- inhibition under overload (reduce actuation when unstable)

Reachy Mini is a good match because it has expressive actuators (head, body yaw, antennas, voice) and a daemon-based software stack that is identical across simulation and the real robot.

## Quickstart (simulation)
1) Create a virtual environment:
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -U pip
```

2) Install dependencies:
```bash
pip install -e ".[sim]"
```

3) Run the Reachy Mini daemon in simulation:
```bash
reachy-mini-daemon --sim --scene empty
```

4) Run an example:
```bash
python examples/01_sim_bursty_stimulus.py
```

## Quickstart (Lite over USB)
1) Install the base dependencies:
```bash
pip install -e ".[lite]"
```

2) Start the daemon (auto-detect serial):
```bash
reachy-mini-daemon
```

If auto-detect fails, specify the serial port:
```bash
reachy-mini-daemon -p /dev/ttyACM0
```

3) Run any example.

## Quickstart (Wireless)
The wireless version runs the daemon on the embedded Raspberry Pi. The simplest and most reliable way to develop is:
- SSH into the robot and run the example code on the Pi, so `ReachyMini()` connects to localhost by default.

If you want to connect from your laptop over Wi-Fi, start the daemon with `--no-localhost-only` on the robot and then adapt `REACHY_MINI_BASE_URL` in the examples.

## Can a small machine run simulation
Simulation uses MuJoCo through `reachy-mini[mujoco]`.
A low-power machine can struggle if you try to render a real-time window. Run `--scene empty` and keep the loop rate modest (the examples default to 10 Hz). If MuJoCo fails due to graphics drivers, use a more capable machine for sim, or run against a real Reachy Mini Lite (which does not require MuJoCo).

## Repo layout
```text
reachy-autistic/
  examples/
  src/reachy_autistic/
    hardware/
    hormones/
    policy/
  tests/
```

## License
Apache 2.0. See LICENSE.
