# KymoCore: integration and API reference

KymoCore connects embedded firmware to KymoStudio. It provides a shared,
bounded processing loop for measurements, parameters, live memory watches,
memory telemetry and execution tracing. Your application supplies the hardware
callbacks; the library handles framing and coordinates the selected features.

This documentation describes the public Core interface introduced in **8.0.0**.
It uses static storage, needs no heap and starts no background task. The default
Core owns one connection. Separate instances remain available through the
explicit module interfaces.

## Start with the Core

1. Enable `KYMO_ENABLE_CORE=1` and the switches for the features you need in the
   **whole library build**, not only in the application's translation unit.
2. Include @ref kymo_core.h and the public headers for your selected features.
3. Define persistent buffers, tables and hardware callbacks. Keep fixed
   configurations outside the main function where possible.
4. Call @ref KymoCore_init with your @ref KymoCoreConfig. Check its result.
5. Initialize each selected feature and check its result. Successful feature
   initialization registers it in the shared processing loop.
6. Call @ref KymoCore_main repeatedly from one loop or task. Its first call
   freezes feature registration, even if no feature has been initialized.

@code{.c}
#include <kymo_core.h>
#include <kymo_core_param.h>

/* coreConfig and parameterConfig refer to persistent application resources. */
KymoStatus status = KymoCore_init(&coreConfig);
if (status == KYMO_OK)
{
    status = KymoCoreParam_init(&parameterConfig);
}
/* Enter your processing loop only after successful initialization. */
/* Each turn: status = KymoCore_main(); then handle the returned status. */
@endcode

The fragment above shows the ordering, not a standalone firmware program.
Complete examples are available in the
[KymoCore release source](https://github.com/KymoTrace/kymocore/tree/v8.0.0/examples):
`core_parameters` demonstrates a parameter change and `core_features` combines
all five features.

## Choose your features

| Feature | Public header | Initialization | Application responsibility |
|---|---|---|---|
| Core (shared base) | @ref kymo_core.h | @ref KymoCore_init | Transport configuration; call @ref KymoCore_main in the loop |
| Plot | @ref kymo_core_plot.h | @ref KymoCorePlot_init | Channel table and sample callback |
| Parameters | @ref kymo_core_param.h | @ref KymoCoreParam_init | Parameter table and target variables |
| Watch | @ref kymo_core_watch.h | @ref KymoCoreWatch_init | Allowed memory ranges and optional read callback |
| Memory | @ref kymo_core_memory.h | @ref KymoCoreMemory_init | Memory entries and measurement callback |
| Trace | @ref kymo_core_trace.h | @ref KymoCoreTrace_init | Clock, dictionary and trace hooks at measurement sites |

There is no additional cyclic call per feature. Trace entry/exit, markers and
optional ISR, scheduler or flow hooks remain at the points being measured.

The Core is the shared base, not a sixth feature. @ref KymoStatus in
@ref kymo_types.h defines the return values of Core and feature initialization
and processing. Always check these values before entering normal operation.

## Implement the transport callbacks

@ref KymoCoreConfig lists callbacks first, followed by contexts, array pointers
and sizes. The shared contracts are documented in @ref kymo_types.h.

- `readBytesCbk` reads up to the supplied capacity without waiting; it is required
  for features that receive requests.
- `writeBytesCbk` submits bytes and returns how many bytes were accepted.
  Partial writes are supported; do not report bytes that were not accepted.
- `isBusyCbk` is required if the transport borrows the TX buffer, for example
  during asynchronous DMA. Its contract prevents premature buffer reuse.
- `serviceCbk` optionally performs bounded transport maintenance.
- `clockMsCbk` supplies a monotonic millisecond clock when needed.

Callbacks must remain bounded. Blocking inside a hardware callback also blocks
the Core's caller. Buffers and callback contexts must outlive all processing;
RX and TX buffers must not overlap.

## Compile-time availability and initialization

The switches in @ref kymo_config.h determine which APIs and implementations
exist. Disabled features have no default feature state and cannot be initialized.
An enabled feature is processed only after successful initialization; its static
storage may already exist before Init.

An empty Core is valid: @ref KymoCore_init with `NULL`, followed by
@ref KymoCore_main, produces an idle Core without transport calls. Transport
features cannot be added to that transport-free configuration.

Runtime enable/disable, repeated successful Core initialization and reset are
not provided by this interface. Calls must be serialized; Core Init/Main are
not ISR-safe. Check return values: idle and busy are normal processing outcomes,
while configuration errors require investigation.

## Find a declaration or field

Use the file list or search for a function, configuration type or field. Start
with @ref kymo_core.h for the lifecycle and @ref kymo_types.h for shared callback
contracts. Each feature header links to its configuration and operations.
