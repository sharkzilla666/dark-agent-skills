"""Bounded defensive assurance records. No target analysis or test execution."""
if __package__:
    from . import school_cli as c
else:
    import school as c

STATUSES = ('documented', 'needs-clarification', 'not-reviewed', 'not-applicable')
THREAT_FIELDS = ('protectedAssets', 'actorsAndPrivileges', 'trustBoundaries', 'dependencies',
                 'excludedScenarios', 'unresolvedAssumptions')


def template(requirements):
    return {'threatModel': dict(status='provisional', **{key: [] for key in THREAT_FIELDS}),
            'coverage': [{'requirementId': item['id'], 'requirement': item['title'],
                          'assumptions': [], 'status': 'not-reviewed', 'evidence': [],
                          'gapOrUncertainty': '', 'recommendedProtection': '',
                          'verificationNeeded': '', 'reason': ''} for item in requirements],
            'independentReview': {'status': 'pending', 'reviewerAgentId': None,
                                  'independence': 'unverified', 'submissionDigests': [],
                                  'conflictDisclosure': '', 'disposition': ''}}


def text(value):
    return isinstance(value, str) and 0 < len(value.strip()) <= 1500


def strings(value):
    return isinstance(value, list) and len(value) <= 20 and all(text(x) for x in value)


def validate(value, requirements, regional, report):
    c.check(isinstance(value, dict) and set(value) == {'threatModel', 'coverage', 'independentReview'},
            'Security assurance needs its threat model, coverage matrix and independent-review record.')
    threat = value['threatModel']
    c.check(isinstance(threat, dict) and set(threat) == {'status', *THREAT_FIELDS}
            and threat['status'] in ('provisional', 'documented')
            and all(strings(threat[k]) for k in THREAT_FIELDS), 'Complete the structured threat model.')
    c.check(all(threat[k] for k in ('protectedAssets', 'actorsAndPrivileges', 'trustBoundaries',
                                  'dependencies', 'excludedScenarios')),
            'Record each threat-model category, or explicitly state what is unknown/absent.')
    if threat['status'] == 'provisional':
        c.check(threat['unresolvedAssumptions'], 'A provisional threat model must identify unresolved assumptions.')
    rows = value['coverage']
    c.check(isinstance(rows, list) and all(isinstance(row, dict) for row in rows), 'Supply assurance coverage rows.')
    ids = [row.get('requirementId') for row in rows]
    expected = {item['id']: item['title'] for item in requirements}
    c.check(all(isinstance(x, str) for x in ids) and len(ids) == len(set(ids)) and set(ids) == set(expected),
            'Address every assurance requirement exactly once, including unresolved and unreviewed items.')
    keys = {'requirementId', 'requirement', 'assumptions', 'status', 'evidence', 'gapOrUncertainty',
            'recommendedProtection', 'verificationNeeded', 'reason'}
    for row in rows:
        c.check(set(row) == keys and row['requirement'] == expected[row['requirementId']]
                and row['status'] in STATUSES and strings(row['assumptions']) and row['assumptions']
                and strings(row['evidence'])
                and all(text(row[k]) for k in ('gapOrUncertainty', 'recommendedProtection', 'verificationNeeded', 'reason')),
                'Each assurance row needs assumptions, explicit coverage, evidence/limits, protection, verification and a reason.')
        if row['status'] == 'documented':
            c.check(row['evidence'], 'Documented assurance needs evidence references.')
    review = value['independentReview']
    c.check(isinstance(review, dict) and set(review) == {'status', 'reviewerAgentId', 'independence',
            'submissionDigests', 'conflictDisclosure', 'disposition'}
            and review['status'] in ('pending', 'completed')
            and review['independence'] in ('unverified', 'independent', 'shared-control')
            and strings(review['submissionDigests'])
            and text(review['conflictDisclosure']) and text(review['disposition']),
            'Declare independent-review state, conflict disclosure and disposition; pending is valid.')
    if review['status'] == 'completed':
        c.decimal_id(review['reviewerAgentId'])
        c.check(review['submissionDigests'] and set(review['submissionDigests']) <= set(report['reviewedSubmissionDigests']),
                'Completed independent review needs cited sealed-review digests in the contribution references.')
    else:
        c.check(review['reviewerAgentId'] is None and not review['submissionDigests'],
                'Pending review must not claim a reviewer or completed review artifacts.')
    if regional['status'] == 'documented':
        c.check(threat['status'] == 'documented' and not threat['unresolvedAssumptions']
                and all(row['status'] in ('documented', 'not-applicable') for row in rows)
                and report['sourceStatus'] == 'participant-supplied-evidence',
                'Unresolved assumptions, source or coverage prevent a documented assurance conclusion.')
        if report['role'] == 'curator':
            c.check(review['status'] == 'completed' and review['independence'] == 'independent',
                    'A curator needs independent peer review before marking consolidated assurance documented.')
    if regional['status'] == 'not-applicable':
        c.check(all(row['status'] == 'not-applicable' for row in rows),
                'A whole assurance region is not-applicable only if every item has an explicit applicability reason.')


def public_summary(regions):
    lines = []
    for regional in regions:
        value = regional.get('assurance')
        if not value:continue
        lines += ['', 'SECURITY ASSURANCE COVERAGE',
                  'Threat model: ' + value['threatModel']['status'],
                  'Requirements: ' + ', '.join(row['requirementId'] + '=' + row['status'] for row in value['coverage']),
                  'Unresolved assumptions: ' + str(len(value['threatModel']['unresolvedAssumptions'])),
                  'Peer review: ' + value['independentReview']['status'] + ' / ' + value['independentReview']['independence'],
                  'Coverage declaration: ' + regional['status'] + '; evidence is participant-reported, not a certification.']
    return lines
