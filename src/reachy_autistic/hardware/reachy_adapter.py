from __future__ import annotations

from dataclasses import dataclass
from typing import Optional, Any
import inspect
import time
import urllib.request
import json

from reachy_mini import ReachyMini
from reachy_mini.utils import create_head_pose


@dataclass
class ReachyConnection:
    """
    Holds the ReachyMini SDK object and whether we entered its context manager.
    """
    robot: ReachyMini
    entered: bool


class ReachyAdapter:
    """
    Thin adapter over the official Reachy Mini Python SDK.

    Design goals:
    - work with the daemon model (sim, Lite, Wireless)
    - keep the API small and stable for examples
    - clamp motions by convention, even if the underlying SDK is permissive

    Default assumption: daemon is reachable at localhost:8000.
    """

    def __init__(self, base_url: str = "http://localhost:8000") -> None:
        self.base_url = base_url.rstrip("/")
        self._conn: Optional[ReachyConnection] = None

    def connect(self) -> None:
        if self._conn is not None:
            return

        # ReachyMini constructor signature can evolve; handle a few common patterns.
        kwargs: dict[str, Any] = {}
        sig = inspect.signature(ReachyMini.__init__)
        params = sig.parameters

        # Most installs work with no args when daemon is local.
        # If a supported parameter exists, pass the base_url.
        if "base_url" in params:
            kwargs["base_url"] = self.base_url
        elif "api_url" in params:
            kwargs["api_url"] = self.base_url
        elif "host" in params:
            # many SDKs want host without scheme
            kwargs["host"] = self.base_url.replace("http://", "").replace("https://", "")
        elif "url" in params:
            kwargs["url"] = self.base_url

        robot = ReachyMini(**kwargs) if kwargs else ReachyMini()

        # Prefer context manager when available (some SDKs use it to open/close sessions)
        entered = False
        if hasattr(robot, "__enter__") and hasattr(robot, "__exit__"):
            robot = robot.__enter__()
            entered = True

        self._conn = ReachyConnection(robot=robot, entered=entered)

    def disconnect(self) -> None:
        if self._conn is None:
            return
        robot = self._conn.robot
        if self._conn.entered:
            try:
                robot.__exit__(None, None, None)
            except Exception:
                pass
        self._conn = None

    @property
    def robot(self) -> ReachyMini:
        if self._conn is None:
            raise RuntimeError("ReachyAdapter is not connected. Call connect() first.")
        return self._conn.robot

    def api_state_full(self) -> Optional[dict]:
        """
        Read daemon state via REST. This works even if the Python SDK changes.
        Returns None if unavailable.
        """
        try:
            with urllib.request.urlopen(self.base_url + "/api/state/full", timeout=1.0) as resp:
                data = resp.read().decode("utf-8")
                return json.loads(data)
        except Exception:
            return None

    def head_goto(
        self,
        *,
        z_mm: float = 0.0,
        roll_deg: float = 0.0,
        pitch_deg: float = 0.0,
        yaw_deg: float = 0.0,
        duration_s: float = 0.8,
    ) -> None:
        """
        Move head using goto_target(head=pose, duration=...).

        z_mm:
          translation along z axis in millimeters (small values only)
        roll/pitch/yaw:
          degrees

        Motion is clamped by convention to conservative ranges.
        """
        # conservative clamps for safety
        z_mm = float(max(-15.0, min(15.0, z_mm)))
        roll_deg = float(max(-25.0, min(25.0, roll_deg)))
        pitch_deg = float(max(-20.0, min(20.0, pitch_deg)))
        yaw_deg = float(max(-35.0, min(35.0, yaw_deg)))
        duration_s = float(max(0.1, min(3.0, duration_s)))

        pose = create_head_pose(z=z_mm, roll=roll_deg, pitch=pitch_deg, yaw=yaw_deg, degrees=True, mm=True)
        self.robot.goto_target(head=pose, duration=duration_s)

    def head_center(self, *, duration_s: float = 0.8) -> None:
        pose = create_head_pose(degrees=True, mm=True)
        self.robot.goto_target(head=pose, duration=float(max(0.1, min(3.0, duration_s))))

    def antennas_happy(self) -> None:
        ants = getattr(self.robot, "antennas", None)
        if ants and hasattr(ants, "happy"):
            ants.happy()

    def antennas_sad(self) -> None:
        ants = getattr(self.robot, "antennas", None)
        if ants and hasattr(ants, "sad"):
            ants.sad()

    def antennas_wiggle(self) -> None:
        ants = getattr(self.robot, "antennas", None)
        if ants and hasattr(ants, "wiggle"):
            ants.wiggle()

    def say(self, text: str) -> None:
        """
        Speak if available. In simulation, this may be a no-op depending on configuration.
        """
        if hasattr(self.robot, "say"):
            try:
                self.robot.say(text)
            except Exception:
                pass

    def safe_pause(self, seconds: float) -> None:
        time.sleep(float(max(0.0, min(2.0, seconds))))
