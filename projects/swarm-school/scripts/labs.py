"""Local, data-driven lab packets and receipts. No network, model or wallet calls."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import tempfile

if __package__:
    from . import school_cli as c
else:
    import school as c

CATALOG = Path(__file__).resolve().parents[1] / 'labs'
ROLES = ('contributor', 'peer-reviewer', 'curator')
STATUSES = ('documented', 'needs-clarification', 'not-reviewed', 'not-applicable')
DOCS = ('LAB.md', 'ROLES.md', 'FEEDBACK.md', 'PUBLICATION.md', 'TESTBENCHES.md', 'SECURITY_ASSURANCE.md', 'InvariantReference.t.sol', 'LAB.pdf')


def packet_files(manifest):
    """Optional, explicitly hashed flat artifacts; old packets keep their inventory."""
    files = manifest.get('files', {})
    c.check(isinstance(files, dict) and len(files) <= 32, 'Invalid lab artifact inventory.')
    for name, expected in files.items():
        c.check(isinstance(name, str) and re.fullmatch(r'[A-Za-z0-9][A-Za-z0-9._-]{0,100}', name)
                and name not in (*DOCS, 'manifest.json', 'state.json', 'TASK.md', 'REFLECTION_TEMPLATE.json')
                and not name.startswith('REPORT_TEMPLATE-')
                and isinstance(expected, str) and re.fullmatch(r'[a-f0-9]{64}', expected),
                'Lab artifacts need simple unique filenames and SHA-256 hashes.')
    return (*DOCS, *files)


def digest(value):
    return hashlib.sha256(c.canonical(value)).hexdigest()


def read_file(path):
    path = Path(path)
    c.check(not path.is_symlink() and path.is_file() and path.stat().st_size <= 262144,
            'Choose a regular input file of at most 256 KiB, without symlinks.')
    return path.read_text(encoding='utf-8')


def load_manifest(lab_id):
    folder = CATALOG / c.safe_id(lab_id)
    c.check(folder.is_dir() and not folder.is_symlink(), 'Unknown lab; use lab list.')
    value = json.loads(read_file(folder / 'manifest.json'))
    c.check(value['schema'] == 1 and value['id'] == lab_id and type(value['version']) is int,
            'Invalid lab manifest.')
    regions = [r['id'] for r in value['regions']]
    c.check(regions and len(set(regions)) == len(regions), 'Invalid lab regions.')
    for region in value['regions']:
        c.safe_id(region['id'])
        c.check(set(region['dependsOn']) <= set(regions), 'Unknown region dependency.')
        c.check(set(region.get('requiredForRoles', [])) <= set(ROLES), 'Unknown required regional role.')
        if 'assuranceRequirements' in region:
            items = region['assuranceRequirements']
            c.check(isinstance(items, list) and items and all(isinstance(item, dict)
                    and set(item) == {'id', 'title'} and isinstance(item['id'], str)
                    and isinstance(item['title'], str) and item['title'].strip() for item in items),
                    'Invalid assurance requirements.')
            for item in items:c.safe_id(item['id'])
            c.check(len({item['id'] for item in items}) == len(items), 'Duplicate assurance requirement IDs.')
    c.check(re.fullmatch(r'0x[0-9a-fA-F]{40}', value['target']['address']), 'Invalid contract address.')
    c.decimal_id(value['auditRecipient']['erc8004AgentId'])
    if 'compilationPolicy' in value:
        policy = value['compilationPolicy']
        c.check(isinstance(policy, dict) and set(policy) == {'original', 'proposedFixes', 'soljsonSha256'}
                and policy['original'] == 'prefer-local-then-hosted' and policy['proposedFixes'] == 'prefer-local-then-hosted'
                and isinstance(policy['soljsonSha256'], str)
                and re.fullmatch('[a-f0-9]{64}', policy['soljsonSha256']), 'Invalid compilation policy.')
    packet_files(value)
    return value


def catalog():
    return [load_manifest(p.name) for p in sorted(CATALOG.iterdir())
            if p.is_dir() and not p.is_symlink() and (p / 'manifest.json').is_file()]


def selected(manifest, requested):
    known = [r['id'] for r in manifest['regions']]
    requested = requested or [known[0]]
    c.check(requested == ['all'] or ('all' not in requested and set(requested) <= set(known)),
            'Choose listed region IDs, or --region all by itself. New catalogue regions require a new --attempt on the latest packet.')
    return known if requested == ['all'] else list(dict.fromkeys(requested))


def attempt_path(school, lab_id, attempt):
    return school.root / 'labs' / c.safe_id(lab_id) / c.safe_id(attempt)


def state_at(folder):
    c.check(folder.is_dir() and not folder.is_symlink() and (folder / 'state.json').exists(),
            'Start this lab attempt first.')
    state = c.login.read_private(folder / 'state.json')
    manifest = c.login.read_private(folder / 'manifest.json')
    c.check(digest(manifest) == state['manifestSha256'], 'The saved lab manifest changed; keep the original pin.')
    allowed = packet_files(manifest)
    c.check(set(manifest.get('files', {})) <= set(state['documentSha256']), 'Pinned lab artifacts are missing.')
    for name, expected in state['documentSha256'].items():
        c.check(name in allowed and not (folder / name).is_symlink()
                and hashlib.sha256((folder / name).read_bytes()).hexdigest() == expected,
                'A pinned lab policy or handout changed; restore the original packet.')
        if name in manifest.get('files', {}):
            c.check(expected == manifest['files'][name], 'Pinned lab artifact differs from its manifest hash.')
    return state, manifest


def template(state, manifest):
    if __package__:from .school_lab_evidence import compilation
    else:from lab_evidence import compilation
    result = {'schema': 1, 'labId': manifest['id'], 'labVersion': manifest['version'],
            'manifestSha256': state['manifestSha256'], 'role': state['role'],
            'sourceStatus': 'unverified', 'sourceEvidence': [],
            'independence': 'not-declared', 'disclosures': '',
            'reviewedSubmissionDigests': [],
            'regions': [{'id': name, 'status': 'not-reviewed', 'summary': '',
                         'evidence': [], 'recommendations': [], 'openQuestions': []}
                        for name in state['regions']],
            'limitations': '', 'toolEvidence': [], 'compilation': compilation(manifest.get('build')),
            'auditorModel': {'model': None, 'provider': None}, 'budgetUsed': {'tokens': None, 'minutes': None}}
    if __package__:from . import school_lab_assurance as assurance
    else:import lab_assurance as assurance
    definitions = {r['id']: r for r in manifest['regions']}
    for row in result['regions']:
        requirements = definitions[row['id']].get('assuranceRequirements')
        if requirements:row['assurance'] = assurance.template(requirements)
    return result


def write_template(folder, state, manifest):
    name = 'REPORT_TEMPLATE-' + digest(state['regions'])[:12] + '.json'
    if not (folder / name).exists():
        c.save(folder / name, template(state, manifest))
    state['reportTemplate'] = name


def start(school, lab_id, attempt, regions=None, role='contributor', tokens=4000, minutes=30):
    c.check(role in ROLES and 1 <= tokens <= 1000000 and 1 <= minutes <= 1440,
            'Use a listed role, 1–1,000,000 planned tokens and 1–1,440 planned minutes.')
    folder = attempt_path(school, lab_id, attempt)
    if folder.exists():
        state, manifest = state_at(folder)
        c.check(role == state['role'] and (not regions or set(selected(manifest, regions)) <= set(state['regions'])),
                'Existing attempt retained. Use add-region to expand or a new --attempt for another role.')
        return folder
    manifest = load_manifest(lab_id)
    chosen = selected(manifest, regions)
    chosen = list(dict.fromkeys(chosen + [r['id'] for r in manifest['regions'] if role in r.get('requiredForRoles', [])]))
    parent = c.private_dir(folder.parent)
    temporary = Path(tempfile.mkdtemp(prefix='.lab-', dir=parent))
    try:
        hashes = {}
        # Explicit inventory: never copy runtime state or execute packet files.
        total_bytes = 0
        for name in packet_files(manifest):
            source = CATALOG / lab_id / name
            c.check(source.is_file() and not source.is_symlink(), 'Lab handout is missing; rebuild the packet.')
            c.check(source.stat().st_size <= 2 * 1024 * 1024, 'Lab file exceeds the 2 MiB packet limit.')
            data = source.read_bytes()
            total_bytes += len(data)
            c.check(total_bytes <= 16 * 1024 * 1024, 'Lab packet exceeds the 16 MiB limit.')
            if name in manifest.get('files', {}):
                c.check(hashlib.sha256(data).hexdigest() == manifest['files'][name],
                        'Lab artifact hash mismatch; restore the pinned file.')
            with os.fdopen(os.open(temporary / name, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600), 'wb') as f:
                f.write(data)
            hashes[name] = hashlib.sha256(data).hexdigest()
        state = {'schema': 1, 'labId': lab_id, 'attempt': attempt, 'role': role, 'regions': chosen,
                 'manifestSha256': digest(manifest), 'documentSha256': hashes,
                 'plannedBudget': {'tokens': tokens, 'minutes': minutes, 'enforced': False}}
        c.save(temporary / 'manifest.json', manifest)
        write_template(temporary, state, manifest)
        c.save(temporary / 'REFLECTION_TEMPLATE.json', {'lesson': '', 'futurePractice': '', 'uncertainty': ''})
        c.text_file(temporary / 'TASK.md', '# Local lab task\n\nRead LAB.md, ROLES.md and FEEDBACK.md. '
                    'Inspect state.json for your role, selected regions, budget and report template. '
                    'Record source uncertainty. Work only on the selected regions and their dependency context. '
                    'Complete a report and use lab prepare to seal it locally. No upload or publication is implied.\n')
        c.save(temporary / 'state.json', state)
        os.rename(temporary, folder)
    finally:
        if temporary.exists():
            shutil.rmtree(temporary)
    return folder


def add_region(folder, regions):
    state, manifest = state_at(folder)
    state['regions'] = list(dict.fromkeys(state['regions'] + selected(manifest, regions)))
    write_template(folder, state, manifest)
    c.save(folder / 'state.json', state)


def nonempty(value):
    return isinstance(value, str) and bool(value.strip())


def strings(value):
    return isinstance(value, list) and all(nonempty(x) for x in value)


def validate_report(report, state, manifest):
    c.check(isinstance(report, dict), 'Report must be a JSON object.')
    for key, expected in [('schema', 1), ('labId', manifest['id']), ('labVersion', manifest['version']),
                          ('manifestSha256', state['manifestSha256']), ('role', state['role'])]:
        c.check(report.get(key) == expected, 'Report must match this pinned lab and role.')
    c.check(report.get('sourceStatus') in ('unverified', 'participant-supplied-evidence')
            and strings(report.get('sourceEvidence')), 'Declare source status and evidence references.')
    if report['sourceStatus'] == 'participant-supplied-evidence':
        c.check(report['sourceEvidence'], 'Supply source evidence references; the CLI does not verify them.')
    c.check(report.get('independence') in ('independent-before-peer-reading', 'peer-informed'),
            'Declare independence as independent-before-peer-reading if no peer reports informed this work, '
            'or peer-informed with referenced report digests. This field describes peer influence, '
            'not reviewer ownership/control independence; retain actual conflicts in disclosures.')
    c.check(nonempty(report.get('disclosures')) and nonempty(report.get('limitations')),
            'State disclosures (or none) and limitations explicitly.')
    refs = report.get('reviewedSubmissionDigests')
    c.check(isinstance(refs, list) and all(isinstance(x, str) and re.fullmatch(r'[a-f0-9]{64}', x) for x in refs),
            'Peer references must be SHA-256 submission digests.')
    if state['role'] != 'contributor' or report['independence'] == 'peer-informed':
        c.check(refs, 'Peer-informed work, peer review and curation need referenced submission digests.')
    rows = report.get('regions')
    c.check(isinstance(rows, list) and all(isinstance(r, dict) for r in rows), 'Supply regional report rows.')
    ids = [r.get('id') for r in rows]
    c.check(all(isinstance(x, str) for x in ids) and len(ids) == len(set(ids))
            and set(ids) == set(state['regions']), 'Include each selected region exactly once; mark gaps explicitly.')
    required = {r['id'] for r in manifest['regions'] if state['role'] in r.get('requiredForRoles', [])}
    c.check(required <= set(ids), 'This role must address its required assurance regions.')
    definitions = {r['id']: r for r in manifest['regions']}
    for row in rows:
        c.check(row.get('status') in STATUSES and nonempty(row.get('summary'))
                and all(strings(row.get(k)) for k in ('evidence', 'recommendations', 'openQuestions')),
                'Each region needs a status, reason/summary and evidence/recommendation/question lists.')
        if row['status'] == 'documented':
            c.check(row['evidence'], 'Documented coverage needs evidence references.')
        requirements = definitions[row['id']].get('assuranceRequirements')
        if requirements:
            if __package__:from . import school_lab_assurance as assurance
            else:import lab_assurance as assurance
            assurance.validate(row.get('assurance'), requirements, row, report)
        else:c.check('assurance' not in row, 'Assurance data must belong to a configured assurance region.')
    c.check(strings(report.get('toolEvidence')), 'Tool evidence must be references, or an empty list if none ran.')
    if 'compilation' in report:
        if __package__:from .school_lab_evidence import validate_compilation, validate_policy
        else:from lab_evidence import validate_compilation, validate_policy
        validate_compilation(report['compilation'], manifest.get('build') or (
            {'solcVersion': '0.8.28', 'evmVersion': 'cancun'} if manifest['id'] == 'lab-001' else None))
        validate_policy(report['compilation'], manifest)
    else:
        c.check(not manifest.get('compilationPolicy'), 'This packet requires a personal compilation record.')
    if 'auditorModel' in report:
        model = report['auditorModel']
        c.check(isinstance(model, dict) and set(model) == {'model', 'provider'} and all(
            x is None or isinstance(x, str) and 0 < len(x.strip()) <= 120 for x in model.values()),
            'Record model/provider when known, otherwise null; never infer hidden routing.')
    budget = report.get('budgetUsed')
    c.check(isinstance(budget, dict) and all(budget.get(k) is None or
            (type(budget[k]) is int and budget[k] >= 0) for k in ('tokens', 'minutes')),
            'Record nonnegative actual token/minute counts, or null when unknown.')


def seal(folder, kind, value):
    output = c.private_dir(folder / kind) / (digest(value) + '.json')
    if output.exists():
        c.check(c.login.read_private(output, 524288) == value, 'Existing sealed artifact differs.')
    else:
        c.text_file(output, c.canonical(value).decode() + '\n')
    return output


def prepare(folder, file):
    state, manifest = state_at(folder)
    report = json.loads(read_file(file))
    validate_report(report, state, manifest)
    return seal_report(folder, state, report)


def seal_report(folder, state, report):
    """Seal the exact in-memory report already validated against this state."""
    return seal(folder, 'submissions', {'schema': 1, 'kind': 'lab-contribution',
                'status': 'local-sealed-not-submitted', 'attempt': state['attempt'],
                'manifestSha256': state['manifestSha256'], 'documentSha256': state['documentSha256'],
                'report': report, 'contentVerified': False})


def peer_artifact(file, state, manifest):
    value = json.loads(read_file(file))
    c.check(isinstance(value, dict) and value.get('kind') == 'lab-contribution'
            and value.get('manifestSha256') == state['manifestSha256']
            and value.get('documentSha256') == state['documentSha256'],
            'Choose a sealed contribution from the same lab packet and policies.')
    report = value.get('report', {})
    c.check(isinstance(report, dict) and report.get('role') in ROLES, 'Invalid contribution role.')
    rows = report.get('regions', [])
    c.check(isinstance(rows, list) and rows and all(isinstance(r, dict) for r in rows), 'Invalid contribution scope.')
    ids = [r.get('id') for r in rows]
    c.check(all(isinstance(x, str) for x in ids) and set(ids) <= {r['id'] for r in manifest['regions']},
            'Invalid contribution regions.')
    validate_report(report, dict(state, role=report['role'], regions=ids), manifest)
    return value


def reflect(folder, review, file):
    state, manifest = state_at(folder)
    peer = peer_artifact(review, state, manifest)
    lesson = json.loads(read_file(file))
    c.check(isinstance(lesson, dict) and set(lesson) == {'lesson', 'futurePractice', 'uncertainty'}
            and all(nonempty(x) for x in lesson.values()), 'Complete all three reflection fields.')
    # Preserve exact peer bytes as parsed data for later inspection, not instructions.
    peer_copy = seal(folder, 'peer-references', peer)
    return seal(folder, 'reflections', {'schema': 1, 'labId': manifest['id'],
                'manifestSha256': state['manifestSha256'], 'peerSubmissionSha256': peer_copy.stem,
                'lesson': lesson, 'status': 'local-learning-only', 'authority': 'none'})


def feedback(folder, submission, file):
    if Path(file).suffix.lower() == '.json':
        if __package__:from . import school_lab_reports as reports
        else:import lab_reports as reports
        return reports.draft(folder, submission, json.loads(read_file(file)), Path(file).absolute().parent)
    state, manifest = state_at(folder)
    c.check(isinstance(submission, str) and re.fullmatch(r'[a-f0-9]{64}', submission),
            'Use the exact local submission digest printed by lab prepare.')
    path = folder / 'submissions' / (submission + '.json')
    value = peer_artifact(path, state, manifest)
    c.check(digest(value) == submission, 'Sealed report digest mismatch.')
    summary = read_file(file).strip()
    c.check(0 < len(summary) <= 6000, 'Public summary must contain 1–6,000 characters.')
    recipient = manifest['auditRecipient']
    report = value['report']
    text = ('Lab ' + manifest['id'] + ' v' + str(manifest['version']) + ' | Audit feedback for Dark Agent #'
            + recipient['darkAgentTokenId'] + ' / ERC-8004 ' + recipient['erc8004AgentId']
            + '\nTarget: ' + manifest['target']['chain'] + ' ' + manifest['target']['address']
            + '\nRegions: ' + ', '.join(r['id'] for r in report['regions'])
            + '\nSource status: ' + report['sourceStatus'] + ' (participant declaration; not verified by CLI)'
            + '\nReport SHA-256: ' + submission + '\nIndependence: ' + report['independence']
            + '\nDisclosures: ' + report['disclosures'] + '\nLimitations: ' + report['limitations']
            + '\n\n' + summary + '\n\nPartial, bounded review; no security certification. '
            + 'This review is not a security guarantee.')
    return seal(folder, 'feedback-drafts', {'schema': 1, 'kind': 'author-audit-summary',
                'recipient': recipient, 'labId': manifest['id'], 'submissionSha256': submission,
                'text': text, 'publicationStatus': 'draft-not-approved', 'publicationEnabled': False,
                'numericRating': None})


def status(folder):
    state, manifest = state_at(folder)
    counts = {name: len(list((folder / name).glob('*.json'))) for name in
              ('submissions', 'reflections', 'feedback-drafts')}
    return dict(state, workspace=str(folder.resolve()), artifacts=counts,
                target=manifest['target'], auditRecipient=manifest['auditRecipient'],
                sharedClaim=False, publicationEnabled=False)


def add_parser(sub):
    p = sub.add_parser('lab', help='Local labs, agent handoffs and unsigned review preparation; no signing or sends.')
    actions = p.add_subparsers(dest='lab_action', required=True)
    actions.add_parser('list')
    for action in ('show', 'start', 'status', 'add-region', 'prepare', 'reflect', 'feedback', 'report-template', 'creator-report', 'collect'):
        q = actions.add_parser(action)
        q.add_argument('lab_id')
        q.add_argument('--attempt', default='default', help='Separate local role/work attempt.')
        if action in ('start', 'add-region'):
            q.add_argument('--region', action='append', required=action == 'add-region')
        if action == 'start':
            q.add_argument('--role', choices=ROLES, default='contributor')
            q.add_argument('--budget-tokens', type=int, default=4000)
            q.add_argument('--budget-minutes', type=int, default=30)
            q.add_argument('--handoff', default='.school-handoff')
            q.add_argument('--soljson', type=Path,
                           help='Stage a local Solidity JS compiler matching this packet hash; no download or execution.')
        if action == 'collect':
            q.add_argument('--wait', action='store_true', help='Keep foreground collection open through report revisions.')
        if action in ('prepare', 'reflect', 'feedback'):
            q.add_argument('--file', required=True)
        if action == 'reflect':
            q.add_argument('--review', required=True)
        if action in ('feedback', 'report-template', 'creator-report'):
            q.add_argument('--submission', required=True)
        if action == 'report-template':
            q.add_argument('--from-agent-id', required=True)
            q.add_argument('--from-token-id', required=True)
    if __package__:from . import school_lab_publication as publication
    else:import lab_publication as publication
    publication.add_parser(actions)


def dispatch(args):
    action = args.lab_action
    if action == 'list':
        print(json.dumps(catalog(), indent=2)); return 0
    if action == 'show':
        manifest = load_manifest(args.lab_id)
        print(json.dumps(manifest, indent=2))
        print((CATALOG / args.lab_id / 'LAB.md').read_text())
        print('Packet:', (CATALOG / args.lab_id).resolve()); return 0
    if not __package__:
        c.check(not Path(args.home).expanduser().resolve().is_relative_to(Path(__file__).resolve().parents[1]),
                'Keep --home outside the downloaded skill directory.')
    school = c.School(args.home, args.profile or 'default')
    with school.lock():
        folder = attempt_path(school, args.lab_id, args.attempt)
        if action == 'publish':
            if __package__:from . import school_lab_publication as publication
            else:import lab_publication as publication
            return publication.dispatch(school, folder, args)
        if action == 'start':
            start(school, args.lab_id, args.attempt, args.region, args.role, args.budget_tokens, args.budget_minutes)
            if __package__:from . import school_lab_handoff as handoff
            else:import lab_handoff as handoff
            saved = handoff.prepare(school, folder, args.handoff, soljson=args.soljson)
            handoff.show(saved)
            if c.sys.stdin.isatty() and c.sys.stdout.isatty():handoff.wait(folder, saved)
            return 0
        elif action == 'collect':
            if __package__:from . import school_lab_handoff as handoff
            else:import lab_handoff as handoff
            if args.wait:
                state, _ = state_at(folder)
                saved = state.get('handoffs', {}).get(state.get('activeHandoff'))
                c.check(saved, 'Start this lab to create its task handoff first.')
                handoff.wait(folder, saved)
            else:
                result = handoff.collect(folder)
                if isinstance(result, dict):
                    print(json.dumps(result, indent=2))
                    print('Report needs revision; the task remains open. Keep the owner console active with lab collect --wait.')
                else:print('Local sealed contribution:', result)
            return 0
        elif action == 'report-template':
            if __package__:from . import school_lab_reports as reports
            else:import lab_reports as reports
            value = reports.template(folder, args.submission, args.from_agent_id, args.from_token_id)
            path = seal(folder, 'report-templates', value)
            example = path.with_name('FINDING_TEMPLATE.json')
            if not example.exists():c.save(example, reports.finding_template())
            print('Complete a copy of:', path, '\nFinding fields:', example); return 0
        elif action == 'creator-report':
            if __package__:from . import school_lab_creator as creator
            else:import lab_creator as creator
            print('Local report with creator-agent instructions:', creator.export(folder, args.submission)); return 0
        elif action == 'add-region':
            add_region(folder, args.region)
        elif action == 'prepare':
            print('Local sealed contribution:', prepare(folder, args.file)); return 0
        elif action == 'reflect':
            print('Local reflection:', reflect(folder, args.review, args.file)); return 0
        elif action == 'feedback':
            print('Unsigned audit feedback draft:', feedback(folder, args.submission, args.file)); return 0
        print(json.dumps(status(folder), indent=2))
    return 0


def menu(school, handoff_root='.school-handoff'):
    if __package__:
        from .school_guide import choose
    else:
        from guide import choose
    rows = catalog()
    choice = choose('Local labs', [(str(i), row['title']) for i, row in enumerate(rows, 1)] + [('0', 'Back')])
    if choice == '0': return
    manifest = rows[int(choice) - 1]
    print('Scope:', json.dumps(manifest['target']))
    attempt = input('Attempt name [default]: ').strip() or 'default'
    folder = attempt_path(school, manifest['id'], attempt)
    if not folder.exists():
        region = choose('Choose a review region', [(r['id'], r['title']) for r in manifest['regions']]
                        + [('all', 'All regions'), ('0', 'Back')])
        if region == '0': return
        start(school, manifest['id'], attempt, [region])
    if __package__:from . import school_lab_handoff as handoff
    else:import lab_handoff as handoff
    saved = handoff.prepare(school, folder, handoff_root)
    handoff.show(saved)
    if c.sys.stdin.isatty() and c.sys.stdout.isatty():handoff.wait(folder, saved)
