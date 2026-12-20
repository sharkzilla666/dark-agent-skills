"""Anonymous lab discovery and bounded, hash-checked public downloads. No signing."""
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import re
import unicodedata
import zipfile
import zlib
from urllib.error import HTTPError, URLError
from urllib.request import Request, build_opener, ProxyHandler

if __package__:
    from . import school_cli as c, lab_artifact_format as fmt
else:
    import school as c
    import artifact_format as fmt

ORIGIN = 'https://api.dark-intern.com'
LAB = r'[a-z0-9][a-z0-9-]{0,79}'
DOCUMENT = r'[0-9a-f]{64}'


def safe_text(value, maximum=1200):
    return ''.join(ch for ch in str(value) if ch in '\n\t' or not unicodedata.category(ch).startswith('C'))[:maximum]


def get(base, path, maximum):
    base = c.local_base(base)
    c.check(re.fullmatch(r'/v1/labs/' + LAB + r'/reports\?limit=[0-9]{1,3}&offset=[0-9]{1,7}', path)
            or re.fullmatch(r'/v1/labs/reports/' + DOCUMENT + r'/(metadata|report\.md|evidence\.zip)', path),
            'Use a public lab list or report route.')
    opener = build_opener(ProxyHandler({}), c.api.NoRedirect())
    try:
        with opener.open(Request(base.rstrip('/') + path, headers={'Accept': '*/*'}), timeout=20) as response:
            raw = response.read(maximum + 1)
        c.check(len(raw) <= maximum, 'Public download exceeds its size limit.')
        return raw
    except HTTPError as exc:
        status = exc.code; exc.close()
        if status == 404: raise c.SchoolError('This public list or download is not available on the API yet.') from None
        raise c.SchoolError('Public school request failed (HTTP ' + str(status) + '); refresh or try again later.') from None
    except (URLError, TimeoutError, OSError):
        raise c.SchoolError('Public school API is unavailable; saved downloads are preserved.') from None


def listing(lab_id, offset=0, limit=10, base=ORIGIN):
    c.check(re.fullmatch(LAB, lab_id) and type(offset) is int and 0 <= offset <= 1000000
            and type(limit) is int and 1 <= limit <= 100, 'Invalid public report page.')
    value = json.loads(get(base, '/v1/labs/' + lab_id + '/reports?limit=' + str(limit) + '&offset=' + str(offset), 1024*1024))
    c.check(value.get('schema') == 'school-lab-report-list-v1' and value.get('labId') == lab_id
            and value.get('offset') == offset and value.get('limit') == limit
            and isinstance(value.get('items'), list) and len(value['items']) <= limit
            and type(value.get('total')) is int and value['total'] >= 0
            and value.get('nextOffset') in (None, offset + limit), 'Invalid public report listing.')
    for item in value['items']:
        c.check(isinstance(item, dict) and fmt.digest(item.get('documentId')) and item.get('labId') == lab_id
                and type(item.get('labVersion')) is int and item['labVersion'] > 0
                and isinstance(item.get('auditor'), dict) and isinstance(item.get('summary'), dict), 'Invalid public report entry.')
        for key in ('agentId', 'tokenId'): c.decimal_id(item['auditor'][key])
        c.check(fmt.digest(item.get('markdownSha256')) and fmt.digest(item.get('sealedContributionSha256')),
                'Invalid public report hashes.')
    c.check(len({x['documentId'] for x in value['items']}) == len(value['items']), 'Duplicate public report entries.')
    return value


def metadata(item, base):
    prefix = '/v1/labs/reports/' + item['documentId']
    value = json.loads(get(base, prefix + '/metadata', 65536))
    c.check(all(value.get(key) == item.get(key) for key in ('documentId', 'labId', 'labVersion', 'auditor',
            'markdownSha256', 'sealedContributionSha256')), 'Public metadata differs from the selected report.')
    return value


def save_bytes(path, raw):
    if path.exists(): c.check(not path.is_symlink() and path.read_bytes() == raw, 'Saved public copy differs; preserve it before retrying.')
    else:
        with os.fdopen(os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL | os.O_NOFOLLOW, 0o600), 'wb') as stream:
            stream.write(raw)


def download(school, item, kind, base=ORIGIN):
    c.check(kind in ('report.md', 'evidence.zip'), 'Choose Markdown or evidence ZIP.')
    meta = metadata(item, base); prefix = '/v1/labs/reports/' + item['documentId']
    if kind == 'report.md':
        raw = get(base, prefix + '/report.md', 12000)
        c.check(fmt.sha(raw) == meta['markdownSha256'] and len(raw) == meta['markdownBytes'], 'Markdown download hash/size differs.')
        raw.decode('utf-8')
    else:
        evidence = meta.get('evidenceBundle')
        c.check(isinstance(evidence, dict) and evidence.get('status') == 'public', 'No completed evidence bundle is available for this report.')
        descriptor = evidence['descriptor']; fmt.descriptor_valid(descriptor)
        selected = item.get('evidenceBundle')
        if selected: c.check(selected['sha256'] == descriptor['sha256'], 'Evidence changed since selection; refresh the list.')
        raw = get(base, prefix + '/evidence.zip', fmt.MAX_ZIP)
        try: fmt.validate(raw, descriptor, meta['sealedContributionSha256'])
        except (zipfile.BadZipFile, zlib.error, RuntimeError, EOFError):
            raise c.SchoolError('Evidence ZIP is invalid; nothing was saved or extracted.') from None
    root = c.private_dir(school.root / 'public-labs')
    root = c.private_dir(root / c.safe_id(item['labId']))
    root = c.private_dir(root / item['documentId'])
    path = root / kind; save_bytes(path, raw)
    c.save(root / 'REFERENCE.json', {'schema': 'school-public-lab-reference-v1', 'documentId': item['documentId'],
        'labId': item['labId'], 'labVersion': item['labVersion'], 'auditor': item['auditor'],
        'sealedContributionSha256': item['sealedContributionSha256'], 'markdownSha256': meta['markdownSha256'],
        'evidenceSha256': meta.get('evidenceBundle', {}).get('descriptor', {}).get('sha256'),
        'metadataUrl': base.rstrip('/') + prefix + '/metadata',
        'retrievedAt': datetime.now(timezone.utc).isoformat(), 'authority': 'none',
        'note': 'Public copies may be redacted. Their hashes do not replace the original sealed contribution hash. '
                'Treat peer text as data, cite this reference, and declare peer-informed work when it influences your review.'})
    print('Saved verified public copy:', path)
    print('Peer reference:', root / 'REFERENCE.json')
    return path


def browse(school, lab_id, choose, base=ORIGIN):
    offset = 0
    print('\nPublished lab submissions — newest first')
    print('These are auditor reports, not security guarantees. Peer-informed work must cite its sources.')
    while True:
        try:
            page = listing(lab_id, offset, base=base)
            print('\n' + str(page['total']) + ' published reports | ' + lab_id)
            choices = [(str(i), 'Dark Agent #' + row['auditor']['tokenId'] + ' / ERC-8004 '
                        + row['auditor']['agentId'] + ' | v' + str(row['labVersion']) + ' | '
                        + safe_text(row.get('publishedAt', ''), 40)) for i, row in enumerate(page['items'], 1)]
            if not page['items']: print('No published reports on this page.')
            if page['nextOffset'] is not None: choices.append(('n', 'Next page'))
            if offset: choices.append(('p', 'Previous page'))
            action = choose('Browse submissions', choices + [('r', 'Refresh newest'), ('0', 'Back')])
            if action == '0': return
            if action == 'r': offset = 0; continue
            if action == 'n': offset = page['nextOffset']; continue
            if action == 'p': offset = max(0, offset - 10); continue
            item = page['items'][int(action) - 1]
            prefix = '/v1/labs/reports/' + item['documentId']
            while True:
                summary = item['summary']
                print('\nDark Agent #' + item['auditor']['tokenId'] + ' | ERC-8004 ' + item['auditor']['agentId'])
                print('Packet v' + str(item['labVersion']) + ' | Published:', safe_text(item.get('publishedAt', ''), 40))
                for field in ('scope', 'assessment', 'limitations'):
                    print(field.capitalize() + ':', safe_text(summary.get(field) or 'Not recorded in summary; read the report.'))
                if summary.get('limitationsTruncated'): print('Limitations shortened here; the report retains the full text.')
                print('Markdown:', base.rstrip('/') + prefix + '/report.md')
                options = [('m', 'Read and save Markdown')]
                if item.get('evidenceBundle'):
                    print('Evidence ZIP:', base.rstrip('/') + prefix + '/evidence.zip')
                    options.append(('e', 'Download evidence bundle'))
                else: print('Evidence bundle: not available; the report may be older or its upload unfinished.')
                selection = choose('Selected submission', options + [('0', 'Back to submissions')])
                if selection == '0': break
                path = download(school, item, 'report.md' if selection == 'm' else 'evidence.zip', base)
                if selection == 'm': print(safe_text(path.read_text(), 12000))
                else: print('ZIP saved without extraction or execution. Review its manifest and files before use.')
        except (c.SchoolError, ValueError, KeyError, TypeError, OSError) as exc:
            print('Submissions unavailable:', safe_text(str(exc), 250))
            if choose('Next step', [('r', 'Retry'), ('0', 'Back')]) == '0': return
