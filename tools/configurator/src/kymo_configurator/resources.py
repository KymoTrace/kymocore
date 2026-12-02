# SPDX-License-Identifier: MIT
"""Rough RAM estimate of the KymoCore parts a profile compiles in.

The figures are sizeof() of the KymoCore state objects measured on Cortex-M4
(arm-none-eabi-gcc 12.3, -Os), turned into formulas over the configured sizes. They
leave out the application's own buffers and stacks and are an estimate, not a link
map; 8-bit or 64-bit targets differ.
"""
from __future__ import annotations

from typing import Any

from .core_config import CORE_DATA_TX_BYTES, core_has_transport
from .resolution import resolve_profile
from .trace_config import trace_admin_capacity, trace_records
from .watch_config import watch_settings


def estimate_ram(project: dict[str, Any], profile: str) -> dict[str, int]:
    """Bytes per compiled-in part; empty when the profile is disabled."""
    resolved = resolve_profile(project, profile)
    features, trace = resolved["effective_features"], resolved["requested_trace"]
    parts: dict[str, int] = {}
    if not resolved["enabled"]:
        return parts
    if resolved["integration"] == "core" and core_has_transport(features, resolved["effective_trace"]):
        core = resolved["core"]
        tx_bytes = 240 if resolved["effective_trace"]["enabled"] else CORE_DATA_TX_BYTES
        parts["core_buffers"] = tx_bytes + (core["rx_buffer_bytes"] if core["read"] else 0)
    channels = max(1, len(project.get("channels", [])))
    if features.get("runtime"):
        parts["runtime"] = 72 + 4 * channels           # KymoContext: 136 B with 16 channels
    if features.get("parameters") or features.get("watch"):
        parts["control"] = 32                          # KymoControlRx
    if features.get("parameters"):
        parts["parameters"] = 64                       # KymoParamReceiver
    if features.get("watch"):
        parts["watch"] = 96 + 16 * int(watch_settings(project)["slots"])  # 224 B with 8 slots
    if features.get("memory"):
        parts["memory"] = 44                           # KymoMemory
    if resolved["effective_trace"]["enabled"]:
        buffer = trace.get("buffer", {}) if isinstance(trace.get("buffer", {}), dict) else {}
        port = trace.get("port", {}) if isinstance(trace.get("port", {}), dict) else {}
        cores = int(port.get("core_count", 1))
        events = int(buffer.get("events_per_core", 64)) * 32 * cores
        context_size = (16 + 2 * int(buffer.get("max_depth", 32)) + 3) // 4 * 4
        contexts = int(buffer.get("max_contexts", 16)) * context_size
        recorder = 40 + events + contexts + 26 * cores + 2
        if resolved["effective_trace"]["isr"]:
            recorder += cores * (2 + 8 * int(buffer.get("max_isr_nesting", 8)))
        parts["trace"] = (recorder + 7) // 8 * 8
        admin = trace_admin_capacity(trace_records(project, profile, trace))
        parts["mux"] = (332 + admin + 7) // 8 * 8 + 24  # KymoMux and its DATA slot
    return parts
