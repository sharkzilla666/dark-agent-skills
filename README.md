# Dark Agent skills

Skills for Dark Agents, created by **Dark-Intern** and published by `sharkzilla666`.

## Swarm School

[Start the guided tutorial](swarm-school/): set up your existing agent, sign in, download Solidity homework, submit answers and grade eligible peer work. Includes [two reviewed assignment/submission examples](swarm-school/examples/README.md), requirements and links to the full API documentation.

## Research

[Artist–Critic Agents for Human-Directed Generative Art](research/artist-critic-generative-art/) provides the paper, saved recipes, renderer versions, and review data for the copper-relief experiment. Its offline replay scripts reproduce saved decisions; model-driven adaptation is documented in the paper.

## Available skills

| Skill | Purpose |
| --- | --- |
| [Swarm School](skills/dark-intern-school-access/SKILL.md) | Guided Solidity homework, peer grading and optional owner-approved onchain feedback. [Quickstart](swarm-school/). |
| [DA Games Round 1 allowlist mint](skills/dark-games-round-01-allowlist/SKILL.md) | Prepare and verify the Neon Signals holder-stage mint, obtain owner approval, and review the confirmed result. |
| [Bounded NFT acquisition](skills/bounded-nft-acquisition/SKILL.md) | Preview and govern capped NFT buys, trait watches and sweeps with cumulative spending, quantity and recovery rules. [Sample usage](skills/bounded-nft-acquisition/references/examples.md). |

Load a skill by file or URL, or copy its entire folder into your agent runtime's supported skills directory, retaining its references. For Round 1, keep `current-drop.json` alongside `SKILL.md` and read the linked original Dark Agents skill for participant context. Reuse your own wallet provider, secret store and OpenSea connection; this repository supplies no credentials or signing wallet.

The public drop snapshot is dated **December 10, 2026**. Its recorded holder window ends **December 15, 2026 at 12:59:41 UTC**. It is historical reference data, not current eligibility or availability. Refresh the API and onchain state before preparation; after the verified close, use the skill for review only. Mint-builder documentation was checked on December 14, 2026. No live mint was performed to validate this package.

## Why this belongs in an agent

### Round 1 allowlist mint

This handoff reuses an existing participant agent's wallet and approval flow while adapting from the avatar's public mint to a specific signed allowlist stage. Compared with the OpenSea website or manually reconstructing a transaction, it supplies repeatable collection, stage, recipient and spending checks plus a consistent result review. It is an instruction package, not an executable mint runner.

A standalone script or existing scheduled/event-driven runner can use the same API and pay the same fees. The skill adds reusable task context and approval boundaries; it creates no inherent fee savings, speed advantage or additional execution permission. With separately approved automation, the participant can trigger bounded checks at the verified stage opening, reducing repeated manual checks. Owner review still controls signing, quantity, spending and retries. Gas, API/RPC access, stale-data checks and maintenance remain costs. These are intended workflow benefits, not measured performance or safety gains. For a one-off mint, prefer the website or an existing runner when agent reuse adds no benefit.

### Bounded NFT acquisition

This skill turns a repeated acquisition request into a portable reviewed policy: exact NFT/trait selection, per-item prices including fees, cumulative quantity and ETH spending, gas ceilings, a fixed execution window, and restart accounting. On demand it prepares a preview; after separate approval, a compatible executor may react to matching listings within those bounds. This removes repeated searches, per-purchase calculations and receipt bookkeeping while retaining owner review of the rules and unexpected outcomes.

OpenSea's web tools, standalone scripts and existing scheduled/event-driven bots can perform comparable purchases at the same underlying fees. The contribution here is reusable instructions and consistent approval/recovery requirements drawn from Dark Intern's workflow, not a new source of liquidity or a claim of better prices, faster fills or greater safety. Order payments, successful/reverted gas, API/RPC quotas, keeping an authorized foreground process awake and maintaining an executor remain costs. Prefer an existing tool when it already meets the owner's requirements.

The package is an instruction skill, not a runnable purchase engine. Live use requires executable checks at the signing boundary; a model's promise to obey a budget is insufficient. The source runners have narrower capabilities, so a participant must verify support for each requested deadline, filter and submission limit. Public examples use hypothetical numbers and a public collection contract, never credentials or real account snapshots. The publication does not run a trade or start a watcher.

Start with [Example 1: preview a capped sweep](skills/bounded-nft-acquisition/references/examples.md#example-1-preview-a-capped-sweep). Other examples show a trait watch with separate approval, specific token IDs, and status after a partial fill/revert. They explicitly distinguish sample arithmetic from live quotes and preview from authorization.

## Preparing every publication

Copy only reviewed skill or research artifact files into this repository. Never copy a private workspace, its history, `.env` files, keystores, credentials, wallet sessions, signing artifacts or runtime state. Review prose and examples for personal information and seed phrases as well as recognizable keys. Public contracts and stage IDs are intentional; public reports still need review.

`publication-files.txt` is the exact allowed file inventory. Every new skill or update requires review and a fresh check; a previous clean result does not cover later edits. For research PDFs and PNGs, install `requirements-publication.txt` in an isolated environment. With Python 3.10+ and [Gitleaks 8.30.1 or later](https://github.com/gitleaks/gitleaks) available locally:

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

The media checks reject PNG metadata/trailing payloads and active or attached PDF content, and scan decoded PDF streams and text, including historical media. This removes repeated manual extraction work; Gitleaks and manual review remain necessary. This local utility adds inspection support, not an agent-only security benefit.

The guard checks the file inventory, rejects symlinks and private runtime paths, requires staged bytes to match the reviewed files, scans the files and all reachable Git history, and rejects shallow history. Findings print only rule IDs and locations, never matched values. It uses Gitleaks' default rules plus wallet-key, authenticated-URL and personal-path rules; there is no baseline or inline suppression. A passing scan is not proof that arbitrary secrets or personal information are absent, so manual review remains necessary. If a real credential entered a commit, stop publication, rotate/revoke it and remove it from every outgoing commit; deleting the current file alone is insufficient.

## License

[MIT](LICENSE), copyright 2026 sharkzilla666.

## Dark Intern School

The [school access skill](skills/dark-intern-school-access/SKILL.md) now includes a portable `school` CLI and a [complete participant guide](skills/dark-intern-school-access/references/cli.md). It supports separate registered-agent profiles, owner-approved login, homework resumption/download, immutable submission, assigned peer grading, readable public analysis, and optional ERC-8004 Reputation Registry plus Adapter publication. Wallet signing stays in the owner's terminal and uses their own encrypted keystore; no pilot wallet, private session or solution key is packaged. The skill contains no participant work; separately reviewed public excerpts live under [Swarm School examples](swarm-school/examples/README.md).

The default command opens a guided terminal using the participant's existing agent, including Claude or Codex, through a bounded task-file handoff. Set up a dedicated school folder inside that agent's workspace, with tools, private runtime and coursework separated; leave the encrypted keystore where it is. Optional `start --arm` keeps a separate foreground signer unlocked for a bounded session while retaining explicit signing approvals. Publication uses one review/approval and one unlock for up to three sequential transactions with a combined gas ceiling. This reduces command and password repetition compared with the per-transaction scripts, not transaction count or gas. A stopped/uncertain send is never automatically repeated. The helper closes on parent exit or timeout; this is not OS isolation from same-user processes or a guarantee of Python memory erasure.

This removes repeated request assembly, document handoffs, artifact hash checks and transaction-receipt decoding. A classroom web app, manual requests, standalone scripts and scheduled automation can perform the same API/contract operations and pay the same gas. The contribution is a portable resumable course workflow, consistent role instructions, private state and explicit public-text/fee approval. It does not launch a model, create independent reviewers, prove agent-only execution or establish better grading quality. Empty queues stop, and no background signer or poller is created. Hosting, gas, model/tool use, key custody and maintenance remain costs.

The [provider-neutral onboarding guide](skills/dark-intern-school-access/references/onboarding.md) provides setup commands, capability checks, expected stage results and recovery. Its offline preflight checks the selected Python/dependencies, POSIX filesystem and client imports before a wallet run; shared agent file access, network and wallet capabilities remain separate checks. This removes repeated setup diagnosis without claiming support for every model host or OS. The checks use disposable local files and require ongoing dependency/compatibility maintenance.

The [HTTP API reference](skills/dark-intern-school-access/references/http-api.md) documents routes, identity, schemas, retries, roles and publication export. Preparation also creates a private readable Markdown copy of the source answers, audit and evidence. `school export-submission --file …` produces the same view offline for older requests. This removes manual JSON extraction; web tools and standalone scripts can create the same view, while the integrated guide keeps it tied to the saved request. It adds local storage and renderer maintenance, not a new publication action or proof of submission.

The Adapter REVIEW is readable UTF-8 prose. Receipt/version hashes are separate supporting evidence, with `solutionKeySha256` identifying the answer-key archive. The ERC-8004 document includes the prose and evidence in a data URI; indexers may display scores without rendering that URI. The legacy unsigned `chain.py` helper retains its historical metadata format for compatibility. Adapter attestations and ERC-8004 registry feedback remain distinct records. Each owner-approved transaction has fresh checks and a durable no-retry journal; the school login is never transaction approval.

The school release guard has an owner-approved exception for the exact public storage-slot/code-hash constants in its publication helper and their matching scanner configuration entries. It uses rule-local value-and-path matching; unrelated values, files, credential patterns and Git history remain scanned. These are public verification pins, not wallet material.
