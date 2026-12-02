# SPDX-License-Identifier: MIT
"""Project-owned Arduino and ESP32 implementations of the selected port callbacks."""
from __future__ import annotations

from copy import deepcopy
from typing import Any

from .core_config import CORE_DEFAULTS, core_needs_read
from .trace_config import trace_callbacks

GENERIC = "generic"
BOARDS = {GENERIC: "Generic (write the functions yourself)", "arduino": "Arduino",
          "esp32_arduino": "ESP32 (Arduino)"}


def board_of(project: dict[str, Any]) -> str:
    port = project.get("port")
    board = port.get("board") if isinstance(port, dict) else None
    return board if isinstance(board, str) and board in BOARDS else GENERIC


def apply_board_defaults(project: dict[str, Any], profile: str, board: str) -> None:
    """Fill the board's names while preserving user bindings and schema errors."""
    if board == GENERIC:
        return
    settings = project["profiles"][profile]
    if not isinstance(settings, dict):
        return
    bindings = project.setdefault("bindings", {})
    if isinstance(bindings, dict):
        for key, name in (("clock", "kymo_port_clock_ms"), ("sample", "kymo_port_sample"),
                          ("write", "kymo_port_write")):
            if bindings.get(key, "") == "":
                bindings[key] = name
        if isinstance(bindings.get("write_borrows_buffer", False), bool):
            bindings["write_borrows_buffer"] = False
    core_mode = settings.get("integration") == "core"
    if core_mode:
        core = settings.setdefault("core", {})
        if isinstance(core, dict):
            if core.get("write", "") == "":
                core["write"] = CORE_DEFAULTS["write"]
            features = settings.get("features")
            if isinstance(features, dict) and core_needs_read(features) and core.get("read", "") == "":
                core["read"] = "kymo_port_core_read"
            if isinstance(core.get("write_borrows_buffer", False), bool):
                core["write_borrows_buffer"] = False
    trace = settings.setdefault("trace", {})
    if not isinstance(trace, dict):
        return
    for key in ("bindings", "clock", "session", "transport"):
        if not isinstance(trace.get(key, {}), dict):
            return
    defaults = {"clock": "kymo_port_trace_clock", "session_id": "kymo_port_session_id"}
    if not core_mode:
        defaults["trace_write"] = "kymo_port_trace_write"
    if board == "esp32_arduino":
        defaults.update(core_id="kymo_port_core_id", critical_enter="kymo_port_critical_enter",
                        critical_exit="kymo_port_critical_exit")
    callbacks = trace_callbacks(trace)
    for key, name in defaults.items():
        if trace.get("bindings", {}).get(key, "") == "" and not callbacks.get(key):
            trace.setdefault("bindings", {})[key] = name
    trace_port = trace.setdefault("port", {})
    if isinstance(trace_port, dict):
        trace_port.setdefault("core_count", 2 if board == "esp32_arduino" else 1)
    clock = trace.setdefault("clock", {})
    frequency = clock.get("frequency_hz", 1)
    if type(frequency) is int and 1 <= frequency <= 0xffffffffffffffff:
        clock["frequency_hz"] = 1000000
    width = clock.get("counter_bits", 64)
    if type(width) is int and width in (32, 64):
        clock["counter_bits"] = 64 if board == "esp32_arduino" else 32
    transport = trace.setdefault("transport", {})
    if isinstance(transport.get("write_borrows_buffer", False), bool):
        transport["write_borrows_buffer"] = False


def project_with_board_defaults(project: dict[str, Any]) -> dict[str, Any]:
    """Resolve a JSON board selection just like the editor, without changing the saved project."""
    board = board_of(project)
    if board == GENERIC or not isinstance(project.get("profiles"), dict):
        return project
    result = dict(project, profiles=deepcopy(project["profiles"]),
                  bindings=deepcopy(project.get("bindings", {})))
    for profile in result["profiles"]:
        apply_board_defaults(result, profile, board)
    return result


def board_includes(board: str, trace_guard: str | None, lock: bool) -> list[str]:
    lines = ["#include <Arduino.h>", "", "/**", " * KYMO_PORT_SERIAL",
             " * @brief Serial port used for bounded I/O. Select the port before building.", " */",
             "#ifndef KYMO_PORT_SERIAL", "#define KYMO_PORT_SERIAL Serial",
             "#endif", ""]
    if board == "esp32_arduino" and trace_guard:
        lines += [f"#if {trace_guard}", "#include <esp_random.h>", "#include <esp_timer.h>",
                  "#include <freertos/FreeRTOS.h>", "#include <freertos/task.h>"]
        if lock:
            lines += ["", "static portMUX_TYPE kymo_generated_portLock = portMUX_INITIALIZER_UNLOCKED;"]
        lines += ["#endif", ""]
    return lines


def board_body(role: str, board: str) -> list[str]:
    """Statements for a callback declared by the common port renderer."""
    esp32 = board == "esp32_arduino"
    if role in ("write", "write_bytes"):
        count_type = "uint8_t" if role == "write" else "size_t"
        return ["(void)pContext;", "const int room = KYMO_PORT_SERIAL.availableForWrite();",
                "const size_t spaceBytes = room > 0 ? static_cast<size_t>(room) : 0u;",
                "const size_t count = byteCount < spaceBytes ? byteCount : spaceBytes;",
                f"{count_type} writtenBytes = 0u;",
                "if (pBytesAv != nullptr && count > 0u)", "{",
                f"    writtenBytes = static_cast<{count_type}>(KYMO_PORT_SERIAL.write(pBytesAv, count));",
                "}", "return writtenBytes;"]
    if role == "read":
        return ["(void)pContext;", "size_t readBytes = 0u;", "int value = 0;",
                "while (pBytesAv != nullptr && readBytes < bufferSizeBytes && value >= 0)", "{",
                "    value = KYMO_PORT_SERIAL.read();", "    if (value >= 0)", "    {",
                "        pBytesAv[readBytes] = static_cast<uint8_t>(value);", "        ++readBytes;",
                "    }", "}", "return readBytes;"]
    if role == "session_id":
        lines = ["const uint8_t wordBits = 32u;"]
        if esp32:
            lines += ["const uint64_t highWord = esp_random();", "const uint32_t lowWord = esp_random();"]
        else:
            lines += ["const uint8_t seedAnalogInput = 0u;", "const uint8_t seedShiftBits = 16u;",
                      "static bool isSeeded = false;", "if (isSeeded == false)", "{",
                      "    const uint32_t analogSeed = static_cast<uint32_t>(analogRead(seedAnalogInput));",
                      "    randomSeed((analogSeed << seedShiftBits) ^ micros());", "    isSeeded = true;", "}",
                      "const uint64_t highWord = static_cast<uint32_t>(random(INT32_MAX));",
                      "const uint32_t lowWord = static_cast<uint32_t>(random(INT32_MAX));"]
        return lines + ["uint64_t sessionId = (highWord << wordBits) | lowWord;",
                        "if (sessionId == 0u)", "{", "    sessionId = 1u;", "}", "return sessionId;"]
    tick_counter = "esp_timer_get_time()" if esp32 else "micros()"
    bodies = {
        "clock": ["const uint32_t timeMs = static_cast<uint32_t>(millis());", "return timeMs;"],
        "sample": ["(void)channelId;", "(void)pSample;", "uint8_t hasSample = 0u;",
                   "/* TODO: Fill pSample for the channel and set hasSample to 1u. */", "return hasSample;"],
        "busy": ["return 0u;"],
        "service": [],
        "trace_clock": [f"const uint64_t ticks = static_cast<uint64_t>({tick_counter});",
                        "return ticks;"],
        "core_id": (["#if KYMO_TRACE_CORE_COUNT > 1", "const uint8_t coreId = static_cast<uint8_t>(xPortGetCoreID());",
                     "#else", "const uint8_t coreId = 0u;", "#endif", "return coreId;"] if esp32 else ["return 0u;"]),
        "current_context": (["const uint32_t contextId = static_cast<uint32_t>(",
                             "    reinterpret_cast<uintptr_t>(xTaskGetCurrentTaskHandle()));", "return contextId;"]
                            if esp32 else ["return 0u;"]),
        "critical_enter": ["portENTER_CRITICAL_SAFE(&kymo_generated_portLock);" if esp32 else "noInterrupts();"],
        "critical_exit": ["portEXIT_CRITICAL_SAFE(&kymo_generated_portLock);" if esp32 else "interrupts();"],
    }
    return ["(void)pContext;", *bodies[role]]
