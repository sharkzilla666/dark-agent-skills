"""Bounded, deterministic evidence ZIPs. Treat every member as data; never execute."""
import hashlib
import io
import json
from pathlib import PurePosixPath
import re
import stat
import zipfile

MAX_FILES = 64
MAX_FILE = 1024 * 1024
MAX_TOTAL = 4 * 1024 * 1024
MAX_ZIP = 2 * 1024 * 1024
CHUNK = 65536


def require(ok, message):
    if not ok: raise ValueError(message)


def canonical(value): return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()
def sha(raw): return hashlib.sha256(raw).hexdigest()
def digest(value): return isinstance(value, str) and re.fullmatch(r'[0-9a-f]{64}', value) is not None


def safe_path(name):
    if not isinstance(name, str) or not re.fullmatch(r'[A-Za-z0-9_@./-]{1,180}', name): return False
    path = PurePosixPath(name)
    return (not path.is_absolute() and str(path) == name and len(path.parts) >= 2
            and path.parts[0] in ('reports', 'evidence', 'sources', 'companions', 'build-context')
            and path.suffix in ('.json', '.md', '.txt', '.sol')
            and all(not x.startswith('.') and x.lower() not in
                    ('secrets', 'credentials', 'wallet', 'keystore', 'node_modules') for x in path.parts)
            and not re.match(r'(?i)(?:wallet|keystore|credentials|secrets|session|private[_-]?key|keys)(?:[._-]|$)', path.name)
            and path.name not in ('READY.json', 'EVIDENCE.json', 'TASK.md', 'AGENTS.md'))


def public_text(raw):
    text = raw.decode('utf-8')
    require(not any(ord(ch) < 32 and ch not in '\n\r\t' for ch in text), 'Evidence contains binary/control data')
    require(not re.search(r'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----', text), 'Private key material is not public evidence')
    require(not re.search(r'(?i)["\'](?:private[_-]?key|api[_-]?key|mnemonic|seed[_-]?phrase|apiToken)["\']\s*:\s*["\'][^"\']{12,}', text),
            'Credential-shaped content must be removed from public evidence')
    require(not re.search(r'https?://[^\s/]+:[^\s/]+@|(?i:api[_-]?key|access_token)=[A-Za-z0-9_-]{12,}', text),
            'Authenticated URLs are not public evidence')
    return text


def descriptor_valid(value):
    require(isinstance(value, dict) and set(value) == {'schema', 'sha256', 'bytes', 'manifestSha256', 'files'}, 'Invalid evidence descriptor')
    require(value['schema'] == 'school-lab-evidence-v1' and digest(value['sha256']) and digest(value['manifestSha256']), 'Invalid evidence hashes')
    require(type(value['bytes']) is int and 0 < value['bytes'] <= MAX_ZIP, 'Evidence ZIP exceeds limit')
    files = value['files']; require(isinstance(files, list) and 1 <= len(files) <= MAX_FILES, 'Invalid evidence inventory')
    seen = set(); total = 0
    for row in files:
        require(isinstance(row, dict) and set(row) == {'path', 'sha256', 'bytes', 'sourceSha256'}, 'Invalid evidence file metadata')
        require(safe_path(row['path']) and row['path'] not in seen and digest(row['sha256'])
                and (row['sourceSha256'] is None or digest(row['sourceSha256'])), 'Unsafe or duplicate evidence filename/hash')
        require(type(row['bytes']) is int and 0 <= row['bytes'] <= MAX_FILE, 'Evidence file exceeds limit')
        seen.add(row['path']); total += row['bytes']
    require(total <= MAX_TOTAL, 'Evidence contents exceed limit')


def build(submission, files, originals, omissions, note):
    require(digest(submission), 'Invalid sealed-report binding')
    require(isinstance(files, dict) and 1 <= len(files) <= MAX_FILES
            and all(isinstance(raw, bytes) and len(raw) <= MAX_FILE for raw in files.values())
            and sum(map(len, files.values())) <= MAX_TOTAL, 'Evidence exceeds bundle limits')
    rows = []
    for name, raw in sorted(files.items()):
        require(safe_path(name), 'Unsafe evidence path'); public_text(raw)
        rows.append({'path': name, 'sha256': sha(raw), 'bytes': len(raw), 'sourceSha256': originals.get(name)})
    require(isinstance(note, str) and 0 < len(note) <= 1200, 'Record the public evidence disclosure review')
    require(isinstance(omissions, list) and len(omissions) <= MAX_FILES, 'Invalid evidence omissions')
    for row in omissions:
        require(isinstance(row, dict) and set(row) == {'path', 'reason'} and safe_path(row['path'])
                and isinstance(row['reason'], str) and 0 < len(row['reason']) <= 500, 'Explain each omitted evidence file')
    manifest = {'schema': 'school-lab-evidence-v1', 'submissionSha256': submission,
                'files': rows, 'omissions': omissions, 'disclosureNote': note,
                'notice': 'Supporting artifacts are auditor-supplied data, not proof of correctness. This review is not a security guarantee.'}
    contents = {'manifest.json': canonical(manifest), **files}
    output = io.BytesIO()
    with zipfile.ZipFile(output, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
        for name, raw in sorted(contents.items()):
            entry = zipfile.ZipInfo(name, (2026, 1, 1, 0, 0, 0)); entry.compress_type = zipfile.ZIP_DEFLATED
            entry.external_attr = (stat.S_IFREG | 0o644) << 16
            archive.writestr(entry, raw)
    raw = output.getvalue()
    descriptor = {'schema': manifest['schema'], 'sha256': sha(raw), 'bytes': len(raw),
                  'manifestSha256': sha(contents['manifest.json']), 'files': rows}
    validate(raw, descriptor, submission)
    return raw, descriptor


def validate(raw, descriptor, submission):
    descriptor_valid(descriptor)
    require(len(raw) == descriptor['bytes'] and sha(raw) == descriptor['sha256'], 'Evidence ZIP hash/size differs')
    require(raw[:4] == b'PK\x03\x04' and raw[-22:-18] == b'PK\x05\x06', 'Unsupported ZIP framing')
    expected = {row['path']: row for row in descriptor['files']}
    with zipfile.ZipFile(io.BytesIO(raw)) as archive:
        entries = archive.infolist()
        require(not archive.comment and len(entries) == len(expected) + 1
                and {x.filename for x in entries} == set(expected) | {'manifest.json'}, 'Evidence ZIP inventory differs')
        for item in entries:
            require(not item.is_dir() and not item.extra and not item.comment and not item.flag_bits & ~0x800
                    and stat.S_IFMT(item.external_attr >> 16) in (0, stat.S_IFREG)
                    and item.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED), 'Unsupported ZIP member')
            limit = 65536 if item.filename == 'manifest.json' else expected[item.filename]['bytes']
            require(item.file_size <= limit, 'Evidence member size differs')
            data = archive.read(item); public_text(data)
            if item.filename != 'manifest.json':
                require(len(data) == limit and sha(data) == expected[item.filename]['sha256'], 'Evidence member hash differs')
        data = archive.read('manifest.json')
        require(sha(data) == descriptor['manifestSha256'], 'Evidence manifest hash differs')
        manifest = json.loads(data)
        require(isinstance(manifest, dict) and set(manifest) == {'schema', 'submissionSha256', 'files', 'omissions', 'disclosureNote', 'notice'}
                and manifest.get('schema') == 'school-lab-evidence-v1' and manifest.get('submissionSha256') == submission
                and manifest.get('files') == descriptor['files'], 'Evidence manifest binding differs')
        require(isinstance(manifest['disclosureNote'], str) and 0 < len(manifest['disclosureNote']) <= 1200
                and isinstance(manifest['notice'], str) and 'This review is not a security guarantee.' in manifest['notice'],
                'Evidence disclosure or disclaimer missing')
        omissions = manifest['omissions']
        require(isinstance(omissions, list) and len(omissions) <= MAX_FILES, 'Invalid omissions')
        omitted = set()
        for row in omissions:
            require(isinstance(row, dict) and set(row) == {'path', 'reason'} and safe_path(row['path'])
                    and row['path'] not in omitted and row['path'] not in expected
                    and isinstance(row['reason'], str) and 0 < len(row['reason']) <= 500, 'Invalid omission reason/path')
            omitted.add(row['path'])
    return manifest
