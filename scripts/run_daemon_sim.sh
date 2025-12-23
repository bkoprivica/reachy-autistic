#!/usr/bin/env bash
set -euo pipefail

# Start Reachy Mini daemon in MuJoCo simulation
# For a light scene:
#   --scene empty

reachy-mini-daemon --sim --scene empty
