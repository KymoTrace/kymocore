# KymoCore Configurator

Creates the build configuration for **KymoCore 8** (configuration API 2): which
features are compiled in, which channels are sent and which application functions
connect KymoCore to the hardware. The configurator is an optional development tool. Its Python engine and CLI use only the standard library; PySide6 is needed only for the Widgets editor. Firmware builds consume fixed generated C/C++ snapshot files and do not launch Python or Qt.

## Install and start

Use Python 3.12 or newer. From the KymoCore repository:

```powershell
python -m venv .venv-configurator
.venv-configurator\Scripts\python -m pip install -e ".\tools\configurator[gui]"
.venv-configurator\Scripts\python -m kymo_configurator new kymo.project.json --name KymoProbe
.venv-configurator\Scripts\python -m kymo_configurator gui kymo.project.json --mode guided
```

## Two ways to work

- **Guided setup** (`gui --mode guided`): choose values over time, X/Y or X/Y/Z points,
  execution tracing, parameters, live variables, and memory telemetry. The following
  steps reflect your selected goals. Advanced options keep safe
  defaults; a step with open problems cannot be left forward.
- **Professional mode** (`gui --mode professional`): every setting at once, grouped
  by topic, with live status per topic (✓/⚠/✖), inline problems, a review page with
  the effective macros and a preview of the generated files.

Without `--mode` a start page offers both. The interface is available in English and German: `--lang en|de` or the language selector in the toolbar (remembered); without a choice it follows the system language. The GUI also shows diagnostics in the selected language; the CLI and `--json` output stay English. Both modes edit the same project, so you
can switch at any time. Every setting shows a plain-language explanation and the C
macro, configuration field or function signature it affects.

Install the optional GUI with `pip install -e "tools/configurator[gui]"`. The Python package intentionally does not pin a different Qt runtime than the host application. The current supported development range is PySide6 `>=6.8.3,<6.10`; validation in this workspace used Python 3.12.9 and PySide6 6.9.3.

## CLI

```text
python -m kymo_configurator validate kymo.project.json --profile development
python -m kymo_configurator generate kymo.project.json --profile development --out generated/kymo/development
python -m kymo_configurator check kymo.project.json --profile development --out generated/kymo/development
python -m kymo_configurator.build_check compile_commands.json
python -m kymo_configurator migrate old.project.json --output kymo.project.json
python -m kymo_configurator init-port kymo.project.json --out src/kymo_port
python -m kymo_configurator gui kymo.project.json --mode guided
```

Diagnostics have stable codes and JSON field paths; `validate --json` emits them as JSON. Validation and `check` do not write files. Migration upgrades schema 1 (KymoCore 6.x) projects to schema 2 (KymoCore 7.0) and writes a new copy unless `--output` is specified; the GUI upgrades older projects on open. Generation creates an immutable `generations/<sha256>/` directory and atomically switches `active_generation.json`; `--force` is required to replace a manually edited currently selected generated file. The fixed snapshot can be pinned in a build so a concurrent generation cannot mix headers and sources.

`build_check` uses the compiler and argument arrays from a trusted `compile_commands.json`. It compares the resolved feature macros, resource sizes, and included configuration header across translation units that use KymoCore.

`init-port` and **Create port file…** in **Callbacks & transport** write
`kymo_port.h` and `kymo_port.cpp` for the active profile into a new directory.
Choose the target with `port.board`:

- `generic` (default) produces guarded stubs. Implement the callbacks before building.
- `arduino` and `esp32_arduino` use `millis()` and copy at most
  `availableForWrite()` bytes per serial write. Start `Serial` in `setup()`,
  or select another serial port with `KYMO_PORT_SERIAL`. Fill the Plot sample
  callback with your measurements. Trace uses a 1 MHz clock (`micros()` on
  Arduino, `esp_timer_get_time()` on ESP32) and a session ID. ESP32 supplies
  a core ID and a spinlock. Set the trace core count to match your target.

Board defaults fill empty callback names and retain configured names. Module
profiles use the 8-bit runtime writer and the configured Trace writer for mux
frames. For Plot and Trace on one serial port, select `shared_v2` in module mode.
Core profiles share `kymo_port_core_write` across features and use
`kymo_port_core_read` for Parameters and Watch. Both Core callbacks return
`size_t`. Board reads stop at the buffer capacity or as soon as input runs out.
Board code belongs to the application. Parameter and Memory tables, Watch linker
symbols and any user-specified context objects also belong to the application.

## Firmware integration per profile

Under **Goal & profile → Firmware integration**, choose **Shared Core connection**
to use the KymoCore 8 Core API. In JSON, set `integration` to `"core"` inside
the selected profile. The default is `"modules"`, including for existing
projects without this field. Both modes use schema 2.

In Core mode, configure the callbacks in **Callbacks & transport**. `core.write`
defaults to `kymo_port_core_write` and uses a `size_t` byte count and return
value. Set `core.read` for Parameters or Watch. Its receive buffer defaults
to 64 bytes and limits input per Main call. Set `core.write_borrows_buffer`
and supply `core.busy` when the driver retains the buffer after Write returns.
Plot, Watch and Memory use the millisecond clock in `bindings.clock`.

Include `kymo_generated_config.h` and call `kymo_generated_core_init()` once.
After `KYMO_OK`, call `KymoCore_main()` from your firmware loop. The snapshot
provides the transport buffers, Plot channels, Watch ranges and Trace metadata.
If enabled, define `const KymoCoreParamConfig kymo_port_parameters` and
`const KymoCoreMemoryConfig kymo_port_memory` in application code, with tables
and callback contexts that live as long as Core. The generic port includes matching
callback and configuration stubs. The generated header can be used from C
and C++.

Watch reserves channels 248–255 by default. Use `core.watch_first_channel` and
`core.watch_last_channel` to select an interval that is free across Plot,
Parameters and Memory. Core schedules Trace on its shared transport and uses
the Core frame size and service limits. The dedicated Trace writer and the
module-mode mux settings apply to module profiles.

## Generated files and build exports

Each snapshot contains `kymo_user_config.h`, `kymo_generated_config.h/.cpp`, trace ID/dictionary development files, a manifest with hashes, and GCC, CMake, and PlatformIO export files. PlatformIO uses both `kymo_build_export.py` (pre-build global include/definitions) and `kymo_build_sources.py` (generated source). In module profiles, the C++ configuration uses the explicit-instance runtime API in KymoCore 8. It generates a static `KymoChannel` table and a `KymoConfig` with `channels`, `channel_count`, `clock_ms`, `sample`, `write`, optional `busy`/`service` and user pointer bindings. In both modes, `KYMO_MAX_CHANNELS` is sized to the channel table. Keep the implementations of the referenced callbacks in a hand-maintained port source file.

When the optional C++ sender is enabled, `bindings.cpp_stream` names a user-owned `KymoStream &` reference, which may refer to an instance of an application subclass. Do not declare an abstract `KymoStream` object. The generated `kymo_generated_sender` is default-constructed without calling user bindings; after the stream and clock are ready, call `kymo_generated_init_cpp_sender()` before using the sender. With effective timestamps enabled, initialization installs the configured no-argument `uint32_t` clock through `KymoSender::setClock` and samples it once as the start epoch. With timestamps disabled, an omitted `cpp_timestamp_default` defaults to false. An explicit true request while effective timestamps are off is invalid.

The generated user header is intended to be selected project-wide using `KYMO_USER_CONFIG_HEADER`, so application and Core translation units resolve the same values. For CMake, include `kymo_build_export.cmake` and call `kymo_configure_targets(application_target core_target)` after defining both targets. GCC variables can be included in a make-based build. PlatformIO uses the generated pre/post scripts to add the snapshot include path and generated sources. Module profiles that request live variables also export `kymo_generated_watch.cpp`.

If the Make export's include path contains spaces, set `KYMO_SNAPSHOT_DIR` to the snapshot directory before including the export.

An enabled trace profile emits canonical `kymo_trace_metadata.json` and `kymo_trace_dictionary.json` bodies plus a C-compatible `kymo_trace_metadata.h`. Its byte arrays can be passed to `KymoMux_queueAdmin`; that API appends the CRC32 trailer. The dictionary SHA-256 is included in both metadata and the header. Buffer sizes and core count become compile-time settings in `kymo_user_config.h`, and the admin staging bound is sized for the generated records (up to Core's 8192-byte limit). Scheduler/ISR/core-state completeness stays false unless the project explicitly sets the corresponding `trace.port.*_complete` claim and marks its top-level port capabilities as verified. Port names do not create capability or RAM claims.

## Extending

Additional KymoCore features are added as one catalog
section plus optional widget, validator and renderer; both GUI modes pick them up
automatically. See [EXTENDING.md](EXTENDING.md).

See [README.de.md](README.de.md) for German instructions and `schema/kymo-project-v2.schema.json` for the JSON structure.
