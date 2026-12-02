# toolchains.py
# SushiHub - https://github.com/SushiSystems/SushiHub
# Copyright (c) 2026-present Mustafa Garip & Sushi Systems
# Licensed under the Apache License 2.0. See LICENSE.
"""Re-export of :mod:`sushicore.provision.toolchains`; the implementation moved to sushicore."""

from __future__ import annotations

from sushicore.provision.toolchains.adaptivecpp import install_adaptivecpp  # noqa: F401
from sushicore.provision.toolchains.intel_llvm import install_intel_llvm  # noqa: F401
