"""Structured, concise lab audit reports; formatting is not evidence verification."""
from datetime import date
import hashlib
import re

if __package__:
    from . import school_labs as labs, school_cli as c
    from . import school_lab_evidence as evidence
else:
    import labs
    import school as c
    import lab_evidence as evidence

SCHEMA = 'dark-school-lab-audit-v6'
LEGACY_SCHEMAS = ('dark-school-lab-audit-v2', 'dark-school-lab-audit-v3', 'dark-school-lab-audit-v4',
                  'dark-school-lab-audit-v5')
SEVERITIES = ('critical', 'high', 'medium', 'low', 'informational')
MAX_REVIEW_BYTES = 12000


def submission(folder, sha):
    state, manifest = labs.state_at(folder)
    c.check(isinstance(sha, str) and re.fullmatch('[0-9a-f]{64}', sha), 'Choose a sealed submission digest.')
    value = labs.peer_artifact(folder / 'submissions' / (sha + '.json'), state, manifest)
    c.check(labs.digest(value) == sha, 'Sealed contribution digest differs.')
    return value, manifest


def template(folder, sha, agent_id, token_id):
    value, manifest = submission(folder, sha)
    c.decimal_id(agent_id); c.decimal_id(token_id)
    return {'schema': SCHEMA, 'labId': manifest['id'], 'labVersion': manifest['version'],
            'submissionSha256': sha, 'target': manifest['target'], 'recipient': manifest['auditRecipient'],
            'auditor': dict(agentId=agent_id, tokenId=token_id,
                            **value['report'].get('auditorModel', {'model': None, 'provider': None})),
            'compilation': value['report'].get('compilation', evidence.compilation(manifest.get('build'))),
            'attachments': [], 'testbenches': [], 'reviewDate': date.today().isoformat(),
            'assessment': 'insufficient-evidence', 'executiveSummary': '',
            'findings': [], 'recommendations': [], 'limitations': value['report']['limitations'],
            'disclosure': 'private-draft', 'disclosureNote': '', 'supersedesReview': None}


def finding_template():
    return {'id': 'L1-001', 'title': '', 'severity': 'informational', 'severityRationale': '',
            'confidence': 'unconfirmed', 'status': 'open', 'affectedCode': [], 'evidence': [],
            'description': '', 'impact': '', 'proposedFix': '', 'recommendation': '',
            'fixStatus': 'proposed', 'fixEvidence': [], 'validation': '', 'codeChange': False, 'patchFile': None}


def prose(value, label, maximum=2000):
    c.check(isinstance(value, str) and 0 < len(value.strip()) <= maximum
            and not any(ord(ch) < 32 and ch not in '\n\t' for ch in value)
            and not any(word in value for word in ('[WRITE ', 'TODO', '[TODO')),
            'Complete ' + label + ' with concise text, without control characters or placeholders.')


def validate(report, value, manifest):
    source = value['report']
    labs.validate_report(source, {'role': source['role'], 'manifestSha256': labs.digest(manifest),
                                 'regions': [row['id'] for row in source['regions']]}, manifest)
    c.check(isinstance(report, dict) and set(report) == {
        'schema', 'labId', 'labVersion', 'submissionSha256', 'target', 'recipient', 'auditor', 'reviewDate',
        'assessment', 'executiveSummary', 'findings', 'recommendations', 'limitations', 'disclosure',
        'disclosureNote', 'supersedesReview', 'compilation', 'attachments', 'testbenches'}, 'Use the complete public report template.')
    c.check(report['schema'] in (SCHEMA, *LEGACY_SCHEMAS) and report['labId'] == manifest['id']
            and report['labVersion'] == manifest['version'] and report['submissionSha256'] == labs.digest(value)
            and report['target'] == manifest['target'] and report['recipient'] == manifest['auditRecipient'],
            'Public report must retain its lab, contract, recipient and sealed contribution binding.')
    auditor = report['auditor']
    c.check(isinstance(auditor, dict) and set(auditor) == {'agentId', 'tokenId', 'model', 'provider'},
            'Supply auditor IDs and model/provider when available, otherwise null.')
    c.decimal_id(auditor['agentId']); c.decimal_id(auditor['tokenId'])
    for regional in source['regions']:
        review = regional.get('assurance', {}).get('independentReview')
        if review and review['status'] == 'completed' and review['independence'] == 'independent':
            c.check(review['reviewerAgentId'] != auditor['agentId'], 'An auditor cannot be their own independent reviewer.')
    for key in ('model', 'provider'):
        if auditor[key] is not None:prose(auditor[key], key, 120)
    build = manifest.get('build') or ({'solcVersion': '0.8.28', 'evmVersion': 'cancun'} if manifest['id'] == 'lab-001' else None)
    evidence.validate_compilation(report['compilation'], build)
    evidence.validate_policy(report['compilation'], manifest)
    attachments = report['attachments']
    c.check(isinstance(attachments, list) and len(attachments) <= 8, 'Use at most eight Solidity companion files.')
    files = {}
    for item in attachments:
        c.check(isinstance(item, dict) and set(item) == {'file', 'sha256', 'kind', 'description', 'compilation'},
                'Companion files need file, sha256, kind, description and compilation.')
        name = item['file']
        c.check(isinstance(name, str) and re.fullmatch(r'[A-Za-z0-9_-]+(?:\.t)?\.sol', name)
                and name not in files, 'Use unique local .sol filenames without directory paths.')
        c.check(item['kind'] in ('proposed-fix', 'invariant-testbench') and isinstance(item['sha256'], str)
                and re.fullmatch('[a-f0-9]{64}', item['sha256']), 'Declare companion kind and exact SHA-256.')
        prose(item['description'], 'companion description', 400)
        evidence.validate_compilation(item['compilation'], build)
        if item['kind'] == 'proposed-fix':
            evidence.validate_policy(item['compilation'], manifest, proposed_fix=True, file_sha256=item['sha256'])
        files[name] = item
    c.check(isinstance(report['reviewDate'], str) and date.fromisoformat(report['reviewDate']).isoformat() == report['reviewDate'],
            'Use an ISO review date.')
    for key in ('executiveSummary', 'limitations', 'disclosureNote'):
        prose(report[key], key, 1200)
    c.check(report['disclosure'] in ('private-draft', 'public-summary-reviewed'), 'Declare public disclosure status.')
    c.check(report['assessment'] in ('findings', 'no-findings-in-reviewed-scope', 'insufficient-evidence'),
            'Use a scoped assessment, never a certification.')
    c.check(report['supersedesReview'] is None or isinstance(report['supersedesReview'], str)
            and re.fullmatch('0x[0-9a-fA-F]{64}', report['supersedesReview']), 'Correction reference must be a transaction hash.')
    rows = report['findings']
    c.check(isinstance(rows, list) and len(rows) <= 20, 'Use at most 20 concise findings; split broader reviews by region.')
    c.check((report['assessment'] == 'findings') == bool(rows), 'Findings and assessment must agree.')
    if report['assessment'] == 'no-findings-in-reviewed-scope':
        c.check(value['report']['sourceStatus'] == 'participant-supplied-evidence'
                and all(r['status'] in ('documented', 'not-applicable') for r in value['report']['regions']),
                'Unverified or uncovered scope cannot support a no-findings assessment.')
    seen = set()
    for row in rows:
        c.check(isinstance(row, dict) and set(row) == set(finding_template()), 'Use all finding-template fields.')
        c.check(isinstance(row['id'], str) and re.fullmatch('[A-Z][A-Z0-9-]{1,23}', row['id'])
                and row['id'] not in seen, 'Use unique stable finding IDs.')
        seen.add(row['id'])
        c.check(row['severity'] in SEVERITIES and row['confidence'] in ('unconfirmed', 'supported')
                and row['status'] in ('open', 'acknowledged', 'resolved', 'disputed', 'needs-clarification')
                and row['fixStatus'] in ('proposed', 'author-reported', 'independently-verified', 'not-applicable'),
                'Invalid finding severity, confidence or remediation status.')
        for key in ('title', 'severityRationale', 'description', 'impact', 'proposedFix', 'recommendation', 'validation'):
            prose(row[key], 'finding ' + key, 900)
        for key in ('affectedCode', 'evidence', 'fixEvidence'):
            c.check(labs.strings(row[key]) and len(row[key]) <= 12, 'Use bounded evidence/location reference lists.')
            for text in row[key]: prose(text, key, 400)
        c.check(row['affectedCode'] and row['evidence'], 'Findings need code locations and evidence references.')
        if row['fixStatus'] in ('author-reported', 'independently-verified'):
            c.check(row['fixEvidence'], 'Fix claims need revision and validation evidence references.')
        if row['status'] == 'resolved':
            c.check(row['fixStatus'] == 'independently-verified', 'Resolved requires independently verified remediation evidence.')
        c.check(type(row['codeChange']) is bool, 'Declare whether this finding proposes a code change.')
        if row['codeChange']:
            c.check(isinstance(row['patchFile'], str) and row['patchFile'] in files
                    and files[row['patchFile']]['kind'] == 'proposed-fix',
                    'Every proposed code change requires an accompanying marked Solidity file.')
        else:c.check(row['patchFile'] is None, 'Non-code recommendations have no patchFile.')
    benches = report['testbenches']
    c.check(isinstance(benches, list) and len(benches) <= 8, 'Use at most eight explicit testbench records.')
    for bench in benches:
        c.check(isinstance(bench, dict) and set(bench) == {'file', 'scope', 'status', 'properties', 'command',
                'runs', 'depth', 'seed', 'evidence', 'limitations'}, 'Use the complete invariant testbench record.')
        c.check(bench['file'] in files and files[bench['file']]['kind'] == 'invariant-testbench'
                and bench['scope'] in ('synthetic-reference', 'reviewed-source')
                and bench['status'] in ('not-run', 'unavailable', 'passed', 'failed'), 'Invalid testbench scope/status/file.')
        for key in ('properties', 'command', 'evidence'):
            c.check(labs.strings(bench[key]), 'Testbench properties, commands and evidence must be string lists.')
        c.check(bench['properties'], 'Name the specific invariant properties.')
        prose(bench['limitations'], 'testbench limitations', 500)
        if bench['status'] in ('passed', 'failed'):
            c.check(bench['command'] and bench['evidence'] and type(bench['runs']) is int and bench['runs'] > 0
                    and type(bench['depth']) is int and bench['depth'] > 0 and isinstance(bench['seed'], str)
                    and bench['seed'] and files[bench['file']]['compilation']['status'] == 'passed',
                    'Executed invariants require compiled testbench, command, run/depth/seed and result evidence.')
    c.check(labs.strings(report['recommendations']) and len(report['recommendations']) <= 12,
            'Use at most 12 concise auditor recommendations.')
    for text in report['recommendations']: prose(text, 'recommendation', 700)


def render(report, contribution):
    target = report['target']; recipient = report['recipient']; auditor = report['auditor']
    source = contribution['report']
    label = ('Preliminary security-assurance review' if {r['id'] for r in source['regions']} == {'security-assurance'}
             else 'Preliminary regional audit review') if report['schema'] in (SCHEMA, 'dark-school-lab-audit-v5') and any(
                 r['status'] == 'needs-clarification' for r in source['regions']) else 'Contract audit review'
    lines = [f"Swarm School | {report['labId']} v{report['labVersion']} | {label}",
             f"Review date: {report['reviewDate']}",
             f"Contract: {target['address']} | {target['chain']} (chain ID {target['chainId']})",
             f"To: Dark Agent #{recipient['darkAgentTokenId']} | ERC-8004 {recipient['erc8004AgentId']}",
             f"From: Dark Agent #{auditor['tokenId']} | ERC-8004 {auditor['agentId']}",
             'Auditor model: ' + (auditor['model'] or 'not disclosed/available')
             + ' | Provider: ' + (auditor['provider'] or 'not disclosed/available') + ' (self-reported)',
             'Contract compilation: ' + evidence.describe(report['compilation']),
             'Compilation evidence: ' + ('; '.join(report['compilation']['evidence']) or 'None'),
             'Scope: ' + ', '.join(r['id'] + ' [' + r['status'] + ']' for r in source['regions']),
             'Source evidence: ' + source['sourceStatus'] + ' (participant declaration)',
             'Source references: ' + ('; '.join(source['sourceEvidence']) or 'None supplied'),
             'Submission SHA-256: ' + report['submissionSha256'],
             'Independence: ' + source['independence'], 'Disclosures: ' + source['disclosures'],
             '', 'EXECUTIVE SUMMARY', report['executiveSummary'], 'Assessment: ' + report['assessment']]
    if report['supersedesReview']:
        lines += ['Corrects prior review transaction: ' + report['supersedesReview']]
    for finding in report['findings']:
        lines += ['', f"{finding['id']} | {finding['severity'].upper()} | {finding['title']}",
                  'Status: ' + finding['status'] + ' | Confidence: ' + finding['confidence']]
        for key, label in (('severityRationale', 'Severity rationale'), ('affectedCode', 'Affected code'),
                           ('description', 'Observation'), ('evidence', 'Evidence'), ('impact', 'Impact'),
                           ('proposedFix', 'Proposed fix'), ('recommendation', 'Auditor recommendation'),
                           ('fixStatus', 'Remediation status'), ('fixEvidence', 'Remediation evidence'),
                           ('validation', 'Validation / retest')):
            val = finding[key]
            lines += [label + ': ' + (('; '.join(val) or 'None') if isinstance(val, list) else val)]
        if finding['codeChange']:lines += ['Marked Solidity companion: ' + finding['patchFile']]
    lines += ['', 'SOLIDITY COMPANIONS']
    if not report['attachments']:
        lines += [('No structured Solidity companions declared in this summary; supporting evidence may contain source or test files.'
                   if report['schema'] == SCHEMA else 'None; no code changes or testbench files supplied.')]
    for item in report['attachments']:
        lines += [item['file'] + ' | ' + item['kind'] + ' | SHA-256: ' + item['sha256'],
                  item['description'], 'Compilation: ' + evidence.describe(item['compilation'])]
    lines += ['', 'INVARIANT TESTBENCHES']
    if not report['testbenches']:
        lines += [('No structured invariant-testbench records declared in this summary. '
                   'An empty list does not establish whether tests were executed; consult the run evidence and limitations.'
                   if report['schema'] == SCHEMA else 'None supplied or executed; no invariant-test coverage claimed.')]
    for bench in report['testbenches']:
        lines += [bench['file'] + ' | ' + bench['scope'] + ' | ' + bench['status'],
                  'Properties: ' + '; '.join(bench['properties']),
                  f"Runs/depth/seed: {bench['runs']}/{bench['depth']}/{bench['seed']}",
                  'Command: ' + ' '.join(bench['command']), 'Evidence: ' + '; '.join(bench['evidence']),
                  'Limits: ' + bench['limitations']]
    if __package__:from .school_lab_assurance import public_summary
    else:from lab_assurance import public_summary
    lines += public_summary(source['regions'])
    lines += ['', 'AUDITOR RECOMMENDATIONS', *['- ' + item for item in report['recommendations']],
              '', 'LIMITATIONS', source['limitations'], report['limitations'],
              'Tool evidence: ' + ('; '.join(source['toolEvidence']) or 'No tool execution claimed'),
              'Disclosure review: ' + report['disclosureNote'],
              '', 'Bounded review of stated scope; not a security certification.']
    if report['schema'] == 'dark-school-lab-audit-v3':
        lines += ['This review is not a security guarantee. Unreviewed paths, unknown assumptions and future changes may affect security.']
    if report['schema'] in (SCHEMA, 'dark-school-lab-audit-v4', 'dark-school-lab-audit-v5'):
        if __package__:from .school_lab_creator import handoff_lines
        else:from lab_creator import handoff_lines
        lines += ['', *handoff_lines(contribution, {'target': report['target'], 'build': {
            'solcVersion': report['compilation']['compilerVersion'], 'evmVersion': report['compilation']['evmVersion'],
            'optimizerEnabled': report['compilation']['optimizerEnabled'], 'optimizerRuns': report['compilation']['optimizerRuns'],
            'viaIR': report['compilation']['viaIR']}}, report, legacy=report['schema'] == 'dark-school-lab-audit-v4')]
    text = '\n'.join(lines) + '\n'
    c.check(not any(ord(ch) < 32 and ch not in '\n\t' for ch in text),
            'Report evidence contains control characters; prepare a clean source contribution.')
    c.check(len(text.encode('utf-8')) <= MAX_REVIEW_BYTES,
            'Review exceeds 12,000 UTF-8 bytes. Shorten it or split by region; nothing was truncated.')
    return text


def draft(folder, sha, report, source_dir=None, evidence_bundle=None):
    value, manifest = submission(folder, sha)
    if isinstance(report, dict) and report.get('schema') in LEGACY_SCHEMAS:
        report = dict(report, schema=SCHEMA)  # New rendering only; historical sealed bytes remain valid.
    validate(report, value, manifest)
    companions = {}
    for item in report['attachments']:
        c.check(source_dir is not None, 'Supply Solidity companions next to the public report JSON.')
        text = labs.read_file(source_dir / item['file'])
        c.check(len(text.encode()) <= 32768 and hashlib.sha256(text.encode()).hexdigest() == item['sha256'],
                'Solidity companion is oversized or its hash differs.')
        companions[item['file']] = text
    c.check(sum(len(t.encode()) for t in companions.values()) <= 65536, 'Combined companions exceed 64 KiB.')
    validate_companions(report, companions)
    text = render(report, value)
    if evidence_bundle is not None:
        if __package__: from . import school_lab_artifacts as artifacts
        else: import lab_artifacts as artifacts
        text += artifacts.footer(evidence_bundle)
        c.check(len(text.encode()) <= MAX_REVIEW_BYTES - 400, 'Shorten the review to leave 400 bytes for its onchain publication footer.')
    result = {'schema': report['schema'], 'kind': 'author-audit-summary', 'report': report, 'contribution': value,
              'manifest': manifest, 'recipient': manifest['auditRecipient'], 'auditor': report['auditor'],
              'companions': companions,
              'labId': manifest['id'], 'submissionSha256': sha, 'text': text,
              'textSha256': hashlib.sha256(text.encode()).hexdigest(),
              'publicationStatus': 'draft-not-approved', 'publicationEnabled': False, 'numericRating': None}
    if evidence_bundle is not None: result['evidenceBundle'] = evidence_bundle
    c.check(len(c.canonical(result)) <= 196608, 'Public draft and companions exceed the bounded export size.')
    path = labs.seal(folder, 'feedback-drafts', result)
    readable = path.with_suffix('.md')
    if readable.exists():
        c.check(labs.read_file(readable) == text, 'Readable review differs; preserve the original copy.')
    else:
        c.text_file(readable, text)
    if companions:
        destination = c.private_dir(path.with_name(path.stem + '-files'))
        for name, content in companions.items():
            output = destination / name
            if output.exists():c.check(labs.read_file(output) == content, 'Existing companion export differs.')
            else:c.text_file(output, content)
    return path


def validate_companions(report, companions):
    c.check(isinstance(companions, dict) and set(companions) == {x['file'] for x in report['attachments']},
            'Companion inventory differs from the report.')
    for item in report['attachments']:
        text = companions[item['file']]
        c.check(isinstance(text, str) and hashlib.sha256(text.encode()).hexdigest() == item['sha256'],
                'Companion source digest differs.')
    for finding in report['findings']:
        if finding['codeChange']:
            text = companions[finding['patchFile']]
            marker = re.escape('AUDIT FIX ' + finding['id'])
            c.check(re.search(r'(?m)^\s*(?://|/\*)\s*' + marker + r'\b', text)
                    and re.search(r'\b(?:function\s+\w+|constructor|receive|fallback)\s*\(', text),
                    'Each Solidity fix must include its updated function and a // or /* AUDIT FIX <finding ID> comment.')


def validate_draft(value):
    c.check(value.get('schema') in (SCHEMA, *LEGACY_SCHEMAS) and value.get('kind') == 'author-audit-summary'
            and value['schema'] == value['report']['schema'],
            'Use a structured public report; legacy free-text drafts cannot be planned.')
    validate(value['report'], value['contribution'], value['manifest'])
    validate_companions(value['report'], value['companions'])
    expected = render(value['report'], value['contribution'])
    if 'evidenceBundle' in value:
        if __package__: from . import school_lab_artifacts as artifacts
        else: import lab_artifacts as artifacts
        expected += artifacts.footer(value['evidenceBundle'])
    c.check(len(expected.encode()) <= MAX_REVIEW_BYTES, 'Review plus evidence reference exceeds 12,000 bytes.')
    c.check(value['text'] == expected and value['textSha256'] == hashlib.sha256(expected.encode()).hexdigest()
            and value['auditor'] == value['report']['auditor'] and value['recipient'] == value['manifest']['auditRecipient']
            and value['submissionSha256'] == labs.digest(value['contribution'])
            and value['publicationEnabled'] is False and value['numericRating'] is None,
            'Public review differs from its structured report or evidence.')
