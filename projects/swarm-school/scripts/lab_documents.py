"""Publish the already-approved creator review after confirmed onchain delivery."""
if __package__:
    from . import school_cli as c, school_labs as labs, school_lab_reports as reports
else:
    import school as c
    import labs, lab_reports as reports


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
    # The caller freshly verifies the exact plan/transaction before reaching this step.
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
    return result


def sync(school, folder, draft, confirmation):
    if confirmation.get('phase') != 'confirmed': return None
    try:
        return publish(school, folder, draft, confirmation)
    except (c.SchoolError, OSError) as exc:
        print('Onchain delivery is confirmed; the Markdown download is not yet confirmed available.')
        print('Download synchronization:', str(exc))
        print('Choose Delivery status or Download review Markdown to resume. No new approval or transaction is needed.')
        return None
