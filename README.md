> KymoCore 8.0.0: the new [Core interface for all five features and source layout](docs/CORE_ENTRY.md) changes API names and include paths. Start with the [complete Core example](examples/core_features/README.md).

<p align="center">
  <a href="README.md"><img alt="English" src="https://img.shields.io/badge/%F0%9F%8C%90-English-15123A"></a>
  <a href="README.de.md"><img alt="Deutsch" src="https://img.shields.io/badge/%F0%9F%8C%90-Deutsch-A78BFA"></a>
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/kymotrace-logo-dark.svg">
    <img src="docs/images/kymotrace-logo-light.svg" alt="Kymotrace – Embedded Telemetry" width="480">
  </picture>
</p>

<h3 align="center">KymoCore · Measurements from your microcontroller, live on screen</h3>

<p align="center">
  Portable C++11 telemetry library for Arduino, ESP32 and STM32 – the heart of <b>Kymotrace</b>.
</p>

<p align="center">
  <img alt="Version 8.0.0" src="https://img.shields.io/badge/version-8.0.0-7C5CFF">
  <img alt="License MIT" src="https://img.shields.io/badge/License-MIT-15123A">
  <img alt="C++11 with C API" src="https://img.shields.io/badge/C%2B%2B11-C--API-A78BFA">
  <img alt="Platforms" src="https://img.shields.io/badge/Arduino%20%C2%B7%20ESP32%20%C2%B7%20STM32-PlatformIO-FDE047">
</p>

---

## What is it about?

Anyone evaluating sensors, tuning a controller or driving a motor wants to
**see what is happening inside the microcontroller right now**: immediately,
not after reading out a log file. `Serial.print` quickly reaches its limits.
Text costs CPU time and bandwidth, blocks the main loop and has to be parsed
laboriously on the PC.

**KymoCore** solves exactly that. The library reads your measurements at the
configured rate, packs them into compact binary frames of **9 to 21 bytes** and
hands them to any interface without holding up the main cycle. On the PC,
[KymoStudio](https://kymotrace.de/#download) shows the signals live
as curves, XY traces or in 3D.

<p align="center">
  <img src="docs/images/kymostudio-workbench.png" alt="KymoStudio showing measurements live as a time series and an XY chart" width="900">
  <br><sub>Live data in KymoStudio: three signals over time, two as XY traces.</sub>
</p>

## What KymoCore can do

### Project configuration and production builds

The optional [Kymo configurator](tools/configurator/README.md) offers a
guided step-by-step setup and a professional mode with every setting, plus a Qt-free
CLI for versioned project profiles. Generated
configuration snapshots can be compiled without running Python or installing Qt.
Compiler definitions override the project header, which overrides library defaults.
Use `KYMO_ENABLED=0` for production and guard application-owned telemetry resources
with the effective feature macros. Include `kymo_modules.h` (or `features/trace/kymo_trace_instrumentation.h`) for compile-out
instrumentation; unguarded low-level API calls deliberately fail in an off build.

| | |
|---|---|
| **Many channels, own rate** | Up to 256 channels, each with its own sampling interval. A round-robin scheduler decides whose turn it is. |
| **More than one number** | Y, XY or XYZ per data point, optionally with a timestamp and CRC checksum. |
| **Compact on the wire** | 9–21 bytes per data point, float32, little endian. A fixed, documented [protocol](docs/PROTOCOL.md). |
| **Never blocks** | Call `KymoCore_init()`, then the selected feature Inits; call only `KymoCore_main()` cyclically. Runs without RTOS, heap, exceptions or RTTI. |
| **Any interface** | UART, USB CDC, Wi-Fi/TCP, UDP, MQTT, CAN …: you provide a `writeBytesCbk` callback, KymoCore provides the bytes. |
| **Slow links included** | Partial transfers, backpressure and borrowed DMA buffers are handled cleanly. |
| **Only what you need** | X, Z, timestamp, CRC, decoder and the C++ API can each be enabled at compile time. The default is minimal. |
| **C and C++** | C++11 core with a C-compatible API, usable from C99 projects too. |

The [public Core interface](docs/CORE_ENTRY.md) coordinates Plot, Parameters,
Watch, Memory and Trace on one connection. Include `kymo_core.h` plus each selected
`kymo_core_<feature>.h`, initialize Core and those features, then call only
`KymoCore_main()`. A feature is processed only after successful Init; an empty Core
is valid. All feature Inits must finish before the first Main call.

See the [complete Core example](examples/core_features/README.md).
For application-owned instances or explicit shutdown, the
[Endpoint interface](docs/ENDPOINT.md) remains available.

## What it is used for

- **Control engineering:** compare setpoint, actual value and output of a PID loop live and tune the parameters.
- **Sensor development:** make noise, drift and step response of sensors visible.
- **Motors and power electronics:** record currents, speeds and positions with timestamps.
- **Test benches and endurance runs:** monitor many channels in parallel; enable the optional CRC to detect transmission errors.
- **Robotics and motion:** display paths and trajectories directly as XY or XYZ curves.
- **Teaching, university and maker projects:** make measurement data understandable instead of reading columns of numbers in the serial monitor.

## How it works

1. **Your application** defines persistent buffers, callbacks and feature configurations, then initializes Core and the selected features.
2. **`KymoCore_main()`** receives commands, dispatches them to initialized features and coordinates their outgoing frames. Plot requests due values through its sample callback.
3. **Your transport callbacks** read and write bytes through UART, USB, TCP or another driver; partial writes continue on subsequent Main calls.
4. **KymoStudio** sends control requests, reassembles received frames and displays measurements and traces.

The library deliberately contains **no hardware drivers**. That keeps it the
same on every platform, from the Arduino Uno to an STM32 with DMA.

## Quick start

Add this to your project's `platformio.ini`:

```ini
lib_deps =
    codename666/KymoCore @ 8.0.0
build_flags =
    -DKYMO_ENABLE_CORE=1
    -DKYMO_ENABLE_RUNTIME=1
```

### Complete example for Arduino and ESP32

The following content for `src/main.cpp` sends a synthetic sawtooth between 0
and just below 1 on channel 0 every 20 ms. It enables Core and Plot with the build flags above.
The serial interface is reserved for binary data; diagnostic output would
corrupt the same data stream.

```cpp
#include <Arduino.h>
#include <kymo_core.h>
#include <kymo_core_plot.h>

static const uint32_t SERIAL_BAUD = 115200UL;
static const uint32_t SAMPLE_PERIOD_MS = 20U;
static const uint32_t WAVE_PERIOD_MS = 1000U;
static const uint8_t PLOT_CHANNEL_ID = 0U;

static float sawtooth = 0.0f;
static uint8_t txBufferAv[KYMO_FRAME_MAX_SIZE];
static const KymoChannel channelsAv[] = {{SAMPLE_PERIOD_MS, PLOT_CHANNEL_ID, 0U}};
static const float *const valuesAv[] = {&sawtooth};
static KymoPlotBinding binding = {channelsAv, valuesAv, KYMO_COUNT_OF(channelsAv)};
static KymoStatus status = KYMO_BAD_CONFIG;

/**
 * @brief Provide the device's monotonic millisecond clock.
 * @param[in] pContext Unused.
 * @return Current millisecond tick.
 */
static uint32_t Main_readClockMs(void *pContext)
{
    uint32_t currentTimeMs = static_cast<uint32_t>(millis());
    (void)pContext;
    return currentTimeMs;
}

/**
 * @brief Copy only the bytes that fit in the serial TX buffer now.
 * @param[in] pContext Unused.
 * @param[in] pBytesAv Bytes offered by Core; not retained by this adapter.
 * @param[in] byteCount Number of offered bytes.
 * @return Number accepted; zero or a partial write is allowed.
 */
static size_t Main_writeBytes(void *pContext, const uint8_t *pBytesAv, size_t byteCount)
{
    size_t acceptedByteCount = 0U;
    int availableByteCount = Serial.availableForWrite();
    (void)pContext;
    if ((pBytesAv != nullptr) && (availableByteCount > 0))
    {
        if (static_cast<size_t>(availableByteCount) < byteCount)
        {
            byteCount = static_cast<size_t>(availableByteCount);
        }
        acceptedByteCount = Serial.write(pBytesAv, byteCount);
    }
    return acceptedByteCount;
}

/** @brief Callbacks first, then contexts and persistent buffers. */
static const KymoCoreConfig coreConfig =
{
    nullptr,             /* readBytesCbk: this example only sends Plot data */
    Main_writeBytes,     /* writeBytesCbk */
    nullptr,             /* isBusyCbk: Serial.write copies accepted bytes */
    nullptr,             /* serviceCbk */
    Main_readClockMs,    /* clockMsCbk */
    nullptr,             /* pTransportContext */
    nullptr,             /* pClockContext */
    txBufferAv,          /* pTxBufferAv */
    sizeof(txBufferAv),  /* txBufferSizeBytes */
    nullptr,             /* pRxBufferAv */
    0U                   /* rxBufferSizeBytes */
};

/** @brief Sample bound variables using the public Plot interface. */
static const KymoCorePlotConfig plotConfig =
{
    KymoCorePlot_sampleBound, /* sampleCbk */
    &binding,                /* pSampleContext */
    channelsAv,              /* pChannelsAv */
    KYMO_COUNT_OF(channelsAv) /* channelCount */
};

/** @brief Initialize hardware, Core, then the selected feature. */
void setup()
{
    Serial.begin(SERIAL_BAUD);
    status = KymoCore_init(&coreConfig);
    if (status == KYMO_OK)
    {
        status = KymoCorePlot_init(&plotConfig);
    }
}

/** @brief Update application values and run one bounded Core turn. */
void loop()
{
    sawtooth = static_cast<float>(millis() % WAVE_PERIOD_MS)
        / static_cast<float>(WAVE_PERIOD_MS);
    if ((status == KYMO_OK) || (status == KYMO_IDLE) || (status == KYMO_BUSY))
    {
        status = KymoCore_main();
    }
}
```

Build with `pio run`, then flash the connected board with `pio run -t upload`.
Connect KymoStudio at 115200 baud and 8N1 and assign channel 0 to a chart.
Close any open serial monitor first. A completely SDK-free, executable example
is in [examples/basic](examples/basic/README.md).

To plot existing variables without writing a sample callback, bind them with
`KymoCorePlot_sampleBound`, as above. The standalone Runtime variant is shown in the [Arduino quickstart](examples/arduino/quickstart/README.md).

## Supported platforms

KymoCore is platform-independent. The larger hardware examples in
[KymoProbe](https://github.com/KymoTrace/kymoprobe) cover these targets:

| Family | Boards | Transport in the example |
|---|---|---|
| Arduino AVR | Uno, Nano, Mega | UART |
| ESP32 | ESP32, ESP32-S3, ESP32-C3 | UART, Wi-Fi/MQTT |
| STM32 | Nucleo F401RE, F411RE, Blue Pill F103C8 | UART, USB CDC |
| PC (native) | GCC/Clang | test programs |

## The protocol at a glance

![Frame layout](docs/images/protocol.png)

The complete specification with example frames is in [PROTOCOL.md](docs/PROTOCOL.md).

## Part of Kymotrace

| Project | Role |
|---|---|
| **[KymoCore](https://github.com/KymoTrace/kymocore)** | this library: capture and send measurements |
| [KymoProbe](https://github.com/KymoTrace/kymoprobe) | firmware and hardware examples for ESP32, Arduino and STM32 |
| [KymoStudio](https://kymotrace.de/#download) | desktop app: receive, display, analyse, export |

## Documentation

[All documentation](docs/README.md)

- **[Core lifecycle and five features](docs/CORE_ENTRY.md):** headers, callbacks, activation and compile-out
- **[Guide and API reference](docs/GUIDE.md):** configuration, scheduling, transports and sizing
- **[Protocol](docs/PROTOCOL.md):** byte layout, CRC, example frames
- **[Portable example](examples/basic/README.md):** runs on the PC without hardware
- **[Small reference examples](examples/README.md):** portable Init/Main and Arduino waveform sketches
- **[Changelog](CHANGELOG.md)** · **[Publishing](docs/PUBLISHING.md)** (German) · **[Contributing](docs/CONTRIBUTING.md)**

## License

Copyright (c) 2026 Christof Seidel. KymoCore is licensed under the
[MIT license](LICENSE): free for any use, including commercial firmware and
devices, without disclosing your own source code. Each release keeps the license
it was published with: 6.2.0 to 7.1.0 under GPLv3 or a commercial license, up to
6.1.0 under MIT.
