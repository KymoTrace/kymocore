# Compile-time configuration and compile-out

KymoCore resolves each build setting in this order: compiler `-D` definitions,
the optional header named by `KYMO_USER_CONFIG_HEADER`, then the selected
`KYMO_PROFILE`, then the defaults in `src/kymo_config.h`. A project header should use `#ifndef` around every
setting so a build profile can override it. Pass the include token as a quoted
macro value, for example `-DKYMO_USER_CONFIG_HEADER=\"kymo_user_config.h\"`.

The `KYMO_ENABLE_CORE` entry and its implicit internal transport are described
in [CORE_ENTRY.md](CORE_ENTRY.md). Core defaults to off. Enabling it activates the
internal Endpoint/TX implementations without enabling any feature. Plot uses
`KYMO_ENABLE_RUNTIME` (on by default); Parameters and Watch additionally require
`KYMO_ENABLE_DECODER`. Compile-time availability and feature Init are separate:
only successfully initialized features are processed by `KymoCore_main()`.

`KYMO_ENABLE_TX` defaults to `0` in every profile. Set it to `1` to use
`KymoTx_init`, `KymoTx_submit` and `KymoTx_service`. The sender requires no other
feature and uses a caller-owned buffer with a runtime capacity. With effective TX disabled,
its implementation and callable declarations are absent. The global switch also
overrides TX. The configurator build audit checks TX consistency across sources;
the configurator UI does not yet generate shared-sender wiring.

`KYMO_ENABLE_ENDPOINT` defaults to `0`. For an explicit Endpoint without Core,
enable both `KYMO_ENABLE_ENDPOINT=1` and `KYMO_ENABLE_TX=1`.
The base API is in `core/kymo_core_endpoint.h`; feature APIs
are in `features/<feature>/kymo_core_endpoint_<feature>.h`. Each needs its original module flag
as well. Plot uses RUNTIME; Param/Watch retain their DECODER dependency. There is
no automatic feature enabling or aggregate feature configuration. All sources
must use the same switches; the build audit checks Endpoint consistency too.
The configurator UI/generator still generates the existing low-level integration;
configure Endpoint integration manually using the [guide](ENDPOINT.md).
`KYMO_ENABLED=0` removes Endpoint implementations and callable declarations.
`KYMO_ENDPOINT_TRACE_*` macros discard all arguments when their feature is off.

`KYMO_ENABLED` defaults to `1`. Set it to `0` to remove the library
implementations and callable low-level API declarations during preprocessing.
The setting does not remove application statements or objects that were written
outside Kymo guards. After migrating those call sites, profile changes require
no source edits. Every boolean setting must be the literal token `0` or `1`.

With the default `KYMO_PROFILE_MINIMAL`, runtime is on; X, Z, timestamp, CRC,
decoder and the optional C++ sender are off, and all trace settings are off.
`KYMO_PROFILE_XYZ` turns on X, Z and timestamps; `KYMO_PROFILE_TRACE` adds
trace with ISR, scheduler and flow events. Invalid profiles stop the build. `KYMO_EFFECTIVE_*` macros express what is compiled;
requested `KYMO_ENABLE_*` values remain intact when `KYMO_ENABLED=0`.
Scheduler tracing requires ISR tracing, and ISR tracing requires trace.

Use `kymo_modules.h` (or `features/trace/kymo_trace_instrumentation.h`) for trace call sites. With trace disabled, all
`KYMO_TRACE_*` macros become valid no-op statements that discard their
arguments, including in C99 and in `if/else` statements. With trace enabled,
the facade includes `features/trace/kymo_trace.h` and forwards to the trace API.
`KYMO_TRACE_SCOPE` is a C++ RAII scope and is independent of the optional
`KYMO_ENABLE_CPP` telemetry sender.

Every translation unit in an application and its library build must use the
same resolved configuration. `kymo_config.h` publishes
`KYMO_CONFIG_API_VERSION=2` (before including the project header) so generated
project headers can reject a stale core.
