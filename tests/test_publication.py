"""Exercise publication failures with synthetic data in isolated repositories."""
import os
import json
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import tempfile
import unittest
import io
import zipfile
import re

ROOT = Path(__file__).resolve().parents[1]


class RelocatedConstantTests(unittest.TestCase):
    current = 'projects/swarm-school/scripts/publication.py'
    historical = 'skills/dark-intern-school-access/scripts/publication.py'

    def scan(self, name, content):
        scanner = shutil.which(os.environ.get('GITLEAKS_BIN', 'gitleaks'))
        self.assertIsNotNone(scanner, 'Gitleaks is required for publication tests.')
        with tempfile.TemporaryDirectory(prefix='constant-path-test-') as folder:
            target = Path(folder) / name
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(content)
            report = Path(folder) / 'result.json'
            result = subprocess.run([
                scanner, 'dir', folder, '--config', str(ROOT / '.gitleaks.toml'),
                '--redact=100', '--no-banner', '--no-color', '--ignore-gitleaks-allow',
                '--report-format', 'json', '--report-path', str(report),
            ], capture_output=True)
            self.assertIn(result.returncode, (0, 1), 'Scanner failed to run.')
            findings = json.loads(report.read_text()) if report.exists() else []
            return result.returncode, {item['RuleID'] for item in findings}

    def test_reviewed_values_pass_current_and_historical_exact_paths(self):
        content = (ROOT / self.current).read_text()
        for path in (self.current, self.historical):
            with self.subTest(path=path):
                self.assertEqual(self.scan(path, content), (0, set()))

    def test_reviewed_values_fail_elsewhere(self):
        content = (ROOT / self.current).read_text()
        for path in ('projects/other/scripts/publication.py',
                     'projects/swarm-school/scripts/publication_copy.py'):
            with self.subTest(path=path):
                code, rules = self.scan(path, content)
                self.assertEqual(code, 1)
                self.assertIn('wallet-key-or-unreviewed-256bit-value', rules)

    def test_unknown_value_fails_even_at_reviewed_paths(self):
        content = 'unreviewed = ' + repr(secrets.token_hex(32))
        for path in (self.current, self.historical):
            with self.subTest(path=path):
                code, rules = self.scan(path, content)
                self.assertEqual(code, 1)
                self.assertIn('wallet-key-or-unreviewed-256bit-value', rules)

    def test_credential_detection_still_applies_at_reviewed_path(self):
        # Build synthetic credentials at runtime; never put a real secret in a fixture.
        endpoint = 'https://' + 'test:synthetic-password' + '@example.invalid/'
        code, rules = self.scan(self.current, 'endpoint = ' + repr(endpoint))
        self.assertEqual(code, 1)
        self.assertIn('authenticated-url', rules)


class LabHashApprovalTests(unittest.TestCase):
    scan = RelocatedConstantTests.scan

    def approved_paths(self):
        return re.findall(r'description = "Reviewed Lab 1 public hashes: (projects/[^\"]+)"',
                          (ROOT / '.gitleaks.toml').read_text())

    def test_exact_approved_lab_files_pass(self):
        paths = self.approved_paths()
        self.assertEqual(len(paths), 6)
        for path in paths:
            with self.subTest(path=path):
                self.assertEqual(self.scan(path, (ROOT / path).read_text()), (0, set()))

    def test_unknown_values_still_fail_at_each_approved_lab_path(self):
        for path in self.approved_paths():
            with self.subTest(path=path):
                code, rules = self.scan(path, 'unreviewed = ' + repr(secrets.token_hex(32)))
                self.assertEqual(code, 1)
                self.assertIn('wallet-key-or-unreviewed-256bit-value', rules)

    def test_approved_lab_values_fail_at_unapproved_paths(self):
        content = (ROOT / 'projects/swarm-school/labs/lab-001/compile.cjs').read_text()
        for path in ('projects/swarm-school/labs/lab-002/compile.cjs',
                     'projects/swarm-school/labs/lab-001/unreviewed.json'):
            code, rules = self.scan(path, content)
            self.assertEqual(code, 1)
            self.assertIn('wallet-key-or-unreviewed-256bit-value', rules)

    def test_generic_credentials_still_fail_at_provenance_path(self):
        value = secrets.token_urlsafe(32)
        code, rules = self.scan('projects/swarm-school/labs/lab-001/source-provenance.json',
                                'api_key = ' + repr(value))
        self.assertEqual(code, 1)
        self.assertIn('generic-api-key', rules)

    def test_credentials_still_fail_at_approved_lab_path(self):
        endpoint = 'https://' + 'test:synthetic-password' + '@example.invalid/'
        code, rules = self.scan(self.approved_paths()[0], repr(endpoint))
        self.assertEqual(code, 1)
        self.assertIn('authenticated-url', rules)


class PublicationTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="publication-test-")
        self.addCleanup(self.temp.cleanup)
        self.repo = Path(self.temp.name)
        self.env = {**os.environ, "PYTHONDONTWRITEBYTECODE": "1"}
        names = ['scripts/check-publication.py', '.gitleaks.toml', 'README.md']
        for name in names:
            target = self.repo / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(ROOT / name, target)
        (self.repo / 'publication-files.txt').write_text('\n'.join(names + ['publication-files.txt']) + '\n')
        self.git("init", "-q")
        self.git("config", "user.name", "Publication test")
        self.git("config", "user.email", "test@example.invalid")
        self.git("config", "core.hooksPath", str(self.repo / "no-hooks"))
        self.git("add", ".")

    def git(self, *args):
        subprocess.run(["git", "-C", str(self.repo), *args], check=True, capture_output=True, env=self.env)

    def check(self):
        return subprocess.run([sys.executable, str(self.repo / "scripts/check-publication.py")],
                              capture_output=True, text=True, env=self.env)

    def add_sample(self, content):
        (self.repo / "sample.md").write_text(content)
        with (self.repo / "publication-files.txt").open("a") as stream:
            stream.write("sample.md\n")
        self.git("add", ".")

    def add_source_zip(self, members, *, trailer=b''):
        data = io.BytesIO()
        with zipfile.ZipFile(data, 'w', compression=zipfile.ZIP_DEFLATED) as archive:
            for name, content in members:
                archive.writestr(name, content)
        (self.repo / 'source.zip').write_bytes(data.getvalue() + trailer)
        with (self.repo / 'publication-files.txt').open('a') as stream:
            stream.write('source.zip\n')
        self.git('add', '.')

    def test_source_archive_is_decoded_and_scanned(self):
        self.add_source_zip([('src/Fixture.sol', '// Synthetic source only\n')])
        result = self.check()
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_secret_inside_source_archive_blocks_without_printing_value(self):
        value = secrets.token_hex(32)
        self.add_source_zip([('src/Fixture.sol', '// ' + value)])
        result = self.check()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('wallet-key-or-unreviewed-256bit-value', result.stderr)
        self.assertNotIn(value, result.stdout + result.stderr)

    def test_removed_archive_secret_is_scanned_in_history(self):
        value = secrets.token_hex(32)
        self.add_source_zip([('src/Fixture.sol', '// ' + value)])
        self.git('-c', 'commit.gpgsign=false', 'commit', '-qm', 'Synthetic archive')
        (self.repo / 'source.zip').unlink()
        inventory = self.repo / 'publication-files.txt'
        inventory.write_text(inventory.read_text().replace('source.zip\n', ''))
        self.git('add', '-A')
        result = self.check()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('wallet-key-or-unreviewed-256bit-value', result.stderr)
        self.assertNotIn(value, result.stdout + result.stderr)

    def test_archive_private_paths_and_trailing_data_block(self):
        self.add_source_zip([('.env', 'synthetic only')])
        self.assertIn('media validation failed', self.check().stderr)
        data = io.BytesIO()
        with zipfile.ZipFile(data, 'w') as archive:
            archive.writestr('src/Fixture.sol', '// fixture')
        (self.repo / 'source.zip').write_bytes(data.getvalue() + b'hidden')
        self.git('add', '.')
        self.assertIn('media validation failed', self.check().stderr)

    def test_archive_binary_member_blocks(self):
        self.add_source_zip([('nested.zip', b'PK\0fixture')])
        self.assertIn('media validation failed', self.check().stderr)

    def test_clean_package_passes(self):
        result = self.check()
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_unlisted_private_file_blocks(self):
        (self.repo / ".env").write_text("synthetic fixture only\n")
        self.assertNotEqual(self.check().returncode, 0)

    def test_school_runtime_cannot_be_added_to_publish_inventory(self):
        original=(self.repo/'publication-files.txt').read_text()
        for directory in ('.school', '.school-handoff'):
            with self.subTest(directory=directory):
                path=self.repo/directory/'synthetic.json';path.parent.mkdir(exist_ok=True)
                path.write_text('{}')
                with (self.repo/'publication-files.txt').open('a') as stream:
                    stream.write(directory+'/synthetic.json\n')
                self.git('add','.')
                self.assertIn('unsafe path', self.check().stderr)
                path.unlink()
                (self.repo/'publication-files.txt').write_text(original)
                self.git('add','-A')

    def test_staged_bytes_must_match(self):
        self.add_sample("Reviewed text\n")
        (self.repo / "sample.md").write_text("Different text\n")
        self.assertIn("Staged bytes differ", self.check().stderr)

    def test_symlink_blocks(self):
        self.add_sample("Reviewed text\n")
        (self.repo / "sample.md").unlink()
        (self.repo / "sample.md").symlink_to(self.repo / "README.md")
        self.assertIn("Symlinks are forbidden", self.check().stderr)

    def test_wallet_key_blocks_without_printing_value(self):
        value = secrets.token_hex(32)
        self.add_sample("Synthetic fixture: " + value + "\n")
        result = self.check()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("wallet-key-or-unreviewed-256bit-value", result.stderr)
        self.assertNotIn(value, result.stdout + result.stderr)

    def test_removed_secret_in_history_still_blocks(self):
        value = secrets.token_hex(32)
        self.add_sample("Synthetic fixture: " + value + "\n")
        self.git("-c", "commit.gpgsign=false", "commit", "-qm", "Synthetic history fixture")
        (self.repo / "sample.md").write_text("Removed synthetic value\n")
        self.git("add", ".")
        self.git("-c", "commit.gpgsign=false", "commit", "-qm", "Remove fixture value")
        result = self.check()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("git secret scan failed", result.stderr)
        self.assertNotIn(value, result.stdout + result.stderr)

    def test_api_key_blocks_without_printing_value(self):
        value = secrets.token_urlsafe(30)
        self.add_sample('OPENSEA_API_KEY = "' + value + '"\n')
        result = self.check()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("secret scan failed", result.stderr)
        self.assertNotIn(value, result.stdout + result.stderr)

    def test_missing_scanner_blocks(self):
        self.env["GITLEAKS_BIN"] = str(self.repo / "unavailable-scanner")
        self.assertIn("Gitleaks is required", self.check().stderr)

    def add_media(self, name):
        with (self.repo / 'publication-files.txt').open('a') as stream:
            stream.write(name + '\n')
        self.git('add', '.')

    def test_clean_png_and_pdf_pass(self):
        from PIL import Image
        from pypdf import PdfWriter
        Image.new('RGB', (32, 32), 'white').save(self.repo / 'figure.png')
        writer = PdfWriter()
        writer.add_blank_page(width=100, height=100)
        writer.write(self.repo / 'paper.pdf')
        self.add_media('figure.png')
        self.add_media('paper.pdf')
        result = self.check()
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_png_hidden_metadata_blocks(self):
        from PIL import Image, PngImagePlugin
        info = PngImagePlugin.PngInfo()
        info.add_text('private', secrets.token_urlsafe(30))
        Image.new('RGB', (32, 32)).save(self.repo / 'figure.png', pnginfo=info)
        self.add_media('figure.png')
        self.assertIn('media validation failed', self.check().stderr)

    def test_pdf_metadata_secret_blocks(self):
        from pypdf import PdfWriter
        value = secrets.token_urlsafe(30)
        writer = PdfWriter()
        writer.add_blank_page(width=100, height=100)
        writer.add_metadata({'/Subject': 'OPENSEA_API_KEY = "' + value + '"'})
        writer.write(self.repo / 'paper.pdf')
        self.add_media('paper.pdf')
        result = self.check()
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('secret scan failed', result.stderr)
        self.assertNotIn(value, result.stdout + result.stderr)

    def test_removed_pdf_attachment_in_history_blocks(self):
        from pypdf import PdfWriter
        writer = PdfWriter()
        writer.add_blank_page(width=100, height=100)
        writer.add_attachment('private.txt', b'Synthetic attachment')
        writer.write(self.repo / 'paper.pdf')
        self.add_media('paper.pdf')
        self.git('-c', 'commit.gpgsign=false', 'commit', '-qm', 'Synthetic attachment fixture')
        writer = PdfWriter()
        writer.add_blank_page(width=100, height=100)
        writer.write(self.repo / 'paper.pdf')
        self.git('add', '.')
        self.assertIn('media validation failed', self.check().stderr)


if __name__ == "__main__":
    unittest.main()
