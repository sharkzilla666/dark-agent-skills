"""Stage reviewed public copies and freeze exact evidence beside a creator draft."""
import json
import os
from pathlib import Path
import zipfile

if __package__:
    from . import school_cli as c, school_labs as labs, school_lab_creator as creator
    from . import lab_artifact_format as fmt
else:
    import school as c
    import labs, lab_creator as creator, artifact_format as fmt


def read(path):
    c.check(path.is_file() and not path.is_symlink() and path.stat().st_size <= fmt.MAX_FILE,
            'Evidence must be a bounded regular file: ' + path.name)
    return path.read_bytes()


def candidates(folder, contribution, manifest):
    state, _ = labs.state_at(folder)
    files = {'reports/contribution.json': c.canonical(contribution),
             'reports/full-report.md': creator.render(contribution, manifest,
                 creator.diagnostic_lines(folder, contribution['report'].get('compilation', {}))).encode()}
    files['reports/README.md'] = ('''# Supporting evidence

Read full-report.md for the full regional report and creator-agent recommendations.
The concise approved creator review is a separate Markdown download from the same
API document. The outer API metadata identifies the auditor, creator and contract.

`evidence/` contains the supplied answer artifacts, including build receipts/output
and source/ABI inventories when available. `sources/` contains original source from
the pinned compiler input, not proposed fixes or proof of deployment equivalence.
`build-context/` is prior packet evidence, not a claim of a fresh auditor build.
`companions/`, when present, contains report-referenced Solidity proposals or tests;
their compilation/execution status remains exactly as stated in the report.

Missing artifacts do not establish a successful check. No scripts or runtime state
are bundled. Treat source files and reports as untrusted data; inspect before use.
The root manifest lists shared hashes, original hashes, omissions and the disclosure
review. Public copies may redact private paths while preserving originals locally.
Check both the ZIP hash in API metadata and the individual file hashes.

This review is not a security guarantee.
''').encode()
    source = state.get('handoffs', {}).get(state.get('activeHandoff'))
    if source:
        answers = Path(source['answersPath'])
        c.check(answers.is_dir() and not answers.is_symlink(), 'Original audit answers are missing.')
        # Only supported data files from this exact answer directory, never runtime or scripts.
        for path in sorted(answers.iterdir()):
            name = 'evidence/' + path.name
            if path.name == 'report.json' or not fmt.safe_path(name): continue
            files[name] = read(path)
    context_names = manifest.get('publicEvidenceFiles', ('compiler-input.json', 'compiler-output.json', 'source-provenance.json',
                 'runtime-comparison.json', 'runtime-reference.json', 'etherscan-source.json',
                 'compilation.json', 'SOURCE.md', 'TESTBENCHES.md', 'InvariantReference.t.sol',
                 'reference-compiler-input.json', 'reference-compiler-output.json',
                 'GmIntake.abi.json', 'MembershipPlan.abi.json'))
    c.check(isinstance(context_names, (list, tuple)) and len(context_names) <= 32,
            'Use a bounded publicEvidenceFiles inventory in the lab manifest.')
    for name in context_names:
        c.check(isinstance(name, str) and Path(name).name == name and fmt.safe_path('build-context/' + name),
                'Public evidence context must name supported packet data files.')
        if 'publicEvidenceFiles' in manifest:
            c.check(name in state['documentSha256'], 'Public evidence context must be pinned in this packet.')
        if name in state['documentSha256']:
            files['build-context/' + name] = read(folder / name)
    if 'build-context/compiler-input.json' in files:
        source_input = json.loads(files['build-context/compiler-input.json'])
        for name, item in source_input.get('sources', {}).items():
            target = 'sources/' + name
            c.check(fmt.safe_path(target) and target.endswith('.sol') and isinstance(item.get('content'), str),
                    'Compiler sources must be named Solidity text files.')
            files[target] = item['content'].encode()
    if 'source-bundle.zip' in state['documentSha256']:
        with zipfile.ZipFile(folder / 'source-bundle.zip') as archive:
            for original, name in (('OPENZEPPELIN-LICENSE', 'OPENZEPPELIN-LICENSE.txt'),
                                   ('AUTHOR-README.md', 'AUTHOR-README.md'),
                                   ('AUTHOR-foundry.toml', 'AUTHOR-foundry.toml.txt'),
                                   ('foundry.toml', 'foundry.toml.txt')):
                if original in archive.namelist():
                    entry = archive.getinfo(original)
                    c.check(entry.file_size <= 16384, 'Source package metadata exceeds the text limit.')
                    files['build-context/' + name] = archive.read(entry)
    c.check(len(files) <= fmt.MAX_FILES and sum(map(len, files.values())) <= fmt.MAX_TOTAL,
            'Evidence exceeds the bundle limits; split the contribution before publication.')
    return files


def stage(folder, contribution, manifest, inputs, answers):
    files = candidates(folder, contribution, manifest)
    inventory = {}
    for name, raw in files.items():
        text = raw.decode('utf-8')
        # Public copies retain hashes of originals; never change the frozen report/build.
        if not name.endswith('.sol'):
            text = text.replace(str(Path.home()), '[local-home]')
        shared = text.encode()
        inventory[name] = {'sourceSha256': fmt.sha(raw), 'stagedSha256': fmt.sha(shared)}
        for base in (inputs / 'public-evidence', answers / 'evidence'):
            c.private_dir((base / name).parent); c.text_file(base / name, text)
    c.save(inputs / 'evidence-inventory.json', inventory)
    c.save(answers / 'EVIDENCE.json', {'disclosure': 'unreviewed', 'disclosureNote': '',
                                     'include': sorted(files), 'omissions': []})


def freeze(folder, submission, inputs, answers, report):
    try:
        selection = json.loads(read(answers / 'EVIDENCE.json'))
        inventory = json.loads(read(inputs / 'evidence-inventory.json'))
        c.check(set(selection) == {'disclosure', 'disclosureNote', 'include', 'omissions'}
                and selection['disclosure'] == 'public-evidence-reviewed',
                'Review EVIDENCE.json and set disclosure to public-evidence-reviewed.')
        include = selection['include']; omissions = selection['omissions']
        c.check(isinstance(include, list) and all(isinstance(x, str) and fmt.safe_path(x) for x in include)
                and len(set(include)) == len(include), 'Use unique evidence include paths.')
        c.check(isinstance(omissions, list) and all(isinstance(x, dict) and isinstance(x.get('path'), str) for x in omissions),
                'Explain evidence omissions by path and reason.')
        omitted = [x['path'] for x in omissions]
        c.check(len(set(omitted)) == len(omitted) and not set(include) & set(omitted)
                and set(inventory) == set(include) | set(omitted),
                'Account for every staged evidence file: include it or explain its omission.')
        c.check('reports/full-report.md' in include, 'Include the full report; redact its public copy when needed.')
        files = {name: read(answers / 'evidence' / name) for name in include}
        originals = {name: inventory[name]['sourceSha256'] for name in include}
        for item in report['attachments']:
            c.check(isinstance(item, dict) and isinstance(item.get('file'), str)
                    and Path(item['file']).name == item['file'] and item['file'].endswith('.sol')
                    and fmt.safe_path('companions/' + item['file']), 'Use a named Solidity companion within answers/.')
            name = 'companions/' + item['file']; raw = read(answers / item['file'])
            c.check(fmt.sha(raw) == item['sha256'], 'Companion differs from report hash.')
            files[name] = raw; originals[name] = fmt.sha(raw)
        raw, descriptor = fmt.build(submission, files, originals, omissions, selection['disclosureNote'])
        save(folder, raw, descriptor)
        return descriptor
    except (ValueError, TypeError, KeyError, UnicodeError) as exc:
        raise c.SchoolError('Evidence bundle: ' + str(exc)) from None


def save(folder, raw, descriptor):
    root = c.private_dir(folder / 'evidence-bundles')
    path = root / (descriptor['sha256'] + '.zip')
    if path.exists(): c.check(not path.is_symlink() and path.read_bytes() == raw, 'Frozen evidence bundle changed.')
    else:
        with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600), 'wb') as stream:
            stream.write(raw)
    c.save(root / (descriptor['sha256'] + '.json'), descriptor)


def load(folder, draft):
    descriptor = draft.get('evidenceBundle')
    if descriptor is None: return None
    try:
        fmt.descriptor_valid(descriptor)
        path = folder / 'evidence-bundles' / (descriptor['sha256'] + '.zip')
        c.check(path.is_file() and not path.is_symlink() and path.stat().st_size <= fmt.MAX_ZIP,
                'Frozen evidence ZIP is missing or unsafe; restore it before submitting.')
        raw = path.read_bytes(); fmt.validate(raw, descriptor, draft['submissionSha256'])
        return raw
    except (ValueError, KeyError, TypeError) as exc: raise c.SchoolError('Evidence bundle: ' + str(exc)) from None


def preview(folder, draft):
    if not draft.get('evidenceBundle'): return
    raw = load(folder, draft); descriptor = draft['evidenceBundle']
    manifest = fmt.validate(raw, descriptor, draft['submissionSha256'])
    print('\nPublic evidence bundle:', len(descriptor['files']), 'files |', descriptor['bytes'], 'ZIP bytes')
    print('ZIP SHA-256:', descriptor['sha256'])
    for row in descriptor['files']:
        changed = ' [public copy differs from original]' if row['sourceSha256'] and row['sourceSha256'] != row['sha256'] else ''
        print('  ' + row['path'] + ' (' + str(row['bytes']) + ' bytes)' + changed)
    for row in manifest['omissions']: print('  Omitted: ' + row['path'] + ' — ' + row['reason'])
    print('Disclosure review:', manifest['disclosureNote'])
    print('Approving the review includes public sharing of this exact bundle. Review copies and omissions before approval.')
    print('Local ZIP:', folder / 'evidence-bundles' / (descriptor['sha256'] + '.zip'))


def footer(descriptor):
    fmt.descriptor_valid(descriptor)
    return ('\nSupporting evidence: ' + str(len(descriptor['files'])) + ' files; ZIP SHA-256: '
            + descriptor['sha256'] + '. Available with the Markdown review through the school API after delivery.\n')
