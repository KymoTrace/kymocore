# SPDX-License-Identifier: MIT
"""Board variants of init-port: working Arduino/ESP32 callbacks, defaults and validation."""
import importlib.util
import tempfile
import unittest
from pathlib import Path

from kymo_configurator import catalog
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
        self.assertIn("return (uint32_t)millis();", source)
        self.assertIn("KYMO_PORT_SERIAL.availableForWrite()", source)
        self.assertIn("#define KYMO_PORT_SERIAL Serial", source)
        self.assertNotIn("#error", source)
        self.assertNotIn("esp_timer", source)
        self.assertIn("uint8_t kymo_port_sample(void *user, uint8_t id, KymoSample *sample);", files["kymo_port.h"])

    def test_esp32_trace_callbacks(self):
        files = render_port_template(project_for("esp32_arduino", trace=True))
        source = files["kymo_port.cpp"]
        for snippet in ("esp_timer_get_time()", "esp_random()", "xPortGetCoreID()",
                        "portENTER_CRITICAL_SAFE(&portLock)", "portEXIT_CRITICAL_SAFE(&portLock)",
                        "#if KYMO_EFFECTIVE_TRACE"):
            self.assertIn(snippet, source)
        self.assertIn("uint64_t kymo_port_session_id(void);", files["kymo_port.h"])

    def test_generated_code_has_one_final_return_per_function(self):
        checker = _style_checker()
        for board in ("arduino", "esp32_arduino"):
            source = render_port_template(project_for(board, trace=True))["kymo_port.cpp"]
            bodies = list(checker.function_bodies(checker.strip_code(source)))
            self.assertGreater(len(bodies), 5)
            for line, body in bodies:
                self.assertIsNone(checker.check_body(body), f"{board}: function at line {line}")
            for rule in (l for l in source.splitlines() if l.startswith(("/*****", " *****"))):
                self.assertEqual(len(rule), 80)

    def test_board_fills_names_so_the_profile_validates(self):
        project = project_for("esp32_arduino", trace=True)
        profile = project["active_profile"]
        self.assertEqual(project["bindings"]["write"], "kymo_port_write")
        self.assertFalse(project["bindings"]["write_borrows_buffer"])
        trace = project["profiles"][profile]["trace"]
        self.assertEqual(trace["bindings"]["critical_enter"], "kymo_port_critical_enter")
        self.assertEqual(trace["clock"]["frequency_hz"], 1000000)
        codes = {d.code for d in validate(project, profile) if d.severity == "error"}
        self.assertNotIn("binding.required", codes)

    def test_existing_names_are_kept(self):
        project = default_project()
        project["bindings"]["clock"] = "my_clock"
        field = next(f for s in catalog.sections() for f in s.fields() if f.key == "port.board")
        field.store(project, project["active_profile"], "arduino")
        self.assertEqual(project["bindings"]["clock"], "my_clock")
        self.assertIn("my_clock(void *user)", render_port_template(project)["kymo_port.cpp"])

    def test_unknown_board_is_rejected(self):
        project = default_project()
        project["port"] = {"board": "pico"}
        self.assertIn("port.board", {d.code for d in validate(project, project["active_profile"])})

    def test_never_overwrites(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder) / "kymo_port"
            create_port_template(project_for("arduino"), target)
            self.assertTrue((target / "kymo_port.cpp").exists())
            with self.assertRaises(FileExistsError):
                create_port_template(project_for("arduino"), target)


if __name__ == "__main__":
    unittest.main()
