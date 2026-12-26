"""Retain proposed-change decisions and paired correctness evidence; never execute code."""
import json
if __package__:
    from . import school_cli as c, school_labs as labs
else:
    import school as c
    import labs


INSTRUCTIONS = '''For each finding, decide whether to propose a focused change, defer for requirements/evidence,
or recommend no code change, and explain why in answers/changes.json. Do not invent a patch to meet a quota.
When agreed requirements support a correction, propose the smallest scoped change in workspace/;
include the updated Solidity function in its full source file and clearly mark edits with comments.
Link the finding and requirement, explain behavior changed, compatibility/migration implications and tradeoffs.
The creator and their own agent decide whether to accept/apply the proposal; you do not merge for them.

For each Solidity patch, write or meaningfully adapt your own bounded functional correctness tests from the
documented requirement. Retain the actual test source under answers/; running only the supplied baseline suite
does not satisfy this comparison. Check relevant ordinary cases, documented boundaries and unchanged behavior.
Use isolated synthetic fixtures. Do not build exploit reproductions, live attack tests or offensive workflows.
Use the SAME authored test files against the frozen original and the proposed implementation, keeping compiler,
EVM target, tool versions, fixtures and seeds/settings comparable. Keep inputs/ unchanged. Do not weaken the
assertion or change expected behavior between runs just to obtain a pass. If a harness must differ, retain both
versions, explain why, and report that limitation rather than claim a controlled comparison.
Compile original and proposed sources separately using the pinned settings. Run the existing relevant regression
suite against both too; explain any unavailable baseline suite. Preserve actual commands, settings, outputs,
warnings, failures, seeds, run counts and limitations. A known intended-behavior mismatch may fail before and pass
after; both passing, both failing or an unexecuted check does not demonstrate that the concern was corrected.
Never manufacture an initial failure. State exactly what the evidence improved and what remains untested.
Prefer local tools, then an available hosted execution service. If neither can run, retain proposed source/test
files and mark the corresponding checks not-run with reasons. An unexecuted proposal must not be called verified.

Complete changes.json decisions for every finding and comparisons for every changed Solidity file. Use
CHANGE_COMPARISON_TEMPLATE.json for a comparison entry; originalCheckId/proposedCheckId reference the same
authored test suite on each target. regressionCheckIds references the baseline suite on both targets (or explain
its absence in limitations). environmentFile records both commands, actual settings and fixture/seed differences.
originalSourceSha256 and proposedSourceSha256 are SHA-256 of canonical JSON filename-to-file-SHA256 inventories
for inputs/ and workspace/ respectively (sorted keys, separators comma/colon, ASCII JSON, UTF-8 bytes).
Test files and environment evidence are retained automatically. Execution and test authorship remain declarations;
the collector checks bindings and completeness, not semantic correctness, genuine execution or creator approval.'''


def template(frozen):
    return {'schema': 1, 'roundSha256': labs.digest(frozen), 'decisions': [], 'comparisons': []}


def comparison_template(frozen):
    return {'id': 'C1', 'findingIds': [], 'requirementIds': [], 'changedFiles': [],
            'testOrigin': 'auditor-authored', 'testFiles': [], 'environmentFile': '',
            'originalSourceSha256': labs.digest(frozen['sourceFiles']), 'proposedSourceSha256': '',
            'originalCheckId': '', 'proposedCheckId': '', 'regressionCheckIds': [],
            'expectedDifference': '', 'observedDifference': '', 'tradeoffs': '', 'limitations': ''}


def validate(folder, frozen, report, changed, files, evidence, io):
    data = io.read_bytes(folder / 'answers' / 'changes.json')
    try: value = json.loads(data)
    except ValueError: raise c.SchoolError('changes.json must contain valid JSON.') from None
    c.check(isinstance(value, dict) and set(value) == {'schema', 'roundSha256', 'decisions', 'comparisons'}
            and value['schema'] == 1 and value['roundSha256'] == labs.digest(frozen), 'changes.json must bind to this round.')
    findings = {row['id']: row for row in report['findings']}
    requirements = {row['id']: row for row in frozen['requirements']['items']}
    checks = {row['id']: row for row in report['checks']}
    decisions = value['decisions']; comparisons = value['comparisons']
    c.check(isinstance(decisions, list) and len(decisions) <= 100 and isinstance(comparisons, list)
            and len(comparisons) <= 100, 'List bounded change decisions and comparisons.')
    seen = set(); patch_files = set(); patch_findings = set(); changed_sol = {n for n in changed if n.endswith('.sol')}
    for row in decisions:
        c.check(isinstance(row, dict) and set(row) == {'findingId', 'disposition', 'rationale', 'files'}
                and row['findingId'] in findings and row['findingId'] not in seen, 'Give one change decision for each finding.')
        seen.add(row['findingId']); io.text(row['rationale'], 'Change rationale')
        disposition = row['disposition']
        c.check(disposition in ('solidity-patch', 'non-solidity-change', 'no-change', 'blocked'), 'Invalid change disposition.')
        c.check(isinstance(row['files'], list) and len(row['files']) <= 100
                and all(isinstance(n, str) for n in row['files']) and set(row['files']) <= set(changed),
                'Change decisions must reference actual changed workspace paths.')
        if disposition == 'solidity-patch':
            c.check(set(row['files']) & changed_sol, 'A Solidity patch decision needs changed Solidity source.')
            patch_files.update(row['files']); patch_findings.add(row['findingId'])
        elif disposition == 'non-solidity-change':
            c.check(row['files'] and not set(row['files']) & changed_sol, 'Non-Solidity decisions must identify non-Solidity edits.')
        else: c.check(not row['files'], 'Blocked/no-change decisions must not claim changed files.')
    c.check(seen == set(findings), 'changes.json must explain patch, defer or no-change for every finding.')
    c.check(changed_sol <= patch_files, 'Every changed Solidity file needs a finding-linked patch decision.')

    def retain(name):
        io.safe_name(name)
        c.check(name not in ('READY.json', 'review.json', 'changes.json', 'CHANGE_COMPARISON_TEMPLATE.json'),
                'Retain supporting test/environment files, not templates or report metadata.')
        evidence[name] = io.read_bytes(folder / 'answers' / name)

    def check_ref(key, target):
        c.check(isinstance(key, str) and key in checks and checks[key]['target'] == target
                and checks[key]['kind'] in ('functional', 'invariant'), 'Comparison checks must reference functional/invariant checks on the correct target.')
        return checks[key]

    ids = set(); covered = set(); compared_findings = set()
    for row in comparisons:
        fields = set(comparison_template(frozen))
        c.check(isinstance(row, dict) and set(row) == fields, 'Use all comparison fields in CHANGE_COMPARISON_TEMPLATE.json.')
        key = c.safe_id(row['id']); c.check(key not in ids, 'Duplicate comparison ID.'); ids.add(key)
        for field, allowed in (('findingIds', patch_findings), ('requirementIds', set(requirements)), ('changedFiles', patch_files)):
            c.check(isinstance(row[field], list) and row[field] and len(row[field]) <= 100
                    and all(isinstance(v, str) for v in row[field]) and set(row[field]) <= allowed,
                    'Comparison ' + field + ' must link the proposed patch and requirements.')
        c.check(set(row['changedFiles']) & changed_sol, 'Compare at least one changed Solidity file.')
        for finding in row['findingIds']:
            decision = next(v for v in decisions if v['findingId'] == finding)
            c.check(set(decision['files']) & set(row['changedFiles']), 'Comparison must include the linked finding patch files.')
            c.check(set(findings[finding]['requirementIds']) <= set(row['requirementIds']),
                    'Comparison must cover the linked finding requirements, not substitute unrelated requirements.')
        c.check(all(requirements[key]['status'] == 'creator-stated' for key in row['requirementIds']),
                'Obtain creator-stated requirements before claiming a corrective comparison.')
        compared_findings.update(row['findingIds']); covered.update(row['changedFiles'])
        c.check(row['testOrigin'] in ('auditor-authored', 'auditor-adapted'), 'Declare auditor-authored or meaningfully adapted tests.')
        c.check(isinstance(row['testFiles'], list) and 1 <= len(row['testFiles']) <= 30, 'Retain the actual authored comparison tests.')
        for name in row['testFiles']: retain(name)
        retain(row['environmentFile'])
        c.check(row['originalSourceSha256'] == labs.digest(frozen['sourceFiles'])
                and row['proposedSourceSha256'] == labs.digest(io.inventory(files)), 'Comparison source inventories do not match the frozen original and current proposal.')
        original = check_ref(row['originalCheckId'], 'original'); proposed = check_ref(row['proposedCheckId'], 'proposed')
        c.check(original['kind'] == proposed['kind'], 'Use the same comparison check type before and after.')
        regression_ids = row['regressionCheckIds']
        c.check(isinstance(regression_ids, list) and len(regression_ids) <= 100, 'List baseline regression check IDs or explain their absence.')
        regression_targets = set()
        for key in regression_ids:
            c.check(isinstance(key, str) and key in checks and key not in (row['originalCheckId'], row['proposedCheckId'])
                    and checks[key]['kind'] in ('functional', 'invariant'), 'Regression checks must be separate from the authored comparison.')
            regression_targets.add(checks[key]['target'])
        c.check(not regression_ids or regression_targets == {'original', 'proposed'}, 'Disclose baseline regression checks for both targets.')
        for field in ('expectedDifference', 'observedDifference', 'tradeoffs', 'limitations'): io.text(row[field], field)
        if any(findings[key]['status'] == 'verified-fixed' for key in row['findingIds']):
            builds = [v for v in report['checks'] if v['kind'] == 'compilation']
            c.check(original['status'] != 'not-run' and proposed['status'] == 'passed'
                    and all(v['status'] == 'passed' for v in builds)
                    and {v['target'] for v in builds} == {'original', 'proposed'}
                    and regression_ids and all(checks[k]['status'] == 'passed' for k in regression_ids if checks[k]['target'] == 'proposed'),
                    'Do not mark a patch verified-fixed without executed comparison, passing builds and passing proposed regressions.')
    c.check(changed_sol <= covered and patch_findings <= compared_findings, 'Every Solidity patch needs an authored before/after comparison disclosure.')
    evidence['changes.json'] = data
    c.check(len(evidence) <= io.MAX_FILES and sum(map(len, evidence.values())) <= io.MAX_TOTAL, 'Change evidence exceeds round limits.')
    return value


def markdown(value, report):
    checks = {row['id']: row for row in report['checks']}
    lines = ['', '## Proposed changes and comparison evidence', '',
             'Statuses below are agent-reported. Retained files do not independently prove execution or correctness.', '']
    for row in value['decisions']:
        lines += ['- ' + row['findingId'] + ' — ' + row['disposition'] + ': ' + row['rationale']]
    if not value['decisions']: lines += ['No finding-linked changes proposed.']
    for row in value['comparisons']:
        before = checks[row['originalCheckId']]['status']; after = checks[row['proposedCheckId']]['status']
        lines += ['', '### ' + row['id'] + ' — ' + ', '.join(row['findingIds']), '',
                  'Same declared authored test suite: original **' + before + '** → proposed **' + after + '**.',
                  'Changed files: ' + ', '.join(row['changedFiles']),
                  'Test sources: ' + ', '.join(row['testFiles']),
                  'Environment/run details: ' + row['environmentFile'],
                  'Expected difference: ' + row['expectedDifference'], 'Observed difference: ' + row['observedDifference'],
                  'Tradeoffs: ' + row['tradeoffs'], 'Limitations: ' + row['limitations']]
        if 'not-run' in (before, after): lines += ['Comparison not fully executed; improvement is not demonstrated.']
        elif (before, after) != ('failed', 'passed'):
            lines += ['These outcomes alone do not demonstrate correction; assess the stated difference and evidence.']
        else: lines += ['Reported fail-to-pass result requires evidence review; it is not a security guarantee.']
        lines += ['Baseline regressions: ' + (', '.join(k + '=' + checks[k]['status'] for k in row['regressionCheckIds']) or
                                              'not supplied; see limitations.')]
    return lines
