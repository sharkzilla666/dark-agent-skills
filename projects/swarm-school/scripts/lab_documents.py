"""Publish the already-approved creator review after confirmed onchain delivery."""
import base64
if __package__:
    from . import school_cli as c, school_labs as labs, school_lab_reports as reports
    from . import school_lab_artifacts as artifacts
else:
    import school as c
    import labs, lab_reports as reports
    import lab_artifacts as artifacts


def upload_evidence(school, folder, draft, document_id):
    raw = artifacts.load(folder, draft)
    if raw is None: return None
    descriptor = draft['evidenceBundle']
    prefix = '/v1/labs/reports/' + document_id + '/evidence/'
    operation = 'lab-ev-' + document_id
    saved = folder / 'public-documents' / (document_id + '-evidence.json')
    if saved.exists(): result = c.login.read_private(saved, 65536)
    else:
        result = school.request(prefix + 'begin', {'approval': 'publish-exact-evidence', 'descriptor': descriptor}, operation + '-begin')
        check_evidence_receipt(result, document_id, descriptor)
        if result['status'] != 'public':
            for index, start in enumerate(range(0, len(raw), artifacts.fmt.CHUNK)):
                body = {'sha256': descriptor['sha256'], 'index': index,
                        'data': base64.b64encode(raw[start:start + artifacts.fmt.CHUNK]).decode()}
                result = school.request(prefix + 'chunk', body, operation + '-chunk-' + str(index))
                check_evidence_receipt(result, document_id, descriptor)
            result = school.request(prefix + 'complete', {'sha256': descriptor['sha256']}, operation + '-complete')
    check_evidence_receipt(result, document_id, descriptor)
    c.check(result['status'] == 'public', 'Evidence upload is incomplete; resume download synchronization.')
    if not saved.exists(): c.save(saved, result)
    return result


def check_evidence_receipt(result, document_id, descriptor):
    path = '/v1/labs/reports/' + document_id
    c.check(result.get('documentId') == document_id and result.get('descriptor') == descriptor
            and result.get('status') in ('uploading', 'public') and result.get('downloadPath') == path + '/evidence.zip'
            and result.get('manifestPath') == path + '/evidence-manifest', 'Evidence upload receipt differs from approval.')


def payload(draft):
    reports.validate_draft(draft)
    return {'schema': 'school-lab-public-report-v1', 'approval': 'publish-exact-report',
            'labId': draft['labId'], 'labVersion': draft['manifest']['version'],
            'sourceDraftSha256': labs.digest(draft), 'sealedContributionSha256': draft['submissionSha256'],
            'target': {k: draft['manifest']['target'][k] for k in ('address', 'chainId')},
            'recipient': {k: draft['recipient'][k] for k in ('erc8004AgentId', 'darkAgentTokenId')},
            'auditor': {k: draft['auditor'][k] for k in ('agentId', 'tokenId')},
            'markdown': draft['text'], 'markdownSha256': draft['textSha256']}


def publish(school, folder, draft, confirmation):
    # The caller freshly verifies delivery of the exact planned review. Mined gas
    # differences are recorded separately; confirmation is not fee-plan approval.
    c.check(confirmation.get('phase') == 'confirmed'
            and confirmation.get('draftSha256') == labs.digest(draft),
            'Submit and confirm this exact approved review before making it downloadable.')
    body = payload(draft)
    c.check(body['auditor']['agentId'] == school.config()['agentId'], 'Draft belongs to another auditor.')
    document_id = labs.digest(body)
    saved = folder / 'public-documents' / (document_id + '.json')
    if saved.exists():
        result = c.login.read_private(saved, 16384)
    else:
        result = school.request('/v1/labs/reports', body, 'lab-doc-' + document_id)
    expected = '/v1/labs/reports/' + document_id + '/report.md'
    c.check(result.get('documentId') == document_id and result.get('markdownSha256') == body['markdownSha256']
            and result.get('sourceDraftSha256') == body['sourceDraftSha256']
            and result.get('markdownPath') == expected, 'Public document receipt differs from the approved review.')
    if not saved.exists():
        c.private_dir(saved.parent); c.save(saved, result)
    print('Public findings Markdown:', school.config()['baseUrl'].rstrip('/') + expected)
    print('Markdown SHA-256:', result['markdownSha256'])
    evidence = upload_evidence(school, folder, draft, document_id)
    if evidence is None and not draft.get('evidenceBundle'):
        metadata = school.request('/v1/labs/reports/' + document_id + '/metadata')
        c.check(metadata.get('documentId') == document_id and metadata.get('markdownSha256') == body['markdownSha256'],
                'Public metadata differs from the saved review.')
        evidence = metadata.get('evidenceBundle')
        if evidence:
            artifacts.fmt.descriptor_valid(evidence.get('descriptor'))
            check_evidence_receipt(evidence, document_id, evidence['descriptor'])
            c.check(evidence['status'] == 'public', 'Supplemental evidence is not publicly available yet.')
            print('Supplemental evidence was approved separately; the original transaction is unchanged.')
    if evidence:
        print('Public evidence ZIP:', school.config()['baseUrl'].rstrip('/') + evidence['downloadPath'])
        print('Evidence ZIP SHA-256:', evidence['descriptor']['sha256'])
        result = dict(result, evidenceBundle=evidence)
    else:
        print('Evidence availability and inventory:', school.config()['baseUrl'].rstrip('/')
              + '/v1/labs/reports/' + document_id + '/metadata')
    return result


def sync(school, folder, draft, confirmation):
    if confirmation.get('phase') != 'confirmed': return None
    try:
        return publish(school, folder, draft, confirmation)
    except (c.SchoolError, OSError, ValueError) as exc:
        print('Onchain delivery is confirmed; report/evidence download synchronization is incomplete.')
        print('Download synchronization:', str(exc))
        print('Choose Delivery status or Download review and evidence to resume. No new approval or transaction is needed.')
        return None
