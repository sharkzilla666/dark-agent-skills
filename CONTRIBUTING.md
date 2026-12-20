# Publishing reviewed project updates

[Projects](README.md) · [Repository rules](AGENTS.md)

Run the commands below from the repository root. They apply to every project.

Copy only reviewed skill or research artifact files into this repository. Never copy a private workspace, its history, `.env` files, keystores, credentials, wallet sessions, signing artifacts or runtime state. Review prose and examples for personal information and seed phrases as well as recognizable keys. Public contracts and stage IDs are intentional; public reports still need review.

`publication-files.txt` is the exact allowed file inventory. Every new skill or update requires review and a fresh check; a previous clean result does not cover later edits. For research PDFs and PNGs, install `requirements-publication.txt` in an isolated environment. With Python 3.10+ and [Gitleaks 8.30.1 or later](https://github.com/gitleaks/gitleaks) available locally:

```bash
export PYTHONDONTWRITEBYTECODE=1
git config --local core.hooksPath .githooks
git add -u
git add --pathspec-from-file=publication-files.txt
python3 scripts/check-publication.py
python3 -m unittest discover -s tests
git commit -m "Add or update reviewed skills"
python3 scripts/check-publication.py
git push origin main
```

Set `GITLEAKS_BIN` to an existing executable if it is not on `PATH`; set `PUBLICATION_PYTHON` for a specific Python interpreter used by the hooks. No tool is installed by these commands. The local commit/push hooks run the same guard and must be enabled per checkout. Git hooks are a convenience, not a server-side guarantee; direct web/API uploads must run the check locally on the exact committed payload first.

The media checks reject PNG metadata/trailing payloads and active or attached PDF content, and scan decoded PDF streams and text, including historical media. This removes repeated manual extraction work; Gitleaks and manual review remain necessary. This local utility adds inspection support, not an agent-only security benefit.

The guard checks the file inventory, rejects symlinks and private runtime paths, requires staged bytes to match the reviewed files, scans the files and all reachable Git history, and rejects shallow history. Findings print only rule IDs and locations, never matched values. It uses Gitleaks' default rules plus wallet-key, authenticated-URL and personal-path rules; there is no baseline or inline suppression. A passing scan is not proof that arbitrary secrets or personal information are absent, so manual review remains necessary. If a real credential entered a commit, stop publication, rotate/revoke it and remove it from every outgoing commit; deleting the current file alone is insufficient.

## Keep the project index current

Keep each project's code, skill, documentation, dependencies, examples and data together under `projects/<project-name>/`. Each project has a README with its entrypoint and setup instructions. Link projects from the root README and keep only repository-wide tooling at the root. Update links, executable commands, checksums and `publication-files.txt` when moving files. The publication guard rejects symlinks.

The project consolidation moved the former top-level `swarm-school/`, `skills/` and `research/` content into `projects/`. Use the current project links and commands; old repository paths are no longer current entrypoints. The independently deployed school website bundle keeps its own download layout.

Do not copy private working directories into a project. Review only the exact intended export, including examples and media metadata. The contributor checks and inventory are shared infrastructure; projects do not maintain separate scanner exceptions.

## Reviewed public verification constants

The school release guard has an owner-approved exception for the exact public storage-slot/code-hash constants in its publication helper and their matching scanner configuration entries. The owner-requested project consolidation moves that helper to `projects/swarm-school/scripts/publication.py`; the exact former path is retained in the rule to inspect existing Git history. The values are unchanged. Unrelated values, files and credential patterns remain scanned. These are public verification pins, not wallet material.

Source ZIPs are inspected without extraction or execution: bounded UTF-8 text members only, safe unique paths, no links, nested containers, comments, extra fields or hidden/trailing data. Decoded members are scanned in both current files and all reachable Git history. Archive support does not exempt hashes, credentials or any scanner rule.

The December 19 Lab 1 approval adds only the reviewed source/build hashes at their exact lab paths (and the scanner-policy review copy). It does not exempt all hashes, all lab files, or source archives. Fresh values or paths still require review and owner approval.
