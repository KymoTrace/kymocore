# KymoCore-Konfigurator

Erstellt die Build-Konfiguration für **KymoCore 8** (Konfigurations-API 2): welche
Features einkompiliert werden, welche Kanäle gesendet werden und welche Funktionen der
Anwendung KymoCore mit der Hardware verbinden. Der Konfigurator ist ein optionales Entwicklungswerkzeug. Python-Engine und CLI benötigen nur die Standardbibliothek; PySide6 wird ausschließlich für die Widgets-Oberfläche gebraucht. Firmware-Builds verwenden feste erzeugte C/C++-Snapshots und starten weder Python noch Qt.

## Installation und Start

Mit Python ab 3.12 im KymoCore-Repository:

```powershell
python -m venv .venv-configurator
.venv-configurator\Scripts\python -m pip install -e ".\tools\configurator[gui]"
.venv-configurator\Scripts\python -m kymo_configurator new kymo.project.json --name KymoProbe
.venv-configurator\Scripts\python -m kymo_configurator gui kymo.project.json
```

## Zwei Arbeitsweisen

- **Geführte Einrichtung** (`gui --mode guided`): fragt zuerst nach den Zielen. Zur Auswahl stehen
  Werte über der Zeit, X/Y- oder X/Y/Z-Punkte, Execution-Tracing, Parameter, Live-Variablen und
  Speichertelemetrie. Die folgenden Schritte richten sich nach dieser Auswahl. Fortgeschrittene Optionen behalten
  sichere Defaults; ein Schritt mit offenen Problemen lässt sich nicht vorwärts verlassen.
- **Profi-Modus** (`gui --mode professional`): alle Einstellungen auf einmal, nach Themen
  gegliedert, mit Live-Status je Thema (✓/⚠/✖), Problemen direkt am Feld, einer
  Prüfseite mit den effektiven Makros und einer Vorschau der erzeugten Dateien.

Ohne `--mode` bietet eine Startseite beide an. Die Oberfläche gibt es auf Englisch und Deutsch: `--lang en|de` oder die Sprachauswahl in der Werkzeugleiste (wird gemerkt); ohne Auswahl gilt die Systemsprache. Auch die Prüfmeldungen erscheinen in der Oberfläche in der gewählten Sprache; CLI- und `--json`-Ausgabe bleiben englisch. Beide Modi bearbeiten dasselbe Projekt,
ein Wechsel ist jederzeit möglich. Jede Einstellung zeigt eine verständliche Erklärung und
das betroffene C-Makro, Konfigurationsfeld oder die Funktionssignatur (in der geführten Einrichtung als Tooltip, damit Einsteiger nicht von Makronamen abgelenkt werden).

Für die GUI zusätzlich `pip install -e "tools/configurator[gui]"` ausführen. Unterstützt wird PySide6 `>=6.8.3,<6.10`; getestet wurde hier Python 3.12.9 mit PySide6 6.9.3.

## CLI

```text
python -m kymo_configurator validate kymo.project.json --profile development
python -m kymo_configurator generate kymo.project.json --profile development --out generated/kymo/development
python -m kymo_configurator check kymo.project.json --profile development --out generated/kymo/development
python -m kymo_configurator.build_check compile_commands.json
python -m kymo_configurator migrate old.project.json  --output kymo.project.json
python -m kymo_configurator init-port kymo.project.json --out src/kymo_port
python -m kymo_configurator gui kymo.project.json
```

Diagnosen haben stabile Codes und Feldpfade; `validate --json` liefert JSON. Validierung und `check` schreiben keine Dateien. `migrate` hebt Projekte von Schema 1 (KymoCore 6.x) auf Schema 2 (KymoCore 7.0) und schreibt standardmäßig eine neue Datei, damit die Eingabe erhalten bleibt; die GUI aktualisiert ältere Projekte beim Öffnen. Die Generierung legt einen unveränderlichen Stand unter `generations/<sha256>/` an und schaltet `active_generation.json` atomar um. `--force` ist nötig, wenn eine derzeit ausgewählte generatorverwaltete Datei manuell verändert wurde.

`build_check` verwendet die Compiler und Argumentlisten aus einer vertrauenswürdigen `compile_commands.json`. Der Präprozessor ermittelt Feature-Makros, Größen und den tatsächlich eingebundenen Konfigurationsheader je Übersetzungseinheit, die KymoCore nutzt.

`init-port` und **Port-Datei erzeugen…** unter **Callbacks & Transport**
schreiben `kymo_port.h` und `kymo_port.cpp` für das aktive Profil in ein neues
Verzeichnis. Das Ziel wählst du mit `port.board`:

- `generic` (Standard) erzeugt Vorlagen mit Compile-Sperre. Implementiere die Callbacks vor dem Build.
- `arduino` und `esp32_arduino` nutzen `millis()` und kopieren pro Schreibaufruf
  höchstens `availableForWrite()` Bytes. Starte `Serial` in `setup()` oder wähle
  mit `KYMO_PORT_SERIAL` einen anderen seriellen Port. Trage deine Messwerte im
  Plot-Sample-Callback ein. Trace verwendet eine 1-MHz-Uhr (`micros()` auf
  Arduino, `esp_timer_get_time()` auf ESP32) und eine Session-ID. Der ESP32
  liefert Kern-ID und Spinlock. Stelle die Anzahl der Trace-Kerne für dein Ziel ein.

Board-Vorgaben füllen leere Callback-Namen und übernehmen eingetragene Namen.
Modulprofile verwenden den 8-Bit-Runtime-Writer und für Mux-Frames den
konfigurierten Trace-Writer. Für Plot und Trace auf demselben seriellen Port wählst
du im Modulmodus `shared_v2`. Core-Profile teilen sich `kymo_port_core_write`
und verwenden für Parameter und Watch `kymo_port_core_read`. Beide Core-Callbacks
geben `size_t` zurück. Das Lesen endet an der Puffergrenze oder sobald keine
Eingabe mehr vorliegt. Board-Code, Parameter- und Memory-Tabellen, Watch-Linkersymbole
sowie konfigurierte Kontextobjekte gehören der Anwendung.

## Firmware-Integration pro Profil

Unter **Ziel & Profil → Firmware-Integration** aktiviert **Gemeinsame
Core-Verbindung** die Core-API von KymoCore 8. In JSON setzt du dafür
`integration` im gewünschten Profil auf `"core"`. Der Standard bleibt
`"modules"`, auch für bestehende Projekte ohne dieses Feld. Beide Modi
verwenden Schema 2.

Die notwendigen Funktionen stehen unter **Callbacks & Transport**.
`core.write` ist standardmäßig `kymo_port_core_write` und verwendet
`size_t` für Byteanzahl und Rückgabewert. Parameter und Watch brauchen
`core.read`. Der Empfangspuffer begrenzt die Verarbeitung pro Main-Aufruf
und ist standardmäßig 64 Byte groß. Wenn der Treiber den Sendepuffer nach
dem Schreibaufruf weiterverwendet, setze `core.write_borrows_buffer` und
hinterlege `core.busy`. Plot, Watch und Memory nutzen `bindings.clock`.

Binde `kymo_generated_config.h` ein und rufe beim Start einmal
`kymo_generated_core_init()` auf. Nach `KYMO_OK` rufst du
`KymoCore_main()` in deiner Firmware-Schleife auf. Der Snapshot stellt die
Transportpuffer, Plot-Kanäle, Watch-Speicherbereiche und Trace-Metadaten bereit.
Bei aktivierten Parametern oder Memory definiert die Anwendung
`const KymoCoreParamConfig kymo_port_parameters` bzw.
`const KymoCoreMemoryConfig kymo_port_memory` mit dauerhaft gültigen Tabellen
und Callback-Kontexten. Der generische Port enthält passende Vorlagen. Der
generierte Header ist aus C und C++ nutzbar.

Watch belegt standardmäßig die Kanäle 248–255. Über
`core.watch_first_channel` und `core.watch_last_channel` kannst du ein
Intervall wählen, das bei Plot, Parametern und Memory frei ist.
Trace sendet über die gemeinsame Core-Verbindung mit den Frame- und
Servicegrenzen von Core. Der separate Trace-Writer und die Mux-Einstellungen
gelten im Modulmodus.

## Dateien und Grenzen

Jeder Snapshot enthält `kymo_user_config.h`, `kymo_generated_config.h/.cpp`, Trace-ID-/Dictionary-Dateien, ein Hashmanifest und Exporte für GCC, CMake und PlatformIO. PlatformIO verwendet `kymo_build_export.py` (globale Includes/Definitionen vor dem Build) und `kymo_build_sources.py` (generierte Quelldatei). Die C++-Datei nutzt die explizite Runtime-API in KymoCore 8: Kanaltabelle und `KymoConfig` mit `channels`, `channel_count`, `clock_ms`, `sample`, `write`, optional `busy`/`service` und konfigurierbaren Benutzerzeigern; `KYMO_MAX_CHANNELS` wird passend zur Kanaltabelle gesetzt. Callback-Implementierungen bleiben in handgepflegtem Portcode.

Der Benutzerheader muss projektweit über `KYMO_USER_CONFIG_HEADER` eingebunden werden, damit Anwendung und Core dieselben Werte erhalten. Für CMake wird `kymo_build_export.cmake` eingebunden und nach Definition beider Targets mit `kymo_configure_targets(application_target core_target)` aufgerufen. GCC-Variablen können in Make eingebunden werden; PlatformIO verwendet die generierten Pre-/Post-Skripte für den Snapshot-Include-Pfad und die generierte CPP-Datei.

Bei Live-Variablen binden alle Exporte auch `kymo_generated_watch.cpp` ein. Enthält der Include-Pfad des Make-Exports Leerzeichen, setze `KYMO_SNAPSHOT_DIR` vor dem Einbinden auf das Snapshot-Verzeichnis.

Ein aktiviertes Trace-Profil erzeugt kanonische Bodies in `kymo_trace_metadata.json` und `kymo_trace_dictionary.json` sowie `kymo_trace_metadata.h` mit C-kompatiblen Bytearrays. Diese Arrays können an `KymoMux_queueAdmin` übergeben werden; die API ergänzt CRC32. Der Dictionary-SHA-256 steht in Metadaten und Header. Ringgrößen und Core-Anzahl werden als Compile-Time-Einstellungen in `kymo_user_config.h` gesetzt; die Admin-Staging-Grenze wird passend zu den generierten Records gewählt (bis zum Core-Limit von 8192 Bytes). Scheduler-, ISR- und Core-State-Vollständigkeit bleiben `false`, solange das Projekt nicht explizit die entsprechenden `trace.port.*_complete`-Angaben setzt und die Portfähigkeiten auf Projektebene als verifiziert markiert. Portnamen erzeugen keine Fähigkeiten- oder RAM-Zusagen.

## Erweitern

Zusätzliche KymoCore-Features kommen als ein Katalog-Abschnitt
plus optionalem Widget, Validator und Renderer hinzu; beide GUI-Modi übernehmen sie
automatisch. Siehe [EXTENDING.md](EXTENDING.md). Das JSON-Format beschreibt
`schema/kymo-project-v2.schema.json`.
