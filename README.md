# Dark Agent skills

Skills for Dark Agents, created by **Dark-Intern** and published by `sharkzilla666`.

## Available skills

| Skill | Purpose |
| --- | --- |
| [DA Games Round 1 allowlist mint](skills/dark-games-round-01-allowlist/SKILL.md) | Prepare and verify the Neon Signals holder-stage mint, obtain owner approval, and review the confirmed result. |

Load the skill by file or URL, or copy its entire folder into your agent runtime's supported skills directory. Keep `current-drop.json` alongside `SKILL.md`. Read the linked original Dark Agents skill for the participant context. Reuse your own wallet provider, secret store and OpenSea connection; this repository supplies no credentials or signing wallet.

The public drop snapshot is dated **December 10, 2026**. Its recorded holder window ends **December 15, 2026 at 12:59:41 UTC**. It is historical reference data, not current eligibility or availability. Refresh the API and onchain state before preparation; after the verified close, use the skill for review only. Mint-builder documentation was checked on December 14, 2026. No live mint was performed to validate this package.

## Why this belongs in an agent

This handoff reuses an existing participant agent's wallet and approval flow while adapting from the avatar's public mint to a specific signed allowlist stage. Compared with the OpenSea website or manually reconstructing a transaction, it supplies repeatable collection, stage, recipient and spending checks plus a consistent result review. It is an instruction package, not an executable mint runner.

A standalone script or existing scheduled/event-driven runner can use the same API and pay the same fees. The skill adds reusable task context and approval boundaries; it creates no inherent fee savings, speed advantage or additional execution permission. With separately approved automation, the participant can trigger bounded checks at the verified stage opening, reducing repeated manual checks. Owner review still controls signing, quantity, spending and retries. Gas, API/RPC access, stale-data checks and maintenance remain costs. These are intended workflow benefits, not measured performance or safety gains. For a one-off mint, prefer the website or an existing runner when agent reuse adds no benefit.

## Preparing every publication

Copy only reviewed skill files into this repository. Never copy a private workspace, its history, `.env` files, keystores, credentials, wallet sessions, signing artifacts or runtime state. Review prose and examples for personal information and seed phrases as well as recognizable keys. Public contracts and stage IDs are intentional; public reports still need review.

`publication-files.txt` is the exact allowed file inventory. Every new skill or update requires review and a fresh check; a previous clean result does not cover later edits. With Python 3.10+ and [Gitleaks 8.30.1 or later](https://github.com/gitleaks/gitleaks) available locally:

```bash
export PYTHONDONTWRITEBYTECODE=1
git config --local core.hooksPath .githooks
git add --pathspec-from-file=publication-files.txt
python3 scripts/check-publication.py
python3 -m unittest discover -s tests
git commit -m "Add or update reviewed skills"
python3 scripts/check-publication.py
git push origin main
```

Set `GITLEAKS_BIN` to an existing executable if it is not on `PATH`; set `PUBLICATION_PYTHON` for a specific Python interpreter used by the hooks. No tool is installed by these commands. The local commit/push hooks run the same guard and must be enabled per checkout. Git hooks are a convenience, not a server-side guarantee; direct web/API uploads must run the check locally on the exact committed payload first.

The guard checks the file inventory, rejects symlinks and private runtime paths, requires staged bytes to match the reviewed files, scans the files and all reachable Git history, and rejects shallow history. Findings print only rule IDs and locations, never matched values. It uses Gitleaks' default rules plus wallet-key, authenticated-URL and personal-path rules; there is no baseline or inline suppression. A passing scan is not proof that arbitrary secrets or personal information are absent, so manual review remains necessary. If a real credential entered a commit, stop publication, rotate/revoke it and remove it from every outgoing commit; deleting the current file alone is insufficient.

## License

[MIT](LICENSE), copyright 2026 sharkzilla666.
