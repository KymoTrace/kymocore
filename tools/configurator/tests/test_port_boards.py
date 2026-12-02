# SPDX-License-Identifier: MIT
"""Board variants of init-port: working Arduino/ESP32 callbacks, defaults and validation."""
import importlib.util
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from kymo_configurator import catalog
from kymo_configurator.generation import generate
from kymo_configurator.model import default_project
from kymo_configurator.port_template import create_port_template, render_port_template
from kymo_configurator.presets import apply_preset
from kymo_configurator.validation import validate

STYLE_CHECK = Path(__file__).resolve().parents[3] / "test" / "style_check.py"


def _style_checker():
    spec = importlib.util.spec_from_file_location("style_check", STYLE_CHECK)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def project_for(board: str, trace: bool = False) -> dict:
    project = default_project()
    profile = project["active_profile"]
    if trace:
        apply_preset(project["profiles"][profile], "trace")
    field = next(f for s in catalog.sections() for f in s.fields() if f.key == "port.board")
    field.store(project, profile, board)
    return project


class PortBoardTests(unittest.TestCase):
    def test_generic_keeps_the_scaffold(self):
        files = render_port_template(project_for("generic"))
        self.assertIn("#error Implement the Kymo port callbacks", files["kymo_port.cpp"])

    def test_arduino_writes_working_callbacks(self):
        files = render_port_template(project_for("arduino"))
        source = files["kymo_port.cpp"]
        self.assertIn("static_cast<uint32_t>(millis())", source)
        self.assertIn("KYMO_PORT_SERIAL.availableForWrite()", source)
        self.assertIn("#define KYMO_PORT_SERIAL Serial", source)
        self.assertNotIn("#error", source)
        self.assertNotIn("esp_timer", source)
        self.assertIn("uint8_t kymo_port_sample(void *pContext, uint8_t channelId, KymoSample *pSample);", files["kymo_port.h"])

    def test_esp32_trace_callbacks(self):
        files = render_port_template(project_for("esp32_arduino", trace=True))
        source = files["kymo_port.cpp"]
        for snippet in ("esp_timer_get_time()", "esp_random()", "xPortGetCoreID()",
                        "portENTER_CRITICAL_SAFE(&kymo_generated_portLock)", "portEXIT_CRITICAL_SAFE(&kymo_generated_portLock)",
                        "#if KYMO_EFFECTIVE_TRACE"):
            self.assertIn(snippet, source)
        self.assertIn("uint64_t kymo_trace_session_id(void);", files["kymo_port.h"])

    def test_generated_code_has_one_final_return_per_function(self):
        checker = _style_checker()
        for board in ("arduino", "esp32_arduino"):
            source = render_port_template(project_for(board, trace=True))["kymo_port.cpp"]
            bodies = list(checker.function_bodies(checker.strip_code(source)))
            self.assertGreater(len(bodies), 5)
            for line, body in bodies:
                self.assertIsNone(checker.check_body(body), f"{board}: function at line {line}")
            self.assertNotIn("/****", source)
            self.assertIn("/**\n * kymo_port_sample\n * @brief", source)

    def test_board_fills_names_so_the_profile_validates(self):
        project = project_for("esp32_arduino", trace=True)
        profile = project["active_profile"]
        self.assertEqual(project["bindings"]["write"], "kymo_port_write")
        self.assertFalse(project["bindings"]["write_borrows_buffer"])
        trace = project["profiles"][profile]["trace"]
        self.assertEqual(trace["port"]["core_count"], 2)
        self.assertEqual(trace["bindings"]["critical_enter"], "kymo_port_critical_enter")
        self.assertEqual(trace["clock"]["frequency_hz"], 1000000)
        codes = {d.code for d in validate(project, profile) if d.severity == "error"}
        self.assertEqual(codes, set())

    def test_existing_names_are_kept(self):
        project = default_project()
        project["bindings"]["clock"] = "my_clock"
        field = next(f for s in catalog.sections() for f in s.fields() if f.key == "port.board")
        field.store(project, project["active_profile"], "arduino")
        self.assertEqual(project["bindings"]["clock"], "my_clock")
        self.assertIn("my_clock(void *pContext)", render_port_template(project)["kymo_port.cpp"])

    def test_unknown_board_is_rejected(self):
        project = default_project()
        for board in ("pico", None, [], {}):
            project["port"]["board"] = board
            self.assertIn("port.board", {d.code for d in validate(project, project["active_profile"])})
            with self.assertRaisesRegex(ValueError, "port.board"):
                render_port_template(project)

    def test_json_board_selection_and_gui_selection_produce_identical_callbacks(self):
        for board in ("arduino", "esp32_arduino"):
            raw = default_project()
            profile = raw["profiles"]["development"]
            profile.update(integration="core", core={"busy": "Board_busy"})
            profile["features"].update(parameters=True, decoder=True)
            profile["trace"]["enabled"] = True
            profile["trace"]["clock"]["callback"] = "Board_ticks"
            profile["trace"]["session"]["callback"] = "Board_session"
            raw["port"]["board"] = board
            before = json.dumps(raw, sort_keys=True)
            files = render_port_template(raw)
            self.assertEqual(before, json.dumps(raw, sort_keys=True))
            self.assertEqual(validate(raw), [])
            header = files["kymo_port.h"]
            for contract in ("uint64_t Board_ticks(void *pContext)", "uint64_t Board_session(void)",
                             "size_t kymo_port_core_read(", "size_t kymo_port_core_write(", "uint8_t Board_busy("):
                self.assertIn(contract, header)
            self.assertNotIn("kymo_port_trace_write(", header)
            self.assertNotIn("kymo_port_write(", header)
            del raw["port"]["board"]
            field = next(f for s in catalog.sections() for f in s.fields() if f.key == "port.board")
            field.store(raw, "development", board)
            self.assertEqual(files, render_port_template(raw))
            with tempfile.TemporaryDirectory() as directory:
                snapshot = generate(raw, "development", directory)
                metadata = json.loads((snapshot / "kymo_trace_metadata.json").read_bytes())
                self.assertEqual(metadata["clock"]["counter_bits"], 32 if board == "arduino" else 64)

    def test_active_features_select_callbacks_and_reject_ambiguous_board_functions(self):
        project = project_for("esp32_arduino", trace=True)
        profile = project["profiles"]["development"]
        profile["features"]["runtime"] = False
        profile["trace"]["bindings"]["critical_exit"] = profile["trace"]["bindings"]["critical_enter"]
        self.assertIn("binding.board_conflict", {d.code for d in validate(project)})
        profile["trace"]["bindings"]["critical_exit"] = "leaveRecorder"
        self.assertNotIn("kymo_port_sample", render_port_template(project)["kymo_port.h"])
        profile["integration"] = "core"
        self.assertIn("size_t kymo_port_core_write(", render_port_template(project)["kymo_port.h"])
        project["active_profile"] = "production"
        source = render_port_template(project)["kymo_port.cpp"]
        self.assertNotIn("Arduino.h", source)
        self.assertNotIn("kymo_port_core_write", source)

    def test_generated_sources_match_public_c_callback_types(self):
        cxx, cc = shutil.which("g++"), shutil.which("gcc")
        if not (cxx and cc):
            self.skipTest("C99 and C++11 compilers required")
        core = STYLE_CHECK.parent.parent / "src"
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "freertos").mkdir()
            stubs = {
                "Arduino.h": """#include <stdint.h>
#include <stddef.h>
struct SerialPort
{
    int availableForWrite();
    size_t write(const uint8_t *, size_t);
    int read();
};
extern SerialPort Serial;
unsigned long millis();
unsigned long micros();
int analogRead(uint8_t);
void randomSeed(unsigned long);
long random(long);
void noInterrupts();
void interrupts();
""",
                "esp_random.h": "uint32_t esp_random();",
                "esp_timer.h": "int64_t esp_timer_get_time();",
                "freertos/FreeRTOS.h": """typedef unsigned portMUX_TYPE;
#define portMUX_INITIALIZER_UNLOCKED 0u
void portENTER_CRITICAL_SAFE(portMUX_TYPE *);
void portEXIT_CRITICAL_SAFE(portMUX_TYPE *);
""",
                "freertos/task.h": "unsigned xPortGetCoreID();\nvoid *xTaskGetCurrentTaskHandle();",
            }
            for name, stub in stubs.items():
                (root / name).write_text(stub + "\n", encoding="utf-8")
            for board in ("arduino", "esp32_arduino"):
                for mode in ("core", "dedicated_trace", "shared_v2"):
                    with self.subTest(board=board, mode=mode):
                        project = project_for(board, trace=True)
                        profile = project["profiles"]["development"]
                        trace = profile["trace"]
                        trace["port"]["core_count"] = 2 if board == "esp32_arduino" else 1
                        trace["bindings"].update(current_context="Board_context", transport_busy="kymo_port_busy")
                        types = {"kymo_port_clock_ms": "KymoClockMsFn", "kymo_port_sample": "KymoSampleFn",
                                 "kymo_port_busy": "KymoIsBusyFn", "kymo_port_service": "KymoServiceFn",
                                 "kymo_port_trace_clock": "KymoTraceClockTicksFn",
                                 "kymo_trace_session_id": "SessionIdFn", "Board_context": "KymoTraceCurrentContextFn"}
                        if board == "esp32_arduino":
                            types.update(kymo_port_core_id="KymoTraceCoreIdFn",
                                         kymo_port_critical_enter="KymoTraceCriticalFn",
                                         kymo_port_critical_exit="KymoTraceCriticalFn")
                        if mode == "core":
                            profile.update(integration="core", core={"busy": "kymo_port_busy"})
                            profile["features"].update(watch=True, decoder=True)
                            types.update(kymo_port_core_write="KymoWriteBytesFn", kymo_port_core_read="KymoReadBytesFn")
                        else:
                            trace["transport"]["mode"] = mode
                            types["kymo_port_trace_write"] = "KymoWriteBytesFn"
                            if mode != "shared_v2":
                                types["kymo_port_write"] = "KymoWriteFn"
                        snapshot = generate(project, "development", root / "snapshots")
                        for name, source in render_port_template(project).items():
                            (root / name).write_text(source, encoding="utf-8")
                        # Initialize actual C typedefs from the generated declarations.
                        # C99 rejects an incompatible function pointer under -Werror.
                        checks = ['#include "kymo_port.h"', "typedef uint64_t (*SessionIdFn)(void);"]
                        for name, contract in types.items():
                            checks.append(f"{contract} {name}Cbk = {name};")
                        fixture = root / "contract.c"
                        fixture.write_text("\n".join(checks) + "\n", encoding="utf-8")
                        flags = ["-fsyntax-only", "-Wall", "-Wextra", "-Werror", "-pedantic",
                                 '-DKYMO_USER_CONFIG_HEADER="kymo_user_config.h"',
                                 "-I" + str(snapshot), "-I" + str(root), "-I" + str(core)]
                        for args in ([cc, "-std=c99", *flags, str(fixture)],
                                     [cxx, "-std=c++11", *flags, str(root / "kymo_port.cpp"),
                                      str(snapshot / "kymo_generated_config.cpp")]):
                            result = subprocess.run(args, capture_output=True, text=True)
                            self.assertEqual(result.returncode, 0, result.stderr)

    def test_never_overwrites(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "kymo_port"
            create_port_template(project_for("arduino"), target)
            self.assertTrue((target / "kymo_port.cpp").exists())
            with self.assertRaises(FileExistsError):
                create_port_template(project_for("arduino"), target)


if __name__ == "__main__":
    unittest.main()
