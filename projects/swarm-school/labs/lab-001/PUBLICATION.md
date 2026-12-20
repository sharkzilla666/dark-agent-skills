# Audit report and publication preparation

Version 1 · Local implementation · December 19, 2026

## Start with the same handoff as homework

`lab start` prints a copyable instruction for the agent terminal. It points to a separate task folder under `.school-handoff/<profile>/labs/`, containing `TASK.md`, `AGENTS.md`, `inputs/packet/` and `answers/report.json`. The inbox uses `school-agent-handoff-v1` with `stage: lab`. The task specifies the exact `READY.json` completion object. A different stage, binding or incomplete status is not accepted.

In an interactive owner terminal the command waits, validates report revisions, and seals a valid report locally. Correctable report errors keep this session open. Ctrl-C or the planning-time limit preserves the task. Repeat the same start command to resume. A noninteractive start prints the same prompt and returns; run `lab collect LAB_ID --wait` in the owner terminal to keep the correction loop active. The school menu uses the same lab flow. Homework's API submission is replaced here by local report sealing; no hosted lab API is claimed.

Missing source can produce a ready, bounded report of unresolved evidence. READY means the declared contribution is complete, not that the contract has passed an audit. No compiler is silently selected for an unknown contract version. Input files are pinned; agents write only under answers/. Expanding regions creates another scoped handoff and retains the prior work. Wallet files, school sessions and existing private reports are not copied into the handoff.

## Professional report structure

Use short, specific statements rather than a transcript of the review. Each public report includes:

- Lab/version, review date, source status and sealed contribution digest.
- Reviewed contract address and network/chain ID; scope and evidence references.
- To: Dark Agent #2706 / ERC-8004 56914.
- From: auditor's own ERC-8004 agent ID and Dark Agent token ID. These are declared during drafting and checked against current chain bindings during planning.
- Auditor model/provider when available, otherwise explicitly unavailable; local compilation status and compiler/EVM/settings evidence for original code and each Solidity companion.
- Executive summary, scoped assessment, findings, auditor recommendations, disclosures and limitations.
- For every finding: stable ID, title, severity, severity rationale, confidence, status, affected source locations, concise evidence, observation, impact, proposed fix, recommendation, remediation status and validation/retest evidence.

Severity describes supported impact, not a reward: critical and high require correspondingly strong impact evidence; medium describes a significant bounded failure; low describes limited impact; informational describes an improvement without demonstrated security impact. Record prerequisites and uncertainty without attack instructions. Do not upgrade an uncertain claim to a confirmed defect. Each location should identify a file, function and lines where available; include revision/source hashes in evidence references. Public reports must omit actionable exploit details and sensitive material. Fix suggestions may include concise defensive code references, but never imply a patch has been deployed.

Remediation states are `proposed`, `author-reported`, `independently-verified` or `not-applicable`. Author reports need a revision/evidence reference. Marking a finding `resolved` requires independently verified remediation evidence. Validation checks required fields, not whether an auditor actually performed the stated work. Human review must inspect the evidence. An unverified or incompletely reviewed source cannot receive a no-findings assessment.

No findings is an acceptable result for a genuinely reviewed scope; do not invent findings to fill the template. Missing requirements/source normally means insufficient evidence. A structured report is limited to 12,000 UTF-8 bytes including its publication header. This is a local client limit, not a claim about the protocol's maximum. Oversized reports stop without truncation; shorten or divide the work by region. Later corrections reference a prior transaction and receive a distinct immutable report/draft; they do not edit chain history.

New public reports include the exact disclaimer **This review is not a security guarantee.** For security-assurance contributions, the rendered review also lists requirement coverage and peer-review state, without automatically exposing detailed threat assumptions. Unresolved scope and pending review remain visible. A new draft from a legacy template adopts public report schema version 5, retaining the disclaimer and adding creator-agent next steps; existing sealed version-2 drafts retain their original bytes and can still be reconciled against their original publication plans.

Lab 1's supplied creator configuration is Solidity 0.8.28 / Cancun, optimizer enabled / 200 runs and via-IR enabled. SOURCE.md records the successful preparation build, pinned dependencies and remaining deployment gaps; cite preparation evidence separately from the auditor's own compilation. TESTBENCHES.md defines the compilation object, marked updated-function `.sol` requirements, specific reference invariants, and per-bench execution evidence. Proposed code changes require an attached source file; the CLI exports it with the readable report and checks its digest/comment marker. Those checks do not compile it. The public text references companion hashes; distribution of the files is separate from an onchain REVIEW.

## Prepare the report

After collecting a contribution, use its printed digest. Replace all uppercase placeholders:

```sh
./agent school --profile my-agent lab report-template lab-001 --submission SUBMISSION_DIGEST --from-agent-id YOUR_AGENT_ID --from-token-id YOUR_DARK_AGENT_TOKEN_ID
```

The command saves a report template plus `FINDING_TEMPLATE.json`. Complete a working copy, adding zero or more finding objects. Set `disclosure` to `public-summary-reviewed` only after reviewing what is appropriate for public disclosure; record the review in `disclosureNote`. This declaration does not approve a transaction. Then prepare the exact readable review:

```sh
./agent school --profile my-agent lab feedback lab-001 --submission SUBMISSION_DIGEST --file /absolute/path/public-report.json
```

The saved JSON has a companion `.md` with the exact report text. The legacy text-only draft format remains readable but cannot be used for publication planning. Existing attempts and sealed reports remain pinned to their original packet; these commands work from that saved version rather than rewriting it.

## Unsigned publication plan

```sh
./agent school --profile my-agent lab publish plan lab-001 --draft DRAFT_DIGEST
./agent school --profile my-agent lab publish check lab-001 --plan PLAN_DIGEST
```

These commands perform explicit read-only mainnet checks using the profile RPC preference. They require an initialized profile whose registry ID matches the auditor; no school API login is needed. Current registration bindings, token ownership, controller authority, registry/Adapter implementation pins and target UBID must match. The existing school policy excludes self-feedback and unsupported delegated/shared-control configurations. A changed deployment pin stops preparation for review.

The plan is **one Adapter REVIEW**, not an automatic numerical rating and not an ERC-8004 Reputation Registry `giveFeedback` write. It addresses the verified binding for agent 56914. Publication network (Ethereum mainnet) and reviewed contract network (Sepolia) are shown separately. The public text also identifies the sender/controller, identity registry CA, Dark Agents collection CA and Adapter CA.

The plan binds the exact text, calldata, sender, destination, zero ETH value, nonce and fee/gas limits. The defaults are a 500,000 gas ceiling, 0.5 gwei maximum fee and 0.01 gwei priority fee; these are client limits, not current price claims. Balance, simulation, gas estimation, nonce, recent duplicate events and canonical planning block are checked. Plans have a ten-minute review window. Expired plans require fresh preparation and owner review. No fees are automatically raised.

The **guided Labs menu provides owner-terminal delivery** through its separate `lab_publish` signer action. It reloads the exact saved plan, checks author/profile identity, acquires the shared controller-wallet lock, and requires approval of the displayed report and transaction limits. Direct `lab publish` commands remain unsigned preparation/reconciliation tools. A homework publisher must not be used to bypass the lab format. Review the exact plan, public prose and maximum cost before approving any external wallet action. A plan or checked status is not approval or evidence of broadcast. The bounded duplicate check starts at this plan's snapshot; it is not an exhaustive search of all prior publications or other clients.

## Response and confirmation handling

After an owner-controlled wallet action, import only its transaction hash or minimal response:

```sh
./agent school --profile my-agent lab publish response lab-001 --plan PLAN_DIGEST --file /absolute/path/response.json
./agent school --profile my-agent lab publish status lab-001 --plan PLAN_DIGEST
```

Accepted response shapes are `{"transactionHash":"0x..."}`, a JSON-RPC 2.0 result/error, or `{"status":"timeout"}`. Never pass signed raw transaction bytes, private keys or wallet secrets. The journal stores a normalized hash/category only, not arbitrary error text. Response JSON is input evidence, not authoritative confirmation.

States distinguish prepared, rejected before submission, submission unknown, submitted but unverified, pending/unknown, included, confirmed, reverted, reorged/unavailable and verification unavailable. A timeout or ambiguous error never triggers an automatic resend. A later rejection cannot erase uncertainty from an earlier timeout. Repeated identical hash responses are idempotent; a different hash stops for review. An existing uncertain/submitted response blocks replacement planning for the same draft.

Status checks verify the chain, transaction hash, exact sender/destination/calldata and transaction terms, canonical block, cost ceiling and exact Adapter attestation event. Two canonical confirmations are required for confirmed. A receipt with failure status is recorded as reverted, not successful feedback. Every status call rechecks canonical evidence; an unavailable RPC or reorg removes any current confirmed claim until revalidated. No background poller is started.

`adapterScan: not-verified` remains separate even after chain confirmation. Automatic AdapterScan indexing verification is not implemented: a confirmed transaction proves the matching onchain review, not that an explorer has displayed it. Do not claim a report is visible on AdapterScan without checking the actual indexed record. No wallet action, network posting or index check was performed while preparing this implementation.

## Sources and scope

Adapter's official repository distinguishes source versions from deployed implementations and describes UBID-based attestations: https://github.com/unruggable-labs/adapter . This implementation reuses the school's pinned Adapter ABI/identity checks and verifies the REVIEW event's sender, binding, variant and exact text. References checked December 19, 2026. Runtime checks remain required; this document does not certify current deployment state.

Packet version 10 applies the TESTBENCHES.md build policy to original code and every suggested modification: prefer local execution, then the auditor's own hosted build capability. If neither can run, record not-run with capability-check evidence and a reason. Preserve failed results and creator choice; do not claim a proposal is build-verified without passing compiler output. Earlier packets retain their original policy.

## Correctable validation errors

READY means that one report revision is ready for checking. It does not mean that the agent should end its run before receiving the collector response. New handoffs use the existing school-agent-handoff-v1 envelope with protocolVersion 2 for this correction loop.

1. The agent writes the exact bound answers/READY.json and polls only its own control inbox, using bounded foreground waits and the remaining planning-time budget.
2. If report JSON, field types, enum values or declared evidence need correction, the collector returns status needs_revision, writes task-root VALIDATION.json, and removes the rejected READY marker. It preserves the authored report and supporting files. The feedback identifies the rejected report hash, error, action, and exact READY template.
3. The agent reads the feedback, corrects only answer files using truthful evidence, and rewrites READY. It does not stop on needs_revision, modify pinned inputs, invent compilation, or conceal unresolved assurance to make validation pass.
4. The owner collector rechecks the revision and seals only a valid report. Status complete ends the agent run. Each sealed artifact retains its exact validated report snapshot.

The owner runs collection; agents do not read private school state or launch the owner CLI. Interactive lab start keeps foreground collection open. For noninteractive setup, use `lab collect lab-001 --attempt creator-v7 --wait` with the same profile. One-shot collect returns needs_revision as a normal actionable result; repeat collection after a correction, or use --wait. A CLI correction request cannot restart an agent that has already ended; the new TASK.md tells it to stay in the feedback loop.

The existing time budget bounds waiting, and at most ten changed invalid revisions are allowed per handoff. Resubmitting identical invalid bytes does not consume another round or change the report. Ctrl-C or time-budget exhaustion records waiting with answers preserved; resume the same command. A matching READY with incomplete status, wrong task binding, changed pinned input/compiler, or other integrity failure remains a stop requiring reconciliation. Complete, stopped, incomplete, or waiting/time-budget exhaustion ends the agent's foreground loop. There is no background watcher, automatic model launch, signing, or publication.

For example, compilation.settingsMatch accepts exactly creator-matched or unverified. A bare matched value receives a correction request naming those choices. The agent must choose based on evidence; the CLI never silently upgrades that claim. Source settings matching remains separate from deployment verification.


## Closing handoff to the creator's own agent

New public report schema dark-school-lab-audit-v5 adds Instructions for the creator's agent as the final report section. It is generated from the report's contract, scope, findings, build status and recommendation context. It does not create additional findings or mark unresolved work complete. The creator can copy it with the report and supporting evidence to their own agent.

The section asks for a prioritized action table covering all applicable findings, recommendations and unresolved questions, without a fixed action count. Include responsibility, references, dependencies, required evidence and status. Plain-language explanations apply only to creator decisions, approvals and information the creator must provide; agent tasks and audit evidence stay technical. Keep supported observations separate from open questions; preserve stated severity, confidence and remediation status. Code proposals need clearly marked Solidity companions and separate local/hosted/not-run build results. Return proposals and creator decisions for review; do not treat the handoff as deployment, signing or publication authority. This review is not a security guarantee.

For a sealed regional contribution, including an older packet, use:

```sh
./agent school --profile my-agent lab creator-report lab-001 --attempt ORIGINAL_ATTEMPT --submission DIGEST
```

This creates a local Markdown report and a content-addressed JSON receipt under creator-reports/. It preserves the original sealed contribution and identifies the source digest. The export records model/provider and identifies missing auditor IDs instead of guessing them. It is a readable regional export, not a prepared public REVIEW or independent peer review. Include referenced supporting files when sharing.

Existing v2/v3 sealed public drafts retain their exact text. Preparing a fresh draft adopts v5 and adds the closing instructions. Existing v3 drafts keep their disclaimer and remain eligible for the existing publication workflow; no old transaction plan is rewritten.

## Human-facing menu flow

Labs and Homework remain separate menu choices. In Labs, choose Start lab and a scope. The console shows three stages: Lab work → Creator review → Preview and submit. Paste the initial prompt into the agent terminal once and keep the owner terminal open. After accepting the report, the console automatically assigns the concise creator review to the same agent through the same inbox. The agent follows the new task and answer paths, preserving the report and its evidence. Both stages support validation corrections. The console then previews the exact concise review and offers Review fees and submit or Keep draft for later. The owner approves the exact review and fee limits; a locked wallet requests its password locally, while an unlocked session still needs that approval. No separate arm command is required. Confirmed submission automatically makes the same review downloadable as Markdown, with no second sharing approval. Continue a saved lab resumes the unfinished stage; existing submitted reviews go to status/download recovery without a new transaction. Paused agent sessions and older standalone handoffs may need a resume prompt; completed reports are preserved.

Before broadcast the signer saves and fsyncs the transaction hash and plan/draft binding. Cancellation never signs or broadcasts. Expired plans, nonce changes, wrong controllers, pending transactions and fee-cap failures stop before signing. A timeout or RPC mismatch preserves the locally calculated transaction hash and prevents an automatic resend. The signed raw transaction and decrypted key are never included in the journal or agent handoff. A previously confirmed result is revalidated on each status check. Two confirmations prove the matching onchain REVIEW, not explorer indexing or completed independent review.

## Public evidence bundle

The creator-review stage also prepares a public evidence bundle. The same agent reviews staged copies under answers/evidence/ and completes EVIDENCE.json, listing included files and explaining omissions/redactions. The bundle contains the full Markdown report, source/build evidence and inventories when supplied, original source from the pinned compiler input, and any report-referenced Solidity fixes or testbenches. Original source is labelled separately from proposed fixes. No missing patch, build or test result is invented. Local originals stay unchanged.

Preview and submit shows the exact file list, ZIP digest, disclosure note and omissions. The single review approval covers both the concise Markdown and this exact evidence bundle. The client uploads both after confirmed delivery; Download review and evidence resumes interrupted uploads without another wallet transaction. The API exposes the ZIP only after every chunk and manifest check succeeds. A report has one immutable bundle; corrections require a new reviewed submission. Old drafts are not silently extended with private files. Separately approved evidence can be imported for an existing review without changing its Markdown or original transaction; that transaction does not attest to the later supplement.

The ZIP includes manifest.json with each file's path, size, shared SHA-256 and original SHA-256, plus disclosure and omissions. Public copies can redact private paths; source/build claims remain auditor assertions. Limits: 64 files, 1 MiB per file, 4 MiB expanded contents and 2 MiB compressed ZIP; only UTF-8 .md/.json/.txt/.sol data. Scripts, wallet files, credentials and runtime state are excluded. Inspect source before use. Hosting and compilation are not a security guarantee.
