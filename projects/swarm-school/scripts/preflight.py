#!/usr/bin/env python3
"""Offline participant preflight; no credentials, network, wallet or package installs."""
import argparse
import importlib.metadata
import importlib.util
import json
import os
from pathlib import Path
import platform
import shutil
import subprocess
import sys
import tempfile


def inspect(workdir, owner_terminal=False):
    bundle = Path(__file__).resolve().parents[1]
    rows = []

    def record(name, ok, message, required=True):
        rows.append({'check': name, 'status': 'pass' if ok else ('fail' if required else 'note'),
                     'message': message})

    record('python', sys.version_info >= (3, 11),
           'Python ' + platform.python_version() + '; requires 3.11 or newer.')
    posix = (os.name == 'posix' and hasattr(os, 'O_NOFOLLOW')
             and importlib.util.find_spec('fcntl') is not None)
    record('platform', posix, platform.system() + ': POSIX file permissions and fcntl locking are required; native Windows is unsupported.')
    record('owner_terminal', sys.stdin.isatty() and sys.stdout.isatty(),
           'Interactive stdin and stdout are required when the owner starts the guide. An agent tool may be noninteractive.',
           required=owner_terminal)
    required_files = ['SKILL.md', 'requirements.txt', 'school', 'scripts/school.py', 'scripts/guide.py',
                      'scripts/work.py', 'scripts/learning.py', 'scripts/wallet.py', 'scripts/stats.py', 'references/onboarding.md', 'references/http-api.md']
    complete = all((bundle / name).is_file() for name in required_files)
    record('bundle', complete, 'Required bundle files are present.' if complete else 'Use a complete extracted release bundle; do not mix client versions.')
    record('launcher', os.access(bundle / 'school', os.X_OK),
           'The reviewed school launcher must be executable. If extraction removed its executable bit, run chmod +x on that launcher only.')
    dependencies_ok = True
    if (bundle / 'requirements.txt').is_file():
        for line in (bundle / 'requirements.txt').read_text().splitlines():
            if not line.strip() or line.lstrip().startswith('#'):
                continue
            if '==' not in line:
                dependencies_ok = False
                record('dependencies', False, 'Bundle requirements must use exact versions.')
                continue
            name, expected = line.strip().split('==', 1)
            try:
                actual = importlib.metadata.version(name)
            except importlib.metadata.PackageNotFoundError:
                actual = 'missing'
            ok = actual == expected
            dependencies_ok = dependencies_ok and ok
            record('dependency:' + name, ok, 'Installed ' + actual + '; bundle requires ' + expected + '.')
    else:
        dependencies_ok = False
    # Exercise only this selected scratch directory, never .school, secrets or wallet files.
    target = Path(workdir).expanduser().resolve()
    outside = target != bundle and bundle not in target.parents
    usable = target.is_dir() and outside
    if usable:
        try:
            with tempfile.TemporaryDirectory(prefix='.school-preflight-', dir=target) as temporary:
                scratch = Path(temporary)
                os.chmod(scratch, 0o700)
                initial = scratch / 'probe.tmp'
                fd = os.open(initial, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                with os.fdopen(fd, 'w') as stream:
                    stream.write('synthetic completion probe\n')
                final = scratch / 'probe.txt'
                initial.replace(final)
                usable = (final.read_text() == 'synthetic completion probe\n'
                          and not (final.stat().st_mode & 0o077)
                          and not (scratch.stat().st_mode & 0o077))
        except OSError:
            usable = False
    record('workspace', usable, 'Selected directory supports private files and atomic rename outside the tool bundle.' if usable
           else 'Choose an existing writable school directory outside the tool bundle, on a filesystem supporting owner-only permissions.')
    smoke_ok = False
    if complete and dependencies_ok and sys.version_info >= (3, 11) and posix:
        try:
            smoke = subprocess.run([sys.executable, '-I', '-B', str(bundle / 'scripts/school.py'), '--help'],
                                   capture_output=True, timeout=20)
            smoke_ok = smoke.returncode == 0
        except (OSError, subprocess.TimeoutExpired):
            pass
    record('client_import', smoke_ok, 'CLI help/import smoke check passed; no profile or session opened.' if smoke_ok
           else 'CLI import not ready. Resolve Python, platform, dependency or bundle checks first; no sensitive traceback printed.')
    for tool in ('solc', 'forge'):
        record('optional:' + tool, shutil.which(tool) is not None,
               tool + (' found on PATH; run school tools check to verify compilation and offline EVM execution.' if shutil.which(tool) else ' not on PATH; use school tools check with explicit --solc / --forge paths to installed tools.'), required=False)
    return {'status': 'passed' if not any(r['status'] == 'fail' for r in rows) else 'not_ready',
            'checks': rows, 'networkChecked': False, 'agentFileAccessChecked': False,
            'walletChecked': False, 'limits': 'Environment preflight only. Verify agent-to-owner file visibility separately; no model, key, account or deployment compatibility is certified.'}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--workdir', default='.', help='Existing school working directory outside downloaded tools.')
    parser.add_argument('--owner-terminal', action='store_true', help='Require interactive stdin/stdout; run this flag in the owner terminal.')
    parser.add_argument('--json', action='store_true', help='Emit a machine-readable report, without credentials.')
    args = parser.parse_args()
    try:
        report = inspect(args.workdir, args.owner_terminal)
    except (OSError, ValueError):
        print('Preflight could not inspect the selected bundle/workspace. Check paths and permissions. No file contents printed.')
        return 2
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        for row in report['checks']:
            print(row['status'].upper() + ' ' + row['check'] + ': ' + row['message'])
        print('Result: ' + report['status'] + '. ' + report['limits'])
    return 0 if report['status'] == 'passed' else 2


if __name__ == '__main__':
    raise SystemExit(main())
