"""Find and remember a compatible local compiler; never download or compile code."""
import hashlib
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile

if __package__:
    from . import school_cli as c
else:
    import school as c


def file_hash(path):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > 128 * 1024 * 1024:
        return None
    return hashlib.sha256(path.read_bytes()).hexdigest()


def version_output(command):
    # No NODE_OPTIONS, RPC URLs, credentials, wallet HOME or shell startup files.
    with tempfile.TemporaryDirectory(prefix='school-compiler-check-') as home:
        try:
            result = subprocess.run(command, capture_output=True, text=True, timeout=10,
                                    cwd=home, env={'PATH': os.defpath, 'HOME': home, 'LANG': 'C'})
            return result.stdout.strip() if result.returncode == 0 else ''
        except (OSError, subprocess.TimeoutExpired):
            return ''


def precheck(school, manifest, soljson=None):
    policy = manifest.get('compilationPolicy')
    if not policy:
        return {'status': 'not-required', 'checks': []}
    release = manifest['build']['solcVersion']
    config_file = school.root / 'lab-toolchains.json'
    config = c.login.read_private(config_file) if config_file.exists() else {'schema': 1, 'compilers': {}}
    c.check(config.get('schema') == 1 and isinstance(config.get('compilers'), dict),
            'Invalid saved lab toolchain configuration.')
    saved = config['compilers'].get(release, {})
    checks = []
    explicit = soljson or os.environ.get('SWARM_SCHOOL_SOLJSON')
    node = shutil.which('node')
    if not node and saved.get('runtimePath') and Path(saved['runtimePath']).is_file():
        node = saved['runtimePath']
    candidates = []
    if explicit:
        candidates.append(Path(explicit).expanduser())
    else:
        if saved.get('kind') == 'solc-js': candidates.append(Path(saved['compilerPath']))
        roots = [Path.cwd()]
        if __package__: roots.append(Path(__file__).resolve().parents[4])
        for root in dict.fromkeys(roots):
            candidates.extend((root / '.tools' / ('soljson-v' + release + '.js'),
                               root / 'node_modules/solc/soljson.js'))
            candidates.extend(sorted((root / 'work').glob('lab-*/downloads/soljson-v' + release + '.js'))[:20])
    for path in dict.fromkeys(candidates):
        checksum = file_hash(path)
        if checksum is None:
            continue
        if checksum != policy['soljsonSha256']:
            checks.append('A candidate JS compiler did not match the pinned release checksum.')
            continue
        if not node:
            checks.append('Pinned JS compiler found, but Node.js is unavailable.')
            continue
        version = version_output([node, '-e',
            "const s=require(process.argv[1]);process.stdout.write(s.cwrap('solidity_version','string',[])());",
            str(path.resolve())])
        if not version.startswith(release + '+commit.'):
            checks.append('Pinned JS compiler could not report the required version in this environment.')
            continue
        record = {'kind': 'solc-js', 'compilerPath': str(path.resolve()), 'runtimePath': str(Path(node).resolve()),
                  'version': version, 'sha256': checksum, 'provenance': 'official-release-checksum-matched'}
        break
    else:
        record = None
    if explicit:
        c.check(record is not None, 'The specified compiler needs the pinned checksum and a working Node.js runtime. '
                'No compiler path was saved; correct --soljson or SWARM_SCHOOL_SOLJSON.')
    if record is None:
        native = []
        if saved.get('kind') == 'native': native.append(Path(saved['compilerPath']))
        found = shutil.which('solc')
        if found: native.append(Path(found).resolve())
        native.append(Path.home() / '.svm' / release / ('solc-' + release))
        for path in dict.fromkeys(native):
            checksum = file_hash(path)
            if checksum is None or not os.access(path, os.X_OK): continue
            output = version_output([str(path.resolve()), '--version'])
            match = re.search(r'\b(0\.[0-9]+\.[0-9]+\+commit\.[a-fA-F0-9]+(?:\.(?:Linux\.g\+\+|Darwin\.appleclang|Windows\.msvc))?)(?=\s|$)', output)
            if not match or match[1].split('+')[0] != release:
                checks.append('An installed native compiler was incompatible or could not run.')
                continue
            record = {'kind': 'native', 'compilerPath': str(path.resolve()), 'runtimePath': None,
                      'version': match[1], 'sha256': checksum,
                      'provenance': 'installed-tool-version-checked-not-official-checksum-verified'}
            break
    if record is None:
        return {'status': 'unavailable', 'checks': checks + [
            'No runnable compatible local compiler found in saved configuration, local JS candidates, PATH or the versioned Foundry compiler cache.'],
            'reason': 'Provide a local compatible compiler; no automatic download was attempted.'}
    config['compilers'][release] = record
    c.save(config_file, config)
    return dict(record, status='available', checks=checks + ['Compiler version checked; working path saved for reuse.'])
