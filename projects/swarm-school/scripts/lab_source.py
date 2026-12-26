"""Explicit public source download into a per-profile Git cache; no checkout or execution."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

if __package__:
    from . import school_cli as c, school_lab_rounds as rounds, school_lab_setup as setup
else:
    import school as c
    import lab_rounds as rounds, lab_setup as setup


def destination(school, lab_id):
    return rounds.local_path(school.root / 'labs' / c.safe_id(lab_id) / '.source' / 'creator')


def clone_url(value):
    kind = rounds.source_kind(value)
    if kind == 'github-gist': return 'https://gist.github.com/' + value.rsplit('/', 1)[1] + '.git'
    return value if value.endswith('.git') else value + '.git'


def run_git(cwd, *args):
    executable = shutil.which('git')
    c.check(executable, 'Install Git or choose an existing clone.')
    env = {'PATH': os.defpath, 'HOME': '/dev/null', 'LANG': 'C', 'LC_ALL': 'C',
           'GIT_CONFIG_NOSYSTEM': '1', 'GIT_CONFIG_GLOBAL': '/dev/null', 'GIT_TERMINAL_PROMPT': '0',
           'GIT_NO_LAZY_FETCH': '1', 'GIT_LFS_SKIP_SMUDGE': '1'}
    command = [executable, '--no-replace-objects', '-c', 'core.hooksPath=/dev/null', '-c', 'core.fsmonitor=false',
               '-c', 'credential.helper=', '-c', 'credential.interactive=false', '-c', 'http.extraHeader=',
               '-c', 'http.sslVerify=true', '-c', 'http.followRedirects=false', '-c', 'protocol.allow=never',
               '-c', 'protocol.https.allow=always', '-c', 'transfer.fsckObjects=true', '-C', str(cwd), *args]
    try:
        result = subprocess.run(command, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=45)
    except (OSError, subprocess.TimeoutExpired):
        raise c.SchoolError('Public source download failed or timed out. No profile path was saved. Retry with network access, or choose an existing clone.') from None
    if result.returncode:
        diagnostic = result.stderr.lower()
        reason = ('DNS lookup failed.' if b'could not resolve' in diagnostic else
                  'Connection failed.' if b'failed to connect' in diagnostic or b'network is unreachable' in diagnostic else
                  'The remote source could not be downloaded.')
        raise c.SchoolError(reason + ' No credentials were requested and no profile path was saved. Retry from a terminal with network access, or choose an existing clone. Raw Git diagnostics withheld.')


def prepare(school, lab_id):
    saved = setup.ensure(school, lab_id)
    setup.validate(saved, lab_id)
    c.check(saved['repositoryUrl'] and saved['revision'] and saved['scope'], 'Set the creator URL, full revision and scope before downloading.')
    target = destination(school, lab_id)
    if saved['repoPath'] and rounds.local_path(saved['repoPath']) != target:
        raise c.SchoolError('An external clone is already saved. Keep it, or update Lab setup explicitly.')
    parent = c.private_dir(target.parent)
    receipt_path = parent / 'source-receipt.json'
    expected = {'schema': 1, 'repositoryUrl': saved['repositoryUrl'], 'revision': saved['revision'],
                'scope': sorted(set(saved['scope']))}
    if target.exists():
        c.check(receipt_path.exists(), 'Default folder already exists without its download receipt. It was not changed; select it as an existing clone after inspection.')
        receipt = rounds.read_json(receipt_path)
        c.check(all(receipt.get(key) == value for key, value in expected.items()),
                'Default source cache has a different revision/setup. Existing data was preserved; update its Git objects separately or choose another clone.')
        _, files = rounds.snapshot(target, saved['revision'], saved['scope'])
        c.check(rounds.inventory(files) == receipt.get('sourceFiles'), 'Cached source differs from its receipt.')
    else:
        temporary = Path(tempfile.mkdtemp(prefix='.download-', dir=parent))
        try:
            url = clone_url(saved['repositoryUrl']); clone = temporary / 'repository'
            print('Downloading public Git objects for the saved revision. No source checkout, hooks, submodules or project commands will run.')
            run_git(temporary, 'clone', '--template=', '--depth=1', '--no-checkout', '--no-recurse-submodules',
                    '--no-local', '--origin', 'creator', '--', url, str(clone))
            try: rounds.git(clone, 'cat-file', '-e', saved['revision'] + '^{commit}')
            except c.SchoolError:
                run_git(clone, 'fetch', '--depth=1', '--no-tags', '--no-recurse-submodules', '--', url, saved['revision'])
            _, files = rounds.snapshot(clone, saved['revision'], saved['scope'])
            c.check(not target.exists(), 'Default folder appeared during download; existing data was preserved.')
            os.rename(clone, target)
            c.save(receipt_path, dict(expected, sourceFiles=rounds.inventory(files),
                                     mode='git-object-cache-no-checkout', freshness='requested-pin-only-not-latest',
                                     credentialsUsed=False, projectCodeExecuted=False))
        finally:
            if temporary.exists(): shutil.rmtree(temporary)
    saved['repoPath'] = str(target)
    setup.save(school, lab_id, saved)
    return saved
