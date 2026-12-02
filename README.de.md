> KymoCore 8.0.0: Die neue [Core-Schnittstelle für alle fünf Features und Ordnerstruktur](docs/CORE_ENTRY.md) ändert API-Namen und Include-Pfade. Einstieg: [vollständiges Core-Beispiel](examples/core_features/README.md).

<p align="center">
  <a href="README.md"><img alt="English" src="https://img.shields.io/badge/%F0%9F%8C%90-English-A78BFA"></a>
  <a href="README.de.md"><img alt="Deutsch" src="https://img.shields.io/badge/%F0%9F%8C%90-Deutsch-15123A"></a>
</p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/images/kymotrace-logo-dark.svg">
    <img src="docs/images/kymotrace-logo-light.svg" alt="Kymotrace – Embedded Telemetry" width="480">
  </picture>
</p>

<h3 align="center">KymoCore · Messwerte aus dem Mikrocontroller, live auf dem Bildschirm</h3>

<p align="center">
  Portable C++11-Telemetrie-Library für Arduino, ESP32 und STM32 – das Herzstück von <b>Kymotrace</b>.
</p>

<p align="center">
  <img alt="Version 8.0.0" src="https://img.shields.io/badge/version-8.0.0-7C5CFF">
  <img alt="Lizenz MIT" src="https://img.shields.io/badge/Lizenz-MIT-15123A">
  <img alt="C++11 mit C-API" src="https://img.shields.io/badge/C%2B%2B11-C--API-A78BFA">
  <img alt="Plattformen" src="https://img.shields.io/badge/Arduino%20%C2%B7%20ESP32%20%C2%B7%20STM32-PlatformIO-FDE047">
</p>

---

## Worum geht es?

Der optionale [Kymo-Konfigurator](tools/configurator/README.de.md) bietet eine
geführte Schritt-für-Schritt-Einrichtung und einen Profi-Modus mit allen Einstellungen,
dazu eine Qt-freie CLI für versionierte Projektprofile. Erzeugte
Konfigurationsstände lassen sich ohne Python-Generator und ohne Qt kompilieren.
Compilerdefinitionen haben Vorrang vor dem Projektheader und den Bibliotheksvorgaben.
`KYMO_ENABLED=0` schaltet die Instrumentierung aus; anwendungseigene Telemetrieressourcen
müssen mit den effektiven Feature-Makros geschützt werden. Die Fassade liegt in
`kymo_modules.h` (oder `features/trace/kymo_trace_instrumentation.h`). Ungeschützte direkte API-Aufrufe werden im Off-Build
bewusst als Übersetzungsfehler erkannt.

Wer Sensoren auswertet, einen Regler einstellt oder einen Motor ansteuert, will
**sehen, was im Mikrocontroller gerade passiert**: sofort und nicht erst nach
dem Auslesen einer Logdatei. `Serial.print` stößt dabei schnell an Grenzen. Text
kostet Rechenzeit und Bandbreite, blockiert die Hauptschleife und muss auf dem
PC mühsam zerlegt werden.

**KymoCore** löst genau das. Die Library liest deine Messwerte im
eingestellten Takt, verpackt sie in kompakte Binärframes von **9 bis 21 Bytes**
und gibt sie an eine beliebige Schnittstelle weiter, ohne den Hauptzyklus
aufzuhalten. Auf dem PC zeigt [KymoStudio](https://kymotrace.de/#download)
die Signale live als Kurve, als XY-Bahn oder in 3D.

<p align="center">
  <img src="docs/images/kymostudio-workbench.png" alt="KymoStudio zeigt Messwerte live als Zeitverlauf und XY-Diagramm" width="900">
  <br><sub>Live-Daten in KymoStudio: drei Signale im Zeitverlauf, zwei als XY-Bahn.</sub>
</p>

## Was KymoCore kann

| | |
|---|---|
| **Viele Kanäle, eigener Takt** | Bis zu 256 Kanäle, jeder mit eigenem Abtastintervall. Ein Round-Robin-Scheduler entscheidet, wer dran ist. |
| **Mehr als eine Zahl** | Y, XY oder XYZ pro Messpunkt, optional mit Zeitstempel und CRC-Prüfsumme. |
| **Kompakt auf der Leitung** | 9–21 Bytes pro Messpunkt, float32, Little Endian. Ein feststehendes, dokumentiertes [Protokoll](docs/PROTOCOL.md). |
| **Blockiert nie** | Einmal `KymoCore_init()` und die gewählten Feature-Inits, dann zyklisch nur `KymoCore_main()`. Läuft ohne RTOS, ohne Heap, ohne Exceptions und ohne RTTI. |
| **Jede Schnittstelle** | UART, USB-CDC, WLAN/TCP, UDP, MQTT, CAN …: Du lieferst einen `writeBytesCbk`-Callback, KymoCore liefert die Bytes. |
| **Langsame Leitungen inklusive** | Teilübertragungen, Rückstau und ausgeliehene DMA-Puffer werden sauber behandelt. |
| **Nur was du brauchst** | X, Z, Zeitstempel, CRC, Decoder und C++-API lassen sich zur Compile-Zeit einzeln zuschalten. Standard ist minimal. |
| **C und C++** | C++11-Kern mit C-kompatibler API, auch aus C99-Projekten nutzbar. |

Der [öffentliche Core-Einstieg](docs/CORE_ENTRY.md) koordiniert Plot, Parameter,
Watch, Memory und Trace auf einer Verbindung. Binde `kymo_core.h` und je gewähltem
Feature `kymo_core_<feature>.h` ein. Initialisiere Core und Features und rufe
danach nur `KymoCore_main()` auf. Erst ein erfolgreiches Feature-Init aktiviert
die Verarbeitung; ein leerer Core ist gültig. Alle Feature-Inits müssen vor dem
ersten Main-Aufruf abgeschlossen sein.

Siehe das [vollständige Core-Beispiel](examples/core_features/README.md).
Für eigene Instanzen oder einen expliziten Abschluss bleibt die
[Endpoint-Schnittstelle](docs/ENDPOINT.md) verfügbar.

## Wofür man es einsetzt

- **Regelungstechnik:** Soll-, Ist- und Stellgröße eines PID-Reglers live vergleichen und die Parameter einstellen.
- **Sensorentwicklung:** Rauschen, Drift und Sprungantwort von Sensoren sichtbar machen.
- **Motoren und Leistungselektronik:** Ströme, Drehzahlen und Positionen mit Zeitstempel aufzeichnen.
- **Prüfstände und Dauerläufe:** viele Kanäle parallel überwachen; mit der optionalen CRC werden Übertragungsfehler erkannt.
- **Robotik und Bewegung:** Bahnen und Trajektorien direkt als XY- oder XYZ-Kurve darstellen.
- **Lehre, Studium und Maker-Projekte:** Messdaten verständlich machen, statt Zahlenkolonnen im seriellen Monitor zu lesen.

## So funktioniert es

1. **Deine Anwendung** definiert dauerhafte Puffer, Callbacks und Feature-Konfigurationen und initialisiert Core und gewählte Features.
2. **`KymoCore_main()`** empfängt Befehle, verteilt sie an initialisierte Features und koordiniert deren Ausgaben. Plot fragt fällige Werte über seinen Sample-Callback ab.
3. **Deine Transport-Callbacks** lesen und schreiben Bytes über UART, USB, TCP oder einen anderen Treiber; Teilübertragungen werden bei späteren Main-Aufrufen fortgesetzt.
4. **KymoStudio** sendet Steuerbefehle, setzt empfangene Frames zusammen und zeigt Messwerte und Traces an.

Die Library enthält bewusst **keine Hardwaretreiber**. Sie bleibt dadurch auf
jeder Plattform gleich, vom Arduino Uno bis zum STM32 mit DMA.

## Schnellstart

In der `platformio.ini` deines Projekts eintragen:

```ini
lib_deps =
    codename666/KymoCore @ 8.0.0
build_flags =
    -DKYMO_ENABLE_CORE=1
    -DKYMO_ENABLE_RUNTIME=1
```

### Vollständiges Beispiel für Arduino und ESP32

Folgender Inhalt für `src/main.cpp` sendet auf Kanal 0 alle 20 ms einen
synthetischen Sägezahn zwischen 0 und knapp 1. Er verwendet ausschließlich
die oben gesetzten Core-/Plot-Build-Flags. Die serielle Schnittstelle bleibt für Binärdaten
reserviert; Diagnoseausgaben würden denselben Datenstrom verändern.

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

`int available` folgt dem Rückgabetyp der Arduino-API; vor der Verengung wird
der Wertebereich geprüft. Serial kopiert die angenommenen Bytes; deshalb ist
hier kein Busy-Callback nötig. Die tatsächliche Ausführungszeit hängt vom
Serial-Treiber ab. Den Messcallback später durch den Sensorzugriff ersetzen.

Mit `pio run` bauen, anschließend mit `pio run -t upload` auf das angeschlossene
Board übertragen. KymoStudio mit 115200 Baud und 8N1 verbinden und Kanal 0
einem Diagramm zuordnen. Einen geöffneten seriellen Monitor vorher schließen.
Ein vollständig SDK-freies, ausführbares Beispiel liegt in
[examples/basic](examples/basic/README.md).

Vorhandene Variablen lassen sich ohne eigenen Messcallback plotten: mit
`KymoCorePlot_sampleBound` wie oben binden. Die eigenständige Runtime-Variante zeigt der
[Arduino-Quickstart](examples/arduino/quickstart/README.md).

## Unterstützte Plattformen

KymoCore ist plattformunabhängig. Die größeren Hardwarebeispiele in
[KymoProbe](https://github.com/KymoTrace/kymoprobe) decken diese Ziele ab:

| Familie | Boards | Transport im Beispiel |
|---|---|---|
| Arduino AVR | Uno, Nano, Mega | UART |
| ESP32 | ESP32, ESP32-S3, ESP32-C3 | UART, WLAN/MQTT |
| STM32 | Nucleo F401RE, F411RE, Blue Pill F103C8 | UART, USB-CDC |
| PC (nativ) | GCC/Clang | Testprogramme |

## Das Protokoll auf einen Blick

![Aufbau eines Frames](docs/images/protocol.png)

Die vollständige Spezifikation mit Beispielframes steht in [PROTOCOL.md](docs/PROTOCOL.md).

## Teil von Kymotrace

| Projekt | Rolle |
|---|---|
| **[KymoCore](https://github.com/KymoTrace/kymocore)** | diese Library: Messwerte erfassen und senden |
| [KymoProbe](https://github.com/KymoTrace/kymoprobe) | Firmware und Hardwarebeispiele für ESP32, Arduino und STM32 |
| [KymoStudio](https://kymotrace.de/#download) | Desktop-App: empfangen, darstellen, analysieren, exportieren |

## Dokumentation

[Alle Dokumente im Überblick](docs/README.md)

- **[Anleitung und API-Referenz](docs/GUIDE.de.md):** Konfiguration, Scheduling, Transporte und Dimensionierung
- **[Protokoll](docs/PROTOCOL.md):** Byte-Aufbau, CRC, Beispielframes
- **[Portables Beispiel](examples/basic/README.md):** ohne Hardware auf dem PC ausführbar
- **[Kleine Referenzbeispiele](examples/README.md):** portables Init/Main und Arduino-Signalbeispiele
- **[Änderungen](CHANGELOG.md)** · **[Veröffentlichung](docs/PUBLISHING.md)** · **[Mitmachen](docs/CONTRIBUTING.de.md)**

## Lizenz

Copyright (c) 2026 Christof Seidel. KymoCore steht unter der
[MIT-Lizenz](LICENSE): frei für jede Nutzung, auch in kommerzieller Firmware und
in Geräten, ohne den eigenen Quellcode offenzulegen. Jede Version behält die
Lizenz, unter der sie veröffentlicht wurde: 6.2.0 bis 7.1.0 unter GPLv3 oder
kommerzieller Lizenz, bis 6.1.0 unter MIT.
