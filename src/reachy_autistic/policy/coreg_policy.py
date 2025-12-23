from __future__ import annotations

from dataclasses import dataclass
from typing import Dict, Optional


@dataclass(frozen=True)
class ActionCommand:
    """
    Output of the policy. This is deliberately small and actuator-agnostic.
    """
    head_yaw_deg: float = 0.0
    head_pitch_deg: float = 0.0
    head_roll_deg: float = 0.0
    head_z_mm: float = 0.0
    duration_s: float = 0.8

    antenna_mode: str = "neutral"  # neutral|wiggle|happy|sad
    speak: str = ""


class CoRegulationPolicy:
    """
    Heuristic co-regulation policy:
    - Use hormones as a slow state that modulates gains and thresholds.
    - Under overwhelm, slow down and shift to calming patterns.
    - Under moderate arousal and curiosity, orient attention toward stimulus direction.

    This is not learning. It is a minimal demo that makes the value of hormones visible.
    """

    def __init__(self, *, yaw_max_deg: float = 30.0) -> None:
        self.yaw_max_deg = float(max(5.0, min(60.0, yaw_max_deg)))

    def decide(self, hormones: Dict[str, float], aux: Dict[str, float]) -> ActionCommand:
        arousal = float(hormones.get("arousal", 0.0))
        curiosity = float(hormones.get("curiosity", 0.0))
        overwhelm = float(hormones.get("overwhelm", 0.0))
        calm = float(hormones.get("calm", 0.0))
        direction = float(aux.get("direction", 0.0))
        intensity = float(aux.get("intensity", 0.0))

        # Motion speed reduction under overwhelm
        # Lower duration means faster motion, higher duration means slower motion.
        duration = 0.5 + 1.2 * overwhelm
        duration = float(max(0.2, min(2.0, duration)))

        if overwhelm > 0.65:
            # calming: slight downward pitch and very small roll
            return ActionCommand(
                head_yaw_deg=0.0,
                head_pitch_deg=-8.0,
                head_roll_deg=5.0 * (0.2 - calm),  # tends toward 0 as calm rises
                head_z_mm=2.0,
                duration_s=duration,
                antenna_mode="sad",
                speak="",
            )

        # attention mode when stimulus is meaningful
        eager = (0.7 * arousal + 0.6 * curiosity) * (1.0 - 0.7 * overwhelm)
        if eager > 0.28 and intensity > 0.15:
            yaw = direction * self.yaw_max_deg * (0.4 + 0.8 * eager)
            pitch = -2.0 + 6.0 * (curiosity - 0.2)
            roll = 8.0 * (arousal - 0.2)

            return ActionCommand(
                head_yaw_deg=float(max(-self.yaw_max_deg, min(self.yaw_max_deg, yaw))),
                head_pitch_deg=float(max(-15.0, min(15.0, pitch))),
                head_roll_deg=float(max(-20.0, min(20.0, roll))),
                head_z_mm=2.0 * eager,
                duration_s=duration,
                antenna_mode="wiggle" if eager > 0.55 else "happy",
                speak="",
            )

        # idle: slowly center
        return ActionCommand(
            head_yaw_deg=0.0,
            head_pitch_deg=0.0,
            head_roll_deg=0.0,
            head_z_mm=0.0,
            duration_s=1.0,
            antenna_mode="neutral",
            speak="",
        )

    def internal_inputs(self, hormones: Dict[str, float], action: ActionCommand) -> Dict[str, float]:
        """
        Internal injections representing self-regulation mechanisms.
        This is how the policy can push the hormone network toward calm when calming behavior is active.

        Returned keys must be hormone names.
        """
        overwhelm = float(hormones.get("overwhelm", 0.0))

        if action.antenna_mode == "sad" or overwhelm > 0.65:
            # Add calm slowly; reduce arousal slightly.
            return {
                "calm": 0.02,
                "arousal": -0.01,
            }
        return {}
