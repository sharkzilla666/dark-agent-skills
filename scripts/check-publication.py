#!/usr/bin/env python3
"""Check the exact public file inventory and scan files plus Git history."""
import json
import hashlib
import io
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import sys
import tempfile
import struct
import stat
import zipfile

ROOT = Path(__file__).resolve().parents[1]
PRIVATE_PARTS = {"secrets", "state", "keystore", "keystores", "credentials", ".school", ".school-handoff", ".ssh", ".aws", ".venv", "node_modules"}


def require(condition, message):
    if not condition:
        raise ValueError(message)


def git(*args):
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, check=True).stdout


def safe_path(name):
    path = PurePosixPath(name)
    return (not path.is_absolute() and str(path) == name and ".." not in path.parts
            and not any(p.lower() in PRIVATE_PARTS or p.lower().startswith(".env") for p in path.parts)
            and path.suffix.lower() not in {".key", ".pem", ".keystore", ".p12", ".pfx"})


def inventory():
    lines = (ROOT / "publication-files.txt").read_text().splitlines()
    require(lines and len(lines) == len(set(lines)), "Publish inventory is empty or duplicated.")
    expected = set(lines)
    require(all(safe_path(n) for n in expected), "Publish inventory contains an unsafe path.")
    actual = set()
    for directory, dirs, files in os.walk(ROOT, followlinks=False):
        if Path(directory) == ROOT and ".git" in dirs:
            dirs.remove(".git")
        for name in dirs + files:
            path = Path(directory) / name
            require(not path.is_symlink(), "Symlinks are forbidden in publication files.")
        for name in files:
            path = Path(directory) / name
            actual.add(path.relative_to(ROOT).as_posix())
    require(actual == expected, "Files differ from publication-files.txt; review the complete file inventory.")
    for name in expected:
        data = (ROOT / name).read_bytes()
        if Path(name).suffix.lower() in {'.png', '.pdf', '.zip'}:
            require(len(data) <= 25_000_000, "Publication media exceeds the reviewed size limit.")
        else:
            require(len(data) <= 1_000_000 and b"\0" not in data, "Only small UTF-8 text, inspected PNG/PDF, and inspected source ZIP files may be published.")
            data.decode("utf-8")
    require(git("rev-parse", "--is-shallow-repository").strip() == b"false", "Full Git history is required.")
    entries = git("ls-files", "--stage", "-z").split(b"\0")
    tracked = {}
    for entry in filter(None, entries):
        metadata, name = entry.split(b"\t", 1)
        mode, blob, stage = metadata.split()
        require(mode in (b"100644", b"100755") and stage == b"0", "Index contains a link, submodule or conflict.")
        tracked[name.decode()] = blob.decode()
    require(set(tracked) == expected, "Stage exactly the reviewed inventory before running this check.")
    for name, blob in tracked.items():
        require(git("cat-file", "blob", blob) == (ROOT / name).read_bytes(), "Staged bytes differ from working files; restage and review.")
    historical = git("log", "--all", "--format=", "--name-only", "-z").decode().split("\0")
    require(all(safe_path(n.strip("\n")) for n in historical if n.strip("\n")), "Git history contains a private path.")
    return len(expected)


def scan(scanner, mode, temporary, target=None):
    report = temporary / (mode + ('-extracted' if target else '') + ".json")
    command = [scanner, mode, str(target or ROOT), "--config", str(ROOT / ".gitleaks.toml"),
               "--redact=100", "--no-banner", "--no-color", "--ignore-gitleaks-allow",
               "--gitleaks-ignore-path", str(temporary / "no-ignores"),
               "--report-format", "json", "--report-path", str(report)]
    if mode == "git":
        command += ["--log-opts=--all --full-history"]
    result = subprocess.run(command, cwd=temporary, capture_output=True)
    if result.returncode:
        if report.exists():
            for finding in json.loads(report.read_text()):
                print(f"Blocked: {finding['RuleID']} at {finding['File']}:{finding['StartLine']}", file=sys.stderr)
        raise ValueError(f"{mode} secret scan failed; publication blocked. Matched text is not printed.")


def inspect_source_zip(data):
    """Decode bounded UTF-8 source archives for scanning; never extract or execute."""
    require(data.startswith(b'PK\x03\x04') and data[-22:-18] == b'PK\x05\x06',
            'ZIP has unsupported prefix, comment or trailing data.')
    text = []
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        require(not archive.comment and 0 < len(archive.infolist()) <= 256,
                'ZIP comments or excessive members are not publishable.')
        seen = set(); total = 0; cursor = 0
        for item in archive.infolist():
            name = item.filename
            require(safe_path(name) and '\\' not in name and name not in seen
                    and not any(ord(ch) < 32 for ch in name), 'ZIP has an unsafe or duplicate path.')
            seen.add(name)
            mode = item.external_attr >> 16
            require(not item.is_dir() and stat.S_IFMT(mode) in (0, stat.S_IFREG)
                    and not item.comment and not item.extra and not (item.flag_bits & ~0x800)
                    and item.compress_type in (zipfile.ZIP_STORED, zipfile.ZIP_DEFLATED),
                    'ZIP has unsupported metadata, encryption or member type.')
            require(item.file_size <= 1_000_000, 'ZIP member exceeds the text size limit.')
            total += item.file_size
            require(total <= 16_000_000, 'ZIP decoded total exceeds the review limit.')
            require(item.header_offset == cursor and data[cursor:cursor + 4] == b'PK\x03\x04',
                    'ZIP has unreviewed local records or padding.')
            header = struct.unpack('<4s5H3I2H', data[cursor:cursor + 30])
            require(header[2] == item.flag_bits and header[3] == item.compress_type
                    and header[6:9] == (item.CRC, item.compress_size, item.file_size)
                    and header[10] == 0, 'ZIP local and central records differ.')
            cursor += 30 + header[9] + item.compress_size
            raw = archive.read(item)  # Validates CRC and local filename equality.
            require(b'\0' not in raw, 'ZIP must contain only UTF-8 source text; nested containers are forbidden.')
            try: decoded = raw.decode('utf-8')
            except UnicodeDecodeError: raise ValueError('ZIP contains non-text content.') from None
            require(Path(name).suffix.lower() not in ('.zip', '.gz', '.tar', '.pdf', '.png'),
                    'Nested containers are forbidden in source ZIPs.')
            text += ['Archive member: ' + name, decoded]
        require(cursor == archive.start_dir, 'ZIP contains hidden local data.')
        # Only canonical central records may precede the end marker.
        for item in archive.infolist():
            require(data[cursor:cursor + 4] == b'PK\x01\x02', 'ZIP has unexpected central data.')
            name_size, extra_size, comment_size = struct.unpack('<3H', data[cursor + 28:cursor + 34])
            cursor += 46 + name_size + extra_size + comment_size
        require(cursor == len(data) - 22, 'ZIP contains hidden central data.')
    return '\n'.join(text)


def inspect_media(data, suffix):
    """Reject opaque/active containers and expose PDF metadata and decoded streams."""
    if suffix == '.zip':
        return inspect_source_zip(data)
    if suffix == '.png':
        from PIL import Image
        require(data.startswith(b'\x89PNG\r\n\x1a\n'), 'Invalid PNG header.')
        offset = 8
        ended = False
        while offset < len(data):
            require(offset + 12 <= len(data), 'Truncated PNG chunk.')
            size = struct.unpack('>I', data[offset:offset + 4])[0]
            kind = data[offset + 4:offset + 8]
            require(kind in {b'IHDR', b'IDAT', b'IEND', b'PLTE', b'tRNS', b'sRGB', b'gAMA', b'cHRM', b'pHYs'},
                    'PNG contains unreviewed metadata or an unsupported chunk.')
            offset += size + 12
            require(offset <= len(data), 'Truncated PNG data.')
            if kind == b'IEND':
                ended = True
                break
        require(ended and offset == len(data), 'PNG contains missing end marker or trailing data.')
        with Image.open(io.BytesIO(data)) as image:
            require(image.width * image.height <= 20_000_000, 'PNG dimensions exceed the review limit.')
            image.verify()
        return 'Validated PNG; no text, EXIF, or custom metadata chunks.\n'
    from pypdf import PdfReader
    from pypdf.generic import IndirectObject, StreamObject
    require(data.startswith(b'%PDF-') and data.rstrip().endswith(b'%%EOF'), 'Invalid PDF container.')
    reader = PdfReader(io.BytesIO(data), strict=True)
    require(not reader.is_encrypted and len(reader.pages) <= 50, 'Encrypted or oversized PDF is not publishable.')
    text = [str(reader.metadata)]
    objects = {(number, generation) for generation, entries in reader.xref.items()
               for number in entries if number}
    objects.update((number, 0) for number in reader.xref_objStm)
    forbidden = {'/JavaScript', '/JS', '/EmbeddedFiles', '/EmbeddedFile', '/Launch', '/RichMedia', '/XFA', '/AA'}
    for number, generation in sorted(objects):
        obj = reader.get_object(IndirectObject(number, generation, reader))
        representation = str(obj)
        require(not any(re.search(re.escape(key) + r'\b', representation) for key in forbidden),
                'PDF contains active content or embedded attachments.')
        text.append(representation)
        if isinstance(obj, StreamObject):
            decoded = obj.get_data()
            require(len(decoded) <= 100_000_000, 'PDF decoded stream exceeds the review limit.')
            text.append(decoded.decode('utf-8', errors='replace'))
    text.extend(page.extract_text() or '' for page in reader.pages)
    return '\n'.join(text)


def media_scan_inputs(temporary):
    extracted = temporary / 'extracted'
    extracted.mkdir()
    seen = set()
    def add(data, name):
        suffix = Path(name).suffix.lower()
        if suffix not in {'.png', '.pdf', '.zip'}:
            return
        digest = hashlib.sha512(data).hexdigest()
        if digest in seen:
            return
        seen.add(digest)
        try:
            content = inspect_media(data, suffix)
        except Exception:
            raise ValueError('Publication media validation failed at ' + name + '; no content displayed.') from None
        (extracted / (digest + '.txt')).write_text(content)
    for name in (ROOT / 'publication-files.txt').read_text().splitlines():
        add((ROOT / name).read_bytes(), name)
    for line in git('rev-list', '--objects', '--all').decode().splitlines():
        parts = line.split(' ', 1)
        if len(parts) == 2 and Path(parts[1]).suffix.lower() in {'.png', '.pdf', '.zip'}:
            add(git('cat-file', 'blob', parts[0]), parts[1])
    return extracted


def main():
    count = inventory()
    scanner = shutil.which(os.environ.get("GITLEAKS_BIN", "gitleaks"))
    require(scanner, "Gitleaks is required; set GITLEAKS_BIN to an existing executable.")
    version = subprocess.run([scanner, "version"], capture_output=True, text=True, check=True).stdout
    match = re.search(r"(\d+)\.(\d+)\.(\d+)", version)
    require(match and tuple(map(int, match.groups())) >= (8, 30, 1), "Gitleaks 8.30.1 or later is required.")
    with tempfile.TemporaryDirectory(prefix="skill-publication-") as folder:
        temporary = Path(folder)
        extracted = media_scan_inputs(temporary)
        # Gitleaks defaults ignore its own config filename. Scan an exact copy
        # under a neutral name so new secrets in policy entries/comments still fail.
        (extracted / "reviewed-scanner-policy.toml").write_bytes((ROOT / ".gitleaks.toml").read_bytes())
        scan(scanner, "dir", temporary)
        scan(scanner, "dir", temporary, extracted)
        if git("rev-list", "--all").strip():
            scan(scanner, "git", temporary)
    print(f"PASS: {count} reviewed files; staged bytes match; file and available Git history scans passed.")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, subprocess.CalledProcessError) as error:
        if isinstance(error, ValueError):
            print(str(error), file=sys.stderr)
        else:
            print("Publication check could not complete; publication blocked.", file=sys.stderr)
        sys.exit(1)
