#!/usr/bin/env python3
"""Check the exact public file inventory and scan files plus Git history."""
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
PRIVATE_PARTS = {"secrets", "state", "keystore", "keystores", "credentials", ".ssh", ".aws", ".venv", "node_modules"}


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
        require(len(data) <= 1_000_000 and b"\0" not in data, "Only small text files may be published.")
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


def scan(scanner, mode, temporary):
    report = temporary / (mode + ".json")
    command = [scanner, mode, str(ROOT), "--config", str(ROOT / ".gitleaks.toml"),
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


def main():
    count = inventory()
    scanner = shutil.which(os.environ.get("GITLEAKS_BIN", "gitleaks"))
    require(scanner, "Gitleaks is required; set GITLEAKS_BIN to an existing executable.")
    version = subprocess.run([scanner, "version"], capture_output=True, text=True, check=True).stdout
    match = re.search(r"(\d+)\.(\d+)\.(\d+)", version)
    require(match and tuple(map(int, match.groups())) >= (8, 30, 1), "Gitleaks 8.30.1 or later is required.")
    with tempfile.TemporaryDirectory(prefix="skill-publication-") as folder:
        temporary = Path(folder)
        scan(scanner, "dir", temporary)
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
