# apt.py
# SushiHub - https://github.com/SushiSystems/SushiHub
# Copyright (c) 2026-present Mustafa Garip & Sushi Systems
# Licensed under the Apache License 2.0. See LICENSE.
"""Re-export of :mod:`sushicore.provision.system` and its oneAPI repository step."""

from __future__ import annotations

from sushicore.provision.intel_oneapi_repo import ensure_intel_oneapi_repo  # noqa: F401
from sushicore.provision.system import (  # noqa: F401
    USER_AGENT,
    is_root,
    os_release,
    sudo_bash,
)
