# SPDX-License-Identifier: MIT
"""Render matching project-owned port files for the active profile."""
from __future__ import annotations

from pathlib import Path
from typing import Any

from .core_config import CORE_FEATURES, core_transport_guard
from .port_boards import GENERIC, board_body, board_includes, board_of
from .resolution import resolve_profile
from .trace_config import trace_callbacks
from .validation import validate


# Public C contracts from kymo_types.h, kymo_core_plot.h and kymo_core_trace.h.
_CONTEXT = "void *pContext"
_CALLBACKS = {
    "clock": ("uint32_t", _CONTEXT, "Read the monotonic millisecond clock.", "Time in milliseconds."),
    "sample": ("uint8_t", _CONTEXT + ", uint8_t channelId, KymoSample *pSample",
               "Read one measurement for the configured channel.", "Nonzero when a sample was supplied."),
    "write": ("uint8_t", _CONTEXT + ", const uint8_t *pBytesAv, uint8_t byteCount",
              "Submit a prefix of the DATA frame without blocking.", "Number of bytes accepted."),
    "write_bytes": ("size_t", _CONTEXT + ", const uint8_t *pBytesAv, size_t byteCount",
                    "Submit a prefix of the transport frame without blocking.", "Number of bytes accepted."),
    "read": ("size_t", _CONTEXT + ", uint8_t *pBytesAv, size_t bufferSizeBytes",
             "Read available bytes without blocking.", "Number of bytes copied."),
    "busy": ("uint8_t", _CONTEXT, "Check ownership of the transmit buffer.", "Nonzero while the driver owns it."),
    "service": ("void", _CONTEXT, "Perform a bounded transport service step.", ""),
    "trace_clock": ("uint64_t", _CONTEXT, "Read the free-running trace clock.", "Raw trace ticks."),
    "session_id": ("uint64_t", "void", "Generate a new trace session identifier.", "Session identifier."),
    "core_id": ("uint8_t", _CONTEXT, "Identify the recording core.", "Recorder core index."),
    "current_context": ("uint32_t", _CONTEXT, "Identify the current trace context.", "Context identifier."),
    "critical_enter": ("void", _CONTEXT, "Enter the recorder critical section.", ""),
    "critical_exit": ("void", _CONTEXT, "Leave the recorder critical section.", ""),
}
_PARAMETERS = {
    "pContext": "[in] pContext Application callback context.",
    "channelId": "[in] channelId Configured channel identifier.",
    "pSample": "[out] pSample Destination measurement.",
    "byteCount": "[in] byteCount Available frame bytes.",
    "bufferSizeBytes": "[in] bufferSizeBytes Capacity of the receive buffer.",
}


def _callback_groups(resolved: dict[str, Any]):
    bindings = resolved["bindings"]
    features = resolved["effective_features"]
    tracing = resolved["effective_trace"]["enabled"]
    trace = resolved["requested_trace"]
    callbacks = trace_callbacks(trace)
    core_mode = resolved["integration"] == "core"
    core_guard = "KYMO_EFFECTIVE_CORE && " if core_mode else ""
    transport_guard = core_transport_guard(features, resolved["effective_trace"])
    if core_mode and transport_guard:
        core = resolved["core"]
        yield "core", f"KYMO_EFFECTIVE_CORE && ({transport_guard})", (
            ("clock", bindings.get("clock")), ("service", bindings.get("service")),
            ("write_bytes", core["write"]), ("read", core["read"]), ("busy", core["busy"]))
    if features["runtime"]:
        runtime = [("sample", bindings["sample"])]
        if not core_mode:
            runtime.extend((role, bindings.get(role)) for role in ("clock", "service"))
            if not (tracing and trace.get("transport", {}).get("mode") == "shared_v2"):
                runtime.extend((role, bindings.get(role)) for role in ("write", "busy"))
        yield "runtime", core_guard + "KYMO_EFFECTIVE_RUNTIME", runtime
    if tracing:
        roles = [("trace_clock", callbacks["clock"]), ("session_id", callbacks["session_id"])]
        roles.extend((key, callbacks.get(key)) for key in
                     ("core_id", "current_context", "critical_enter", "critical_exit"))
        if not core_mode:
            roles.extend((("write_bytes", callbacks["trace_write"]), ("busy", callbacks.get("transport_busy"))))
        yield "trace", core_guard + "KYMO_EFFECTIVE_TRACE", roles


def render_port_template(project: dict[str, Any]) -> dict[str, str]:
    errors = [f"{d.path}: {d.message}" for d in validate(project) if d.severity == "error"]
    if errors:
        raise ValueError("\n".join(errors))
    resolved = resolve_profile(project, project["active_profile"])
    board = board_of(project)
    core_mode = resolved["integration"] == "core"
    include = "kymo_generated_config.h" if core_mode else "kymo_modules.h"
    header = ["/**", " * kymo_port.h", " * @file kymo_port.h",
              " * @brief Application-owned callbacks for the selected profile.", " */", "#pragma once",
              f"#include <{include}>", "", "#ifdef __cplusplus", 'extern "C" {', "#endif", ""]
    source = ["/**", " * kymo_port.cpp", " * @file kymo_port.cpp",
              " * @brief Application-owned implementations generated once by init-port.", " */",
              '#include "kymo_port.h"', ""]
    functions = {}
    groups = list(_callback_groups(resolved))
    for feature, guard, callbacks in groups:
        if board == GENERIC:
            source.extend((f"#if {guard}", f"#error Implement the Kymo port callbacks before enabling {feature}",
                           "#endif", ""))
        for role, name in callbacks:
            if name:
                _, guards = functions.setdefault(name, (role, []))
                if guard not in guards:
                    guards.append(guard)
    if board != GENERIC and functions:
        trace_guard = next((guard for feature, guard, _ in groups if feature == "trace"), None)
        lock = any(role == "critical_enter" for role, _ in functions.values())
        source.extend(board_includes(board, trace_guard, lock))

    for name, (role, guards) in functions.items():
        result, params, description, returns = _CALLBACKS[role]
        guard = " || ".join(guards)
        declaration = f"{result} {name}({params})"
        param_names = [p.split()[-1].lstrip("*") for p in params.split(", ") if p != "void"]
        comment = ["/**", f" * {name}", f" * @brief {description}"]
        for param in param_names:
            if param == "pBytesAv":
                contract = ("[out] pBytesAv Receive buffer." if role == "read" else "[in] pBytesAv Frame bytes.")
            else:
                contract = _PARAMETERS[param]
            comment.append(f" * @param{contract}")
        if returns:
            comment.append(f" * @return {returns}")
        comment.append(" */")
        header.extend((f"#if {guard}", *comment, declaration + ";", "#endif", ""))
        body = [f"(void){p};" for p in param_names]
        if board == GENERIC:
            body.append(f"/* TODO: {description} */")
            if result != "void":
                body.append("return 0u;")
        else:
            body = board_body(role, board)
        source.extend((f"#if {guard}", *comment, f'extern "C" {declaration}', "{"))
        source.extend(line if line.startswith("#") else "    " + line for line in body)
        source.extend(("}", "#endif", ""))

    if core_mode and board == GENERIC:
        for key, _, module, config in CORE_FEATURES:
            if key in ("parameters", "memory") and resolved["effective_features"][key]:
                source.extend((f"#if KYMO_EFFECTIVE_CORE && KYMO_EFFECTIVE_{key.upper()}",
                               f"#error Define the application-owned Core {key} configuration",
                               f'extern "C" const {module}Config {config} = {{}};', "#endif", ""))
    header.extend(("#ifdef __cplusplus", "}", "#endif", ""))
    return {"kymo_port.h": "\n".join(header), "kymo_port.cpp": "\n".join(source)}


def create_port_template(project: dict[str, Any], destination: str | Path) -> Path:
    target = Path(destination).absolute()
    files = render_port_template(project)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.mkdir()
    written = []
    try:
        for name, content in files.items():
            path = target / name
            with path.open("x", encoding="utf-8", newline="\n") as stream:
                written.append(path)
                stream.write(content)
    except OSError:
        for path in written:
            path.unlink(missing_ok=True)
        target.rmdir()
        raise
    return target
