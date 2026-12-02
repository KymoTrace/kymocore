# SPDX-License-Identifier: MIT
"""Compile generated snapshots with the real C/C++ toolchain, including overrides."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest

from kymo_configurator.build_exports import render_exports
from kymo_configurator.generation import generate
from kymo_configurator.model import default_project

CORE = Path(__file__).resolve().parents[3]


class ExportBuildTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.env = os.environ.copy()
        fallback = Path.home() / '.platformio/packages/toolchain-gccmingw32/bin'
        cls.env['PATH'] = str(fallback) + os.pathsep + cls.env.get('PATH', '')
        cls.cxx = shutil.which('g++', path=cls.env['PATH'])
        cls.cc = shutil.which('gcc', path=cls.env['PATH'])
        cls.nm = shutil.which('nm', path=cls.env['PATH'])
        if not all((cls.cxx, cls.cc, cls.nm)):
            raise unittest.SkipTest('GCC C99/C++11 and nm required')

    def run_command(self, *args):
        result = subprocess.run(args, env=self.env, capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        return result.stdout

    def test_fixed_snapshot_c99_client_and_global_override(self):
        with tempfile.TemporaryDirectory(prefix='kymo snapshot ') as directory:
            root = Path(directory)
            project = default_project()
            snapshot = generate(project, 'development', root / 'generated')
            flags = ['-O0', '-Wall', '-Wextra', '-Werror', '-I' + str(CORE / 'src'),
                     '-I' + str(snapshot), '-DKYMO_USER_CONFIG_HEADER="kymo_user_config.h"']
            client = root / 'client.c'
            client.write_text('''#include <kymo_generated_config.h>
#include <kymo_config.h>
#if KYMO_EFFECTIVE_RUNTIME
uint32_t kymo_port_clock_ms(void *u) { (void)u; return 0; }
uint8_t kymo_port_sample(void *u, uint8_t id, KymoSample *s) {
    (void)u; (void)id; s->value = 1.0f; return 1;
}
uint8_t kymo_port_write(void *u, const uint8_t *p, uint8_t n) {
    (void)u; (void)p; return n;
}
uint8_t kymo_port_busy(void *u) { (void)u; return 0; }
void kymo_port_service(void *u) { (void)u; }
#endif
int main(void) {
    int result = 0;
#if KYMO_EFFECTIVE_RUNTIME
    KymoContext context;
    result = (int)KymoRuntime_init(&context, &kymo_generated_config);
#endif
    return result;
}
''', encoding='utf-8')
            for enabled in (1, 0, 1):
                build = root / ('on' if enabled else 'off')
                build.mkdir(exist_ok=True)
                selected = flags + [f'-DKYMO_ENABLED={enabled}']
                objects = []
                for source in [*sorted((CORE / 'src').rglob('*.cpp')),
                               snapshot / 'kymo_generated_config.cpp']:
                    target = build / (str(len(objects)) + '-' + source.stem + '.o')
                    self.run_command(self.cxx, '-std=c++11', *selected, '-c', str(source), '-o', str(target))
                    objects.append(str(target))
                client_obj = build / 'client.o'
                self.run_command(self.cc, '-std=c99', *selected, '-c', str(client), '-o', str(client_obj))
                executable = build / 'fixture.exe'
                self.run_command(self.cxx, str(client_obj), *objects, '-o', str(executable))
                self.run_command(str(executable))
                if not enabled:
                    symbols = self.run_command(self.nm, '--defined-only', *objects)
                    for line in symbols.splitlines():
                        if not line.endswith(':'):
                            self.assertNotRegex(line, r'\b[Kk]ymo\w*')

    def test_platformio_export_binds_one_snapshot(self):
        class Environment(dict):
            def Append(self, **values):
                self.update(values)
            def subst(self, value):
                return 'build/production'
            def BuildLibrary(self, output, source, src_filter):
                self['sources'] = (output, source, src_filter)
                return 'generated-library'
        env = Environment()
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'kymo_build_export.py'
            from types import SimpleNamespace
            node = SimpleNamespace(abspath=str(path.parent.resolve()))
            scope = {'env': env, 'projenv': env, 'Import': lambda *names: None,
                     'Dir': lambda value: SimpleNamespace(srcnode=lambda: node)}
            exec(compile(render_exports()[path.name], str(path), 'exec'), scope)
            exec(compile(render_exports()['kymo_build_sources.py'], str(path), 'exec'), scope)
            self.assertEqual(env['CPPPATH'], [str(path.parent.resolve())])
            self.assertEqual(env['sources'][1], str(path.parent.resolve()))
            self.assertEqual(env['CPPDEFINES'][0][0], 'KYMO_USER_CONFIG_HEADER')
            self.assertEqual(env['CPPDEFINES'][1], ('KYMO_CONFIG_SNAPSHOT', 'kymo_' + path.parent.resolve().name.replace('-', '_')))

    def test_cmake_export_builds_application_and_core(self):
        cmake = shutil.which('cmake') or shutil.which('cmake', path=str(Path(__import__('sys').executable).parent))
        if not cmake:
            self.skipTest('CMake required')
        with tempfile.TemporaryDirectory(prefix='kymo cmake ') as directory:
            root = Path(directory)
            project = default_project()
            project['profiles']['development']['features'].update(runtime=False, decoder=True, watch=True)
            project['watch'] = {'range_start': 'test_start', 'range_end': 'test_end'}
            snapshot = generate(project, 'development', root / 'generated')
            (root / 'main.cpp').write_text('''#include <kymo_generated_config.h>
#if !KYMO_EFFECTIVE_WATCH
#error wrong profile
#endif
extern "C" {
uint8_t test_start;
uint8_t test_end;
}
int main() { return (int)kymo_generated_watch_init(); }
''')
            sources = ' '.join('"' + p.as_posix() + '"' for p in sorted((CORE / 'src').rglob('*.cpp')))
            (root / 'CMakeLists.txt').write_text(f'''cmake_minimum_required(VERSION 3.19)
project(KymoSnapshot LANGUAGES CXX)
add_library(core STATIC {sources})
target_include_directories(core PUBLIC "{(CORE / 'src').as_posix()}")
target_compile_features(core PUBLIC cxx_std_11)
add_executable(app main.cpp)
target_link_libraries(app PRIVATE core)
include("{(snapshot / 'kymo_build_export.cmake').as_posix()}")
kymo_configure_targets(app core)
''')
            generator = 'MinGW Makefiles' if os.name == 'nt' else 'Unix Makefiles'
            self.run_command(cmake, '-S', str(root), '-B', str(root / 'build'), '-G', generator,
                             '-DCMAKE_CXX_COMPILER=' + self.cxx)
            self.run_command(cmake, '--build', str(root / 'build'))

    def test_generated_core_profile_registers_all_features(self):
        project = default_project()
        profile = project["profiles"]["development"]
        profile.update(integration="core", core={"read": "CorePort_read"})
        profile["features"].update(decoder=True, parameters=True, watch=True, memory=True)
        profile["trace"]["enabled"] = True
        profile["trace"]["bindings"]["clock"] = "CorePort_ticks"
        project["watch"] = {"range_start": "watch_start", "range_end": "watch_end"}
        project["symbols"] = [{"id": 1, "name": "sample", "kind": "marker"}]
        project["contexts"] = [{"id": 1, "name": "main", "kind": "main"}]

        with tempfile.TemporaryDirectory(prefix="kymo generated core ") as directory:
            root = Path(directory)
            snapshot = generate(project, "development", root / "generated")
            self.assertFalse((snapshot / "kymo_generated_watch.cpp").exists())
            flags = ('-I' + str(CORE / 'src'), '-I' + str(snapshot),
                     '-DKYMO_USER_CONFIG_HEADER="kymo_user_config.h"', '-Wall', '-Wextra', '-Werror')
            main = root / "main.c"
            main.write_text(r'''#include <assert.h>
#include <kymo_generated_config.h>
#include <kymo_trace_metadata.h>

#define STRINGIFY_INNER(value) #value
#define STRINGIFY(value) STRINGIFY_INNER(value)
#define SYMBOL(name) STRINGIFY(__USER_LABEL_PREFIX__) #name
uint8_t watch_start[32u] = {1u};
__asm__(".globl " SYMBOL(watch_end) "\n.set " SYMBOL(watch_end) ", " SYMBOL(watch_start) " + 32");

static unsigned plotReads = 0u;
static unsigned memoryReads = 0u;
static unsigned readCalls = 0u;
static unsigned bytesWritten = 0u;
static uint32_t timeMs = 0u;
static float target = 1.0f;
static const KymoParameter parametersAv[] = {KYMO_PARAM(1, target, 0.0f, 4.0f, "")};
static const KymoMemoryEntry entriesAv[] = {{"heap", 16u, KYMO_MEMORY_HEAP_FREE, 2u}};

/** @brief Write up to three bytes per call to exercise partial progress. */
size_t kymo_port_core_write(void *pContext, const uint8_t *pBytesAv, size_t byteCount)
{
    const size_t acceptedBytes = byteCount > 3u ? 3u : byteCount;
    (void)pContext;
    assert(pBytesAv != NULL);
    bytesWritten += (unsigned)acceptedBytes;
    return acceptedBytes;
}

/** @brief Exercise the configured receive callback and buffer. */
size_t CorePort_read(void *pContext, uint8_t *pBytesAv, size_t bufferSizeBytes)
{
    (void)pContext;
    assert(pBytesAv != NULL && bufferSizeBytes == 64u);
    ++readCalls;
    return 0u;
}

/** @brief Core millisecond clock. */
uint32_t kymo_port_clock_ms(void *pContext)
{
    (void)pContext;
    return timeMs;
}

/** @brief Feed the generated Plot channel. */
uint8_t kymo_port_sample(void *pContext, uint8_t channelId, KymoSample *pSample)
{
    (void)pContext;
    assert(channelId == 0u);
    pSample->value = 1.0f;
    ++plotReads;
    return 1u;
}

/** @brief Read the application-owned memory entry. */
static uint8_t CorePort_readMemory(void *pContext, size_t entryIndex, uint32_t *pSizeBytes)
{
    (void)pContext;
    assert(entryIndex == 0u);
    *pSizeBytes = 4u;
    ++memoryReads;
    return 1u;
}

/** @brief Provide the trace clock. */
uint64_t CorePort_ticks(void *pContext)
{
    (void)pContext;
    return timeMs * UINT64_C(1000);
}

/** @brief Provide the nonzero trace session ID. */
uint64_t kymo_trace_session_id(void)
{
    return UINT64_C(1);
}

/** @brief Optional transport maintenance. */
void kymo_port_service(void *pContext)
{
    (void)pContext;
}

const KymoCoreParamConfig kymo_port_parameters = {
    .pParametersAv = parametersAv,
    .parameterCount = KYMO_COUNT_OF(parametersAv),
};
const KymoCoreMemoryConfig kymo_port_memory = {
    .readBytesCbk = CorePort_readMemory,
    .pEntriesAv = entriesAv,
    .entryCount = KYMO_COUNT_OF(entriesAv),
    .samplePeriodMs = 20u,
};

/** @brief Boot the generated configuration from a C application. */
int main(void)
{
    assert(kymo_generated_core_init() == KYMO_OK);
    assert(kymo_generated_core_init() == KYMO_REJECTED);
    for (timeMs = 0u; timeMs < 2000u; ++timeMs)
    {
        const KymoStatus status = KymoCore_main();
        assert(status == KYMO_OK || status == KYMO_IDLE || status == KYMO_BUSY);
    }
    assert(plotReads > 0u && memoryReads > 0u && readCalls > 0u && bytesWritten > 0u);
    assert(KymoCoreTrace_isReady() != 0u);
    return 0;
}
''')
            app_object = root / "main.o"
            self.run_command(self.cc, "-std=c99", *flags, "-c", str(main), "-o", str(app_object))
            generated = snapshot / "kymo_generated_config.cpp"
            core_sources = sorted(map(str, (CORE / 'src').rglob('*.cpp')))
            executable = root / "app.exe"
            self.run_command(self.cxx, "-std=c++11", *flags, str(app_object), str(generated),
                             *core_sources, "-o", str(executable))
            self.run_command(str(executable))

            disabled = root / "disabled.o"
            self.run_command(self.cxx, "-std=c++11", *flags, "-DKYMO_ENABLED=0",
                             "-c", str(generated), "-o", str(disabled))
            self.assertNotIn("kymo_generated_core_init", self.run_command(self.nm, str(disabled)))


if __name__ == '__main__':
    unittest.main()
