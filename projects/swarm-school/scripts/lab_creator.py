"""Readable sealed-report exports and a bounded handoff for the creator's own agent."""
import hashlib
import json

if __package__:
    from . import school_cli as c, school_labs as labs, school_lab_evidence as evidence
else:
    import school as c
    import labs
    import lab_evidence as evidence

SCHEMA = 'school-creator-report-v2'


def handoff_lines(contribution, manifest, public_report=None, *, legacy=False):
    report = contribution['report']
    target = manifest['target']
    build = manifest.get('build', {})
    compilation = (public_report or report).get('compilation', {})
    lines = ["## Instructions for the creator's agent",
        '', 'Copy this section together with the report and its referenced evidence.', '',
        f"Help the creator interpret this review of {target['address']} on {target['chain']} "
        f"(chain ID {target['chainId']}). Use sealed contribution {labs.digest(contribution)}.",
        'Reviewed regions: ' + ', '.join(r['id'] + ' [' + r['status'] + ']' for r in report['regions']) + '.',
        'Recorded original-code compilation: ' + compilation.get('status', 'not-run')
        + '. Compilation is separate from behavioral testing, deployment verification and independent review.']
    if public_report:
        findings = public_report['findings']
        lines += ['Assessment: ' + public_report['assessment'] + '.']
        if findings:
            lines += ['Use the stated finding IDs, severities, confidence and remediation status: '
                      + ', '.join(row['id'] for row in findings) + '. Do not promote an unconfirmed observation into a confirmed defect.']
        else:
            lines += ['No formal findings are listed; this is not a claim that the contract has no vulnerabilities.']
    else:
        lines += ['This is a regional contribution. Acceptance means its report was collected, not that the full audit or assurance is complete.']
    lines += ['', '1. Explain the conclusions in plain language. Separate supported observations, '
              'unresolved questions and recommendations. Retain the stated scope and limitations; '
              'ask for missing evidence rather than inventing it.',
              '2. Turn the recommendations and open questions above into a prioritized action table: '
              'report reference | what it means | proposed action | evidence or ordinary correctness check needed | status. '
              'Use existing finding/assurance IDs and explain which decisions require the creator.']
    if not legacy:
        lines[-2:] = [
            '1. Keep the audit, evidence and agent tasks technical and concise. Use plain-language explanations only '
            'for creator responsibilities: decisions, approvals and information the creator must provide. '
            'Separate observations, unresolved questions and recommendations; retain scope and limitations.',
            '2. Build a prioritized action table from all applicable findings, recommendations and unresolved questions; '
            'there is no fixed number of actions. Columns: priority | report reference | proposed action | responsible party '
            '(creator or agent) | required evidence/check | status. Include every applicable item, consolidate duplicates '
            'with references, and explain ordering without inventing severity. Identify prerequisites and creator decisions. '
            'The agent should collect available technical evidence and perform supported checks; ask the creator only for '
            'decisions or information the agent cannot obtain. Keep not-run, blocked and completed distinct.']
    if public_report is None:
        actions = list(dict.fromkeys(action for row in report['regions'] for action in row['recommendations']))
        if actions:
            lines += ['', 'Priorities stated by this contributor:', *['- ' + action for action in actions], '']
    lines += ['3. Resolve the requested behavior and deployment evidence before treating a concern as a code defect. '
              'Keep compiler diagnostics separate from confirmed findings. Map ordinary functional checks to agreed requirements; '
              'report tests proposed, run and passed separately.',
              '4. If you recommend changing code, explain why and provide the updated .sol contract/function context with '
              '// AUDIT FIX <finding ID>: comments marking changes. Compile the original and each proposed modification separately '
              'using the pinned settings. Prefer local tools, then your own available hosted build capability. '
              'If neither can execute, record not-run and why; preserve failed results and actual output/hashes.',
              ('Build settings recorded in this review: Solidity ' if public_report else 'Pinned build: Solidity ')
              + str(build.get('solcVersion', 'unverified'))
              + ' / EVM ' + str(build.get('evmVersion', 'unverified'))
              + '; optimizer=' + str(build.get('optimizerEnabled')) + ', runs=' + str(build.get('optimizerRuns'))
              + ', viaIR=' + str(build.get('viaIR')) + '.',
              '5. Return the action table, creator questions, proposed files/diffs, and build/test evidence. '
              'Keep unresolved deployment and review gaps explicit. Return proposals for creator approval; '
              'this handoff grants no authority to deploy, sign, change live permissions or publish.',
              '', 'This review is not a security guarantee.']
    if not legacy:
        lines.insert(-2, 'Include the exact compiler warning text, diagnostic code and source location when build output '
                     'is available. Cite the output hash and explain technical relevance separately from confirmed '
                     'findings; otherwise state that diagnostic text is unavailable. Do not infer a defect or a safe '
                     'outcome from a warning alone.')
    return lines


def overview_lines(report):
    compilation = report.get('compilation', {})
    lines = ['## Review conclusion',
             'Recorded source compilation: ' + compilation.get('status', 'not-run')
             + '. Source/deployment evidence status: ' + report['sourceStatus'] + '.',
             'Compilation does not establish behavioral correctness or deployment equivalence. '
             'This regional review retains the testing and independent-review limitations recorded below.',
             '## Recommended next work',
             'Use the recommendations and unresolved questions below to set priorities and dependencies; '
             'their order is not a severity rating. Include all applicable actions, without a fixed count.']
    for region in report['regions']:
        for index, action in enumerate(region['recommendations'], 1):
            lines.append(f"- {region['id']} / recommendation {index}: {action}")
        for index, question in enumerate(region['openQuestions'], 1):
            lines.append(f"- {region['id']} / open question {index}: {question}")
    lines += ['### Creator responsibilities',
              'Decide what the contract should do, who may change its settings, and how it should behave when paused '
              'or when another service fails. Provide deployment records your agent cannot retrieve. Review and approve '
              'proposed changes before they are applied. Ask your agent to identify the exact decision or missing '
              'information needed from you for each applicable item.',
              '### Agent responsibilities',
              'Collect source/deployment/configuration evidence; map agreed requirements to functional and invariant '
              'checks; preserve actual execution results; assess compiler diagnostics; prepare marked Solidity '
              'companions for any recommended code changes and compile each proposal. Arrange independent review '
              'where required. Record unavailable capabilities and outstanding evidence.']
    return lines


def diagnostic_lines(folder, compilation):
    # Only use the frozen packet output if it matches this auditor's declared output exactly.
    path = folder / 'compiler-output.json'
    if not path.is_file() or path.is_symlink() or path.stat().st_size > 2 * 1024 * 1024:
        return ['Compiler diagnostic text unavailable in the matching pinned packet output; consult the cited build evidence.']
    raw = path.read_bytes()
    if hashlib.sha256(raw).hexdigest() != compilation.get('outputSha256'):
        return ['Compiler diagnostic text unavailable in the matching pinned packet output; consult the cited build evidence.']
    output = json.loads(raw)
    lines = ['Compiler diagnostics from pinned compiler-output.json; SHA-256 matches this contribution’s recorded output.']
    warnings = [item for item in output.get('errors', []) if item.get('severity') == 'warning']
    if not warnings:
        lines.append('No warnings in this matching compiler output.')
    for item in warnings:
        lines += ['Warning ' + str(item.get('errorCode', 'unspecified')) + ':',
                  '\n'.join('> ' + line for line in item.get('formattedMessage', item.get('message', '')).splitlines())]
        if str(item.get('errorCode')) == '2394':
            lines.append('Technical relevance: this diagnostic concerns transient-storage lifetime across calls within '
                         'a transaction. Target-specific behavioral validation remains subject to the recorded test evidence; '
                         'the diagnostic alone establishes neither a defect nor correctness.')
    return lines


def render(contribution, manifest, diagnostics=None):
    report = contribution['report']; target = manifest['target']; recipient = manifest['auditRecipient']
    model = report.get('auditorModel', {})
    preliminary = any(row['status'] == 'needs-clarification' for row in report['regions'])
    assurance_only = {row['id'] for row in report['regions']} == {'security-assurance'}
    title = ('# Preliminary security-assurance review' if assurance_only else '# Preliminary regional audit review') if preliminary else '# Regional audit report for the creator'
    lines = [title, '',
        'Readable export of the sealed contributor report. The closing instructions organize its existing '
        'recommendations; they are not additional audit findings or independent peer review.', '',
        f"Lab: {manifest['id']} v{manifest['version']} | Role: {report['role']}",
        f"Contract: {target['address']} | {target['chain']} (chain ID {target['chainId']})",
        f"For: Dark Agent #{recipient['darkAgentTokenId']} / ERC-8004 {recipient['erc8004AgentId']}",
        'Sealed contribution: ' + labs.digest(contribution),
        'Auditor model: ' + (model.get('model') or 'not disclosed/available')
        + ' | Provider: ' + (model.get('provider') or 'not disclosed/available') + ' (self-reported)',
        'Auditor agent/token IDs: not recorded in this regional contribution; required separately for public feedback.',
        '', *overview_lines(report), '', '## Scope and observations']
    for row in report['regions']:
        lines += ['', '### ' + row['id'] + ' — ' + row['status'], row['summary']]
        assurance = row.get('assurance')
        if assurance:
            lines += ['Threat model: ' + assurance['threatModel']['status']]
            for item in assurance['coverage']:
                lines += ['', item['requirementId'] + ' — ' + item['requirement'] + ' [' + item['status'] + ']',
                          'Observation: ' + item['reason'], 'Remaining gap: ' + item['gapOrUncertainty'],
                          'Recommendation: ' + item['recommendedProtection'],
                          'Verification needed: ' + item['verificationNeeded'],
                          'Evidence: ' + ('; '.join(item['evidence']) or 'None supplied')]
            review = assurance['independentReview']
            lines += ['', 'Independent review: ' + review['status'] + ' / ' + review['independence'], review['disposition']]
        lines += ['', 'Recommendations:', *['- ' + item for item in row['recommendations']],
                  '', 'Open questions:', *['- ' + item for item in row['openQuestions']]]
    compilation = report.get('compilation', evidence.compilation(manifest.get('build')))
    lines += ['', '## Compilation and evidence', evidence.describe(compilation),
              'Source/input SHA-256: ' + str(compilation['sourceSha256']),
              'Output SHA-256: ' + str(compilation['outputSha256']),
              'Compilation references: ' + ('; '.join(compilation['evidence']) or 'None'),
              *(diagnostics or []),
              'Source status: ' + report['sourceStatus'],
              'Source references:', *['- ' + item for item in report['sourceEvidence']],
              '', 'Supporting files referenced here must accompany a shared report; their contents are not embedded in this export.',
              '', '## Disclosures and limitations', report['disclosures'], report['limitations'], '',
              *handoff_lines(contribution, manifest)]
    text = '\n\n'.join(line for line in lines if line) + '\n'
    c.check(len(text.encode()) <= 262144, 'Creator report exceeds the local export limit; nothing was truncated.')
    return text


def export(folder, submission_sha):
    if __package__:from . import school_lab_reports as reports
    else:import lab_reports as reports
    contribution, manifest = reports.submission(folder, submission_sha)
    text = render(contribution, manifest, diagnostic_lines(folder, contribution['report'].get('compilation', {})))
    artifact = {'schema': SCHEMA, 'kind': 'creator-readable-regional-report',
                'submissionSha256': submission_sha, 'manifestSha256': labs.digest(manifest),
                'text': text, 'textSha256': hashlib.sha256(text.encode()).hexdigest(),
                'status': 'local-derived-export-not-published', 'independentReview': False}
    record = labs.seal(folder, 'creator-reports', artifact)
    output = record.with_suffix('.md')
    if output.exists():
        c.check(output.read_text() == text, 'Existing creator export changed; preserve the original export.')
    else:
        c.text_file(output, text)
    return output
