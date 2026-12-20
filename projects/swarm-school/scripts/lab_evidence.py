"""Declared compilation and test evidence for audit reports, never a tool runner."""
import re

if __package__:
    from . import school_cli as c
else:
    import school as c


def compilation(build=None):
    build = build or {'solcVersion': '0.8.28', 'evmVersion': 'cancun'}
    return {'status': 'not-run', 'compiledLocally': False, 'compilerVersion': build['solcVersion'],
            'evmVersion': build['evmVersion'], 'optimizerEnabled': None, 'optimizerRuns': None, 'viaIR': None,
            'settingsMatch': 'unverified', 'command': [], 'sourceSha256': None,
            'outputSha256': None, 'evidence': [], 'reason': 'Local compilation has not been performed.'}


def validate_compilation(value, build=None):
    base_fields = set(compilation())
    execution_fields = {'executionEnvironment', 'executionProvider'}
    c.check(isinstance(value, dict) and set(value) in (base_fields, base_fields | execution_fields),
            'Use the complete compilation record; hosted builds also identify executionEnvironment and executionProvider.')
    c.check(value['status'] in ('not-run', 'unavailable', 'passed', 'failed')
            and type(value['compiledLocally']) is bool, 'Declare local compilation status explicitly.')
    # solc reports a platform/toolchain suffix in its full version (including the
    # official WASM compiler used by the packet). Preserve it as evidence.
    version_pattern = (r'0\.[0-9]+\.[0-9]+(?:\+commit\.[a-fA-F0-9]+'
                       r'(?:\.(?:Emscripten\.clang|Linux\.g\+\+|Darwin\.appleclang|Windows\.msvc))?)?')
    c.check(isinstance(value['compilerVersion'], str) and re.fullmatch(version_pattern, value['compilerVersion'])
            and isinstance(value['evmVersion'], str) and value['evmVersion'],
            'Record the compiler release or full solc version (for example '
            '0.8.28+commit.7893614a.Emscripten.clang) and the EVM target.')
    if build:
        c.check(value['compilerVersion'].split('+')[0] == build['solcVersion']
                and value['evmVersion'] == build['evmVersion'], 'Use the creator compiler and EVM target pinned for this lab.')
    c.check(value['settingsMatch'] in ('unverified', 'creator-matched'),
            'Set compilation.settingsMatch to exactly "creator-matched" when evidence supports the supplied '
            'creator settings, or "unverified" otherwise. "matched" is not a valid value. '
            'Matching build settings does not establish full deployment verification.')
    c.check(value['optimizerEnabled'] is None or type(value['optimizerEnabled']) is bool,
            'Record optimizer enabled as boolean or null when unknown.')
    c.check(value['optimizerRuns'] is None or type(value['optimizerRuns']) is int and value['optimizerRuns'] >= 0,
            'Record optimizer runs as a nonnegative integer or null.')
    c.check(value['viaIR'] is None or type(value['viaIR']) is bool, 'Record viaIR as boolean or null.')
    for key in ('command', 'evidence'):
        c.check(isinstance(value[key], list) and all(isinstance(x, str) and x.strip() for x in value[key]),
                'Compilation command and evidence must be string lists.')
    c.check(isinstance(value['reason'], str) and value['reason'].strip(), 'Explain compilation result or why it was not run.')
    executed = value['status'] in ('passed', 'failed')
    environment = value.get('executionEnvironment', 'local' if value['compiledLocally'] else 'none')
    provider = value.get('executionProvider')
    c.check(environment in ('local', 'hosted', 'none') and (environment != 'none') == executed,
            'Compiler execution environment and result disagree; use none when no build ran.')
    c.check(value['compiledLocally'] == (executed and environment == 'local'),
            'Local compilation flag and result disagree.')
    c.check(provider is None or isinstance(provider, str) and 0 < len(provider.strip()) <= 120
            and not any(ord(ch) < 32 for ch in provider), 'Name the build service/provider without credentials.')
    if environment == 'hosted':
        c.check(provider, 'Identify the hosted runtime or service that actually executed compilation.')
    if executed:
        c.check(value['command'] and value['evidence'] and type(value['optimizerEnabled']) is bool
                and type(value['optimizerRuns']) is int and type(value['viaIR']) is bool,
                'An executed compilation needs command, evidence and actual settings.')
        for key in ('sourceSha256', 'outputSha256'):
            c.check(isinstance(value[key], str) and re.fullmatch('[a-f0-9]{64}', value[key]),
                    'Executed compilation requires source and output SHA-256 hashes.')
    if value['settingsMatch'] == 'creator-matched':
        c.check(type(value['optimizerEnabled']) is bool and type(value['optimizerRuns']) is int
                and type(value['viaIR']) is bool and value['evidence'],
                'Creator-matched settings require explicit settings and provenance evidence.')


def describe(value):
    validate_compilation(value)
    return (f"{value['status']} | compiled locally: {str(value['compiledLocally']).lower()} | "
            f"solc {value['compilerVersion']} / EVM {value['evmVersion']} | "
            f"optimizer={value['optimizerEnabled']}, runs={value['optimizerRuns']}, viaIR={value['viaIR']} | "
            f"creator settings: {value['settingsMatch']}; {value['reason']}"
            + (f" | execution: {value['executionEnvironment']} | build provider: {value['executionProvider'] or 'not applicable'}"
               if 'executionEnvironment' in value else ''))


def validate_policy(value, manifest, *, proposed_fix=False, file_sha256=None):
    """New packets prefer actual local/hosted builds, with explicit blockers otherwise.

    These are evidence declarations, not proof that a compiler was executed.
    Historical packets without the policy retain their original validation.
    """
    policy = manifest.get('compilationPolicy')
    if not policy:
        return
    executed = value['status'] in ('passed', 'failed')
    if proposed_fix and executed:
        c.check(value['sourceSha256'] == file_sha256,
                'Proposed-fix compilation must bind sourceSha256 to the exact attached .sol file hash.')
    if not executed:
        c.check(value['evidence'] and not value['command'] and value['outputSha256'] is None,
                'Check local and available hosted build capabilities first. If neither can compile, '
                'record not-run with capability-check evidence and a concrete reason, '
                'no compilation command and no claimed compiler output hash.')
    if executed:
        build = manifest['build']
        for key in ('optimizerEnabled', 'optimizerRuns', 'viaIR'):
            if build.get(key) is not None:
                c.check(value[key] == build[key], 'Use the pinned creator build settings for local compilation.')
