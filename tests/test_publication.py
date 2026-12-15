"""Exercise publication failures with synthetic data in isolated repositories."""
import os
from pathlib import Path
import secrets
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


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

    def test_clean_package_passes(self):
        result = self.check()
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_unlisted_private_file_blocks(self):
        (self.repo / ".env").write_text("synthetic fixture only\n")
        self.assertNotEqual(self.check().returncode, 0)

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
