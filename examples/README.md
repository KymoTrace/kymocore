# Small KymoCore reference examples

Start with the public Core examples for KymoCore 8.0.0: include `kymo_core.h`
and selected feature headers, initialize Core and features, then call only
`KymoCore_main`. Fixed configurations and tables are declared before the entry
function. The smaller Runtime examples remain explicit Plot-only alternatives
using `kymo_modules.h`, `KymoConfig` and `KymoRuntime_init/main`.

| Example | Purpose | Build from the repository root |
|---|---|---|
| [Core parameters](core_parameters/README.md) | Public Core plus parameter read/write | `python examples/core_parameters/run.py` |
| [Core five features](core_features/README.md) | Plot, Parameters, Watch, Memory and Trace on one Core | `python examples/core_features/run.py` |
| [basic](basic/README.md) | Portable C Init/Main without a hardware SDK | See its README |
| [quickstart](arduino/quickstart/README.md) | Two Arduino ADC variables bound without a sample callback | `pio run -d examples/arduino/quickstart -e uno` |
| [simple analog](arduino/simple_analog_example/README.md) | Two Arduino UART waveform channels | `pio run -d examples/arduino/simple_analog_example -e uno` |
| [multi sensor](arduino/multi_sensor_example/README.md) | Independently scheduled Y/XY/XYZ channels | `pio run -d examples/arduino/multi_sensor_example -e uno` |
| [ESP-IDF UART](esp_idf/uart_telemetry/README.md) | Native ESP-IDF UART without Arduino | See its README |
| [Complete integration](integration/README.md) | Separate feature modules and a shared Endpoint | `python examples/integration/run.py --check` |

The integration reference uses separate feature modules and the optional Endpoint
for shared RX/TX processing. Its native simulated port needs no board or SDK.

Replace synthetic samples with sensor acquisition. UART uses 115200 baud/8N1;
configure KymoStudio accordingly. PlatformIO uses the local repository library
and sets the required feature flags for both application and library. Other AVR
environments are `nano` and `mega`.

Larger UART, MQTT, TCP, maximum-throughput, CRC/decoder/C++ and trace/flow demos
belong to [KymoProbe](https://github.com/KymoTrace/kymoprobe), where a central
`src/main.cpp` selects the application. Library changes belong only to KymoCore.

The default Core entry is demonstrated in [core_parameters](core_parameters/README.md)
and [core_features](core_features/README.md). The integration example retains the
explicit-instance path with finite shutdown.
