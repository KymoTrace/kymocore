# SPDX-License-Identifier: MIT
"""Ready-to-build port files for Arduino boards.

``init-port`` normally writes a scaffold with TODOs. With ``port.board`` set to
one of BOARDS (other than "generic") it writes working callbacks instead:
time, sending over a serial port and, when tracing is on, the trace clock,
session ID, trace sending, core, task and critical section. Only the
measurement function stays for the user because only they know what to read.

The Arduino code ends up in the user's project; the KymoCore library itself
stays free of SDK headers.
"""
from __future__ import annotations

from typing import Any

GENERIC = "generic"
BOARDS = {GENERIC: "Generic (write the functions yourself)", "arduino": "Arduino",
          "esp32_arduino": "ESP32 (Arduino)"}

RUNTIME_DEFAULTS = {"clock": "kymo_port_clock_ms", "sample": "kymo_port_sample", "write": "kymo_port_write"}
TRACE_DEFAULTS = {"clock": "kymo_port_trace_clock", "session_id": "kymo_port_session_id",
                  "trace_write": "kymo_port_trace_write"}
ESP32_TRACE_DEFAULTS = {"core_id": "kymo_port_core_id", "critical_enter": "kymo_port_critical_enter",
                        "critical_exit": "kymo_port_critical_exit"}

_RULE = "/" + "*" * 79
_END = " " + "*" * 78 + "/"


def board_of(project: dict[str, Any]) -> str:
    port = project.get("port", {})
    board = port.get("board", GENERIC) if isinstance(port, dict) else GENERIC
    return board if board in BOARDS else GENERIC


def apply_board_defaults(project: dict[str, Any], profile: str, board: str) -> None:
    """Fill empty callback names with the generated ones and match transport and clock settings."""
    if board == GENERIC:
        return
    bindings = project.setdefault("bindings", {})
    for key, name in RUNTIME_DEFAULTS.items():
        if not bindings.get(key):
            bindings[key] = name
    bindings["write_borrows_buffer"] = False  # Serial.write() copies into its own buffer
    trace = project.setdefault("profiles", {}).setdefault(profile, {}).setdefault("trace", {})
    trace_bindings = trace.setdefault("bindings", {})
    defaults = dict(TRACE_DEFAULTS, **(ESP32_TRACE_DEFAULTS if board == "esp32_arduino" else {}))
    for key, name in defaults.items():
        if not trace_bindings.get(key):
            trace_bindings[key] = name
    clock = trace.setdefault("clock", {})
    clock["frequency_hz"] = 1000000  # micros() and esp_timer_get_time() count microseconds
    clock["counter_bits"] = 64 if board == "esp32_arduino" else 32
    trace.setdefault("transport", {})["write_borrows_buffer"] = False


def _function(name: str, doc: str, signature: str, body: list[str]) -> str:
    """One C++ function with Doxygen, the 80-column separator and one return at the end."""
    lines = [f"/** {doc} */", _RULE, f" * {name}", _END, f'extern "C" {signature.format(name=name)}', "{"]
    lines += [f"    {line}" if line else "" for line in body]
    lines.append("}")
    return "\n".join(lines) + "\n\n"


def _trace_profile(project: dict[str, Any]) -> dict[str, Any]:
    profile = project.get("profiles", {}).get(project.get("active_profile"), {})
    trace = profile.get("trace", {}) if isinstance(profile, dict) else {}
    return trace if isinstance(trace, dict) else {}


def render_board_port(project: dict[str, Any], board: str) -> dict[str, str]:
    esp32 = board == "esp32_arduino"
    title = BOARDS[board]
    b = project.get("bindings", {})
    names = {key: b.get(key) or default for key, default in RUNTIME_DEFAULTS.items()}
    busy, service = b.get("busy"), b.get("service")
    trace = _trace_profile(project)
    tb = trace.get("bindings", {}) if trace.get("enabled") else {}
    tb = tb if isinstance(tb, dict) else {}
    session = tb.get("session_id") or trace.get("session", {}).get("callback") if tb else None

    trace_functions = []  # (name, declaration, doc, body)
    if tb.get("clock"):
        value = "(uint64_t)esp_timer_get_time()" if esp32 else "(uint64_t)micros()"
        trace_functions.append((tb["clock"], "uint64_t {name}(void *user)",
                                "@brief Trace clock in microseconds (trace clock 1 MHz). @param[in] user Unused. "
                                "@return Free-running tick counter.",
                                ["(void)user;", f"return {value};"]))
    if session:
        if esp32:
            body = ["const uint64_t high = (uint64_t)esp_random();",
                    "return (high << 32) | (uint64_t)esp_random();"]
        else:
            body = ["static uint8_t seeded = 0u;",
                    "if (seeded == 0u) {",
                    "    /* An open analog pin and the start time give a different seed per boot. */",
                    "    randomSeed(((unsigned long)analogRead(0) << 16) ^ micros());",
                    "    seeded = 1u;",
                    "}",
                    "const uint64_t high = (uint64_t)(uint32_t)random();",
                    "return (high << 32) | (uint64_t)(uint32_t)random();"]
        trace_functions.append((session, "uint64_t {name}(void)",
                                "@brief New random trace session ID per boot. @return Session ID.", body))
    if tb.get("trace_write"):
        trace_functions.append((tb["trace_write"], "size_t {name}(void *user, const uint8_t *bytes, size_t length)",
                                "@brief Sends trace bytes without blocking. @param[in] user Unused. "
                                "@param[in] bytes Frame. @param[in] length Byte count. @return Accepted prefix length.",
                                ["(void)user;", "return portWrite(bytes, length);"]))
    if tb.get("transport_busy"):
        trace_functions.append((tb["transport_busy"], "uint8_t {name}(void *user)",
                                "@brief Serial copies the bytes, so the link is never busy afterwards. "
                                "@param[in] user Unused. @return 0.", ["(void)user;", "return 0u;"]))
    if tb.get("core_id"):
        value = "(uint8_t)xPortGetCoreID()" if esp32 else "0u"
        trace_functions.append((tb["core_id"], "uint8_t {name}(void *user)",
                                "@brief Core that records the event. @param[in] user Unused. @return Core number.",
                                ["(void)user;", f"return {value};"]))
    if tb.get("current_context"):
        value = ("(uint32_t)(uintptr_t)xTaskGetCurrentTaskHandle()" if esp32 else "0u")
        trace_functions.append((tb["current_context"], "uint32_t {name}(void *user)",
                                "@brief Current task as context ID (ESP32: the task handle; 0 = unknown). "
                                "@param[in] user Unused. @return Context ID.",
                                ["(void)user;", f"return {value};"]))
    if tb.get("critical_enter"):
        body = ["(void)user;", "portENTER_CRITICAL_SAFE(&portLock);"] if esp32 else ["(void)user;", "noInterrupts();"]
        trace_functions.append((tb["critical_enter"], "void {name}(void *user)",
                                "@brief Enters the trace critical section (not nestable). @param[in] user Unused.", body))
    if tb.get("critical_exit"):
        body = ["(void)user;", "portEXIT_CRITICAL_SAFE(&portLock);"] if esp32 else ["(void)user;", "interrupts();"]
        trace_functions.append((tb["critical_exit"], "void {name}(void *user)",
                                "@brief Leaves the trace critical section. @param[in] user Unused.", body))

    header = [f"/* Generated once by the KymoCore configurator for {title}; this file is yours. */",
              "#pragma once", "#include <KymoCore.h>", "#ifdef __cplusplus", 'extern "C" {', "#endif",
              f"uint32_t {names['clock']}(void *user);",
              f"uint8_t {names['sample']}(void *user, uint8_t id, KymoSample *sample);",
              f"uint8_t {names['write']}(void *user, const uint8_t *bytes, uint8_t length);"]
    if busy:
        header.append(f"uint8_t {busy}(void *user);")
    if service:
        header.append(f"void {service}(void *user);")
    if trace_functions:
        header.append("#if KYMO_EFFECTIVE_TRACE")
        header += [declaration.format(name=name) + ";" for name, declaration, _, _ in trace_functions]
        header.append("#endif")
    header += ["#ifdef __cplusplus", "}", "#endif"]

    includes = ["#include <Arduino.h>", '#include "kymo_port.h"', "#include <kymo_config.h>"]
    if esp32:
        includes += ["#include <esp_random.h>", "#include <esp_timer.h>",
                     "#include <freertos/FreeRTOS.h>", "#include <freertos/task.h>"]
    source = [f"/** @file kymo_port.cpp @brief KymoCore callbacks for {title}.",
              " * @details Generated once by the KymoCore configurator (init-port); the configurator never",
              " * overwrites it, so adapt it freely. Only the measurement function is left for you.",
              " * Call KYMO_PORT_SERIAL.begin(<baud>) in setup() before KymoCore starts sending. */",
              *includes, "",
              "#ifndef KYMO_PORT_SERIAL",
              "/** @brief Serial port KymoCore writes to; define it, e.g. as Serial1, to use another port. */",
              "#define KYMO_PORT_SERIAL Serial",
              "#endif", ""]
    if esp32 and (tb.get("critical_enter") or tb.get("critical_exit")):
        source += ["/** @brief Spinlock of the trace critical section; works from tasks and interrupts on both cores. */",
                   "static portMUX_TYPE portLock = portMUX_INITIALIZER_UNLOCKED;", ""]
    source += ["/** @brief Writes as many bytes as the serial TX buffer takes right now, never blocking.",
               " * @param[in] bytes Data. @param[in] length Byte count. @return Accepted prefix length. */",
               _RULE, " * portWrite", _END,
               "static size_t portWrite(const uint8_t *bytes, size_t length)", "{",
               "    const int room = KYMO_PORT_SERIAL.availableForWrite();",
               "    const size_t space = (room > 0) ? (size_t)room : 0u;",
               "    const size_t count = (length < space) ? length : space;",
               "    size_t written = 0u;",
               "    if (count > 0u) {",
               "        written = KYMO_PORT_SERIAL.write(bytes, count);",
               "    }",
               "    return written;", "}", ""]
    text = "\n".join(source) + "\n#if KYMO_EFFECTIVE_RUNTIME\n"
    text += _function(names["clock"], "@brief Milliseconds since start. @param[in] user Unused. @return Time in ms.",
                      "uint32_t {name}(void *user)", ["(void)user;", "return (uint32_t)millis();"])
    text += _function(names["sample"],
                      "@brief Reads one measurement; fill in your channels. @param[in] user Unused. "
                      "@param[in] id Channel ID from the channel table. @param[out] sample Value to send. "
                      "@return 1 when a value was written, 0 to skip this time.",
                      "uint8_t {name}(void *user, uint8_t id, KymoSample *sample)",
                      ["uint8_t ok = 0u;", "(void)user;",
                       "/* TODO: for each channel ID set sample->value and ok = 1u, for example:",
                       " * if (id == 0u) { sample->value = (float)analogRead(A0); ok = 1u; } */",
                       "(void)id;", "(void)sample;", "return ok;"])
    text += _function(names["write"],
                      "@brief Sends telemetry bytes without blocking. @param[in] user Unused. @param[in] bytes Frame. "
                      "@param[in] length Byte count. @return Accepted prefix length.",
                      "uint8_t {name}(void *user, const uint8_t *bytes, uint8_t length)",
                      ["(void)user;", "return (uint8_t)portWrite(bytes, length);"])
    if busy:
        text += _function(busy, "@brief Serial copies the bytes, so nothing is borrowed. @param[in] user Unused. @return 0.",
                          "uint8_t {name}(void *user)", ["(void)user;", "return 0u;"])
    if service:
        text += _function(service, "@brief Nothing to service for a serial port. @param[in] user Unused.",
                          "void {name}(void *user)", ["(void)user;"])
    text += "#endif /* KYMO_EFFECTIVE_RUNTIME */\n"
    if trace_functions:
        text += "\n#if KYMO_EFFECTIVE_TRACE\n"
        for name, declaration, doc, body in trace_functions:
            text += _function(name, doc, declaration, body)
        text += "#endif /* KYMO_EFFECTIVE_TRACE */\n"
    return {"kymo_port.h": "\n".join(header) + "\n", "kymo_port.cpp": text}
