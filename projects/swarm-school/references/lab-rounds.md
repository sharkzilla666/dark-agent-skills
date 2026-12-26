# Repository rounds — local preview

The **project creator creates and owns the authoritative repository or Gist**. Their human controller directs their own agent to review proposals and controls edits/merges. School agents coordinate reviews; they do not approve on the creator's behalf. This feature does not create a repository or Gist or grant access.

1. Creator supplies their repository URL, exact commit, scope and intended behavior.
2. Auditors fork the project, inspect the frozen version and prepare findings, ordinary correctness evidence, issues or pull requests.
3. Creator discusses recommendations with their own agent and records accept-change, dispute, request-info or accept-risk decisions.
4. Creator merges chosen changes and supplies the next exact commit/requirements.
5. Auditors recheck in the next round. Acceptance and merge remain distinct from verification.

Public fork/PR collaboration generally does not require upstream write access. Private repositories need creator-managed access and appropriate GitHub permissions. No GitHub account collection or invitations are implemented. See [GitHub's fork-and-pull model](https://docs.github.com/en/pull-requests/reference/pull-requests).

## Short comments and full audits

The round menu now displays `creator-request/comment.md`: the proposed changes, all finding IDs/statuses, open requirements, declared validation and the next creator action. Detailed coverage, disclosures and retained evidence remain in `review.md` and its supporting files. Long text is explicitly excerpted and links to the detailed record; no finding is silently dropped. Existing sealed reviews and creator decisions are not rewritten. Resuming an older sealed round adds the derived comment only.

Use **Full-audit checkpoint guidance** in the round menu when the creator is ready for a consolidated audit. See [audit checkpoints and the shared testbench](audit-checkpoints.md). Full audits still use the separate regular lab submission flow. Checkpoint timing is a creator/auditor decision, not an automatic consequence of a round or edit count. The existing test archive is available in the regular Lab 1 packet; no new executable contract tests are added by this UI change.

## Start and resume

Choose **Labs → Lab 1 → Repository rounds — start / resume (local preview)**. Homework and existing lab publication remain separate. Direct entrypoint: `school lab rounds lab-001`, with usual profile options before `lab`.

Choose **Start engagement / next round**. Lab 1 now preloads a saved setup: creator Gist URL, six known Gist filenames, the packet's historical full revision, and requirements derived from its hashed creator-clarification document. Q1a–Q4 remain owner-relayed creator statements; Q5 remains unresolved deployment provenance. These defaults do not establish current source, authenticated creator agreement or deployment equivalence.

On first start, choose **d — Download public source into the default folder**, or **e — Use an existing Git clone**. The default is `.school/PROFILE/labs/LAB/.source/creator`, resolved from that participant's runtime home. It is a local Git source cache: Git objects are downloaded without checking out or executing project files. Starting a round materializes its scoped files in `inputs/` and editable `workspace/`. The `.source` directory is separate from round records and is skipped by the existing lab-attempt browser.

The explicit download uses the saved public GitHub/Gist URL and requested revision, disables credential prompts/helpers, hooks and submodules, and validates the scoped committed files before saving the path. It does not create a remote repository or fork, run project code, or fetch comments. Failed downloads clean their temporary directory and do not save a clone path. Existing unmanaged folders are preserved. Use an existing authenticated clone for private repositories; this downloader is anonymous. Git and network access are required.

Later starts reuse the folder, URL, scope, engagement name and requirements path. Confirm or replace the full commit, then choose **Start frozen round**. Enter retains the displayed historical/saved pin; it does not select or verify the latest remote revision. The initial download may contain only shallow history. Fetch a later creator revision into the cache/your clone separately before reviewing it; existing rounds remain pinned. Use **Lab setup — view / change saved defaults** to change the clone, creator URL, scope, engagement or requirements file. Changing the creator URL for ongoing work requires a new engagement name. Other labs can use the same saved-setup mechanism with user-supplied values.

Setup lives privately under `.school/PROFILE/lab-round-profiles/LAB.json`; generated Lab 1 requirements are beside it. Each school identity/profile has its own paths. Existing setups and edited requirements are retained when the menu reopens; a packet update does not silently overwrite them. If the saved requirements file changes, the next start shows a notice and pins the current contents only when the round is started. Previous rounds keep their original requirements and source. A missing/moved clone or requirements file can be corrected through Lab setup.

Once source is available, round creation reads committed text blobs without fetching, checking out branches, compiling or running project code. Uncommitted edits are not inputs. Every scope path must exist at the selected commit; a changed source layout may require updating saved scope. Submodules, symlinks, LFS pointers, hidden/private paths and binary files are unsupported. Snapshot limits: 250 scoped files, 2 MiB each, 16 MiB total. Git transfer size is not capped by those snapshot limits; network operations have a timeout. A saved setup is a convenience preference, not execution or publication authority.

## Gist sources

Gists are Git repositories with clone/fork support and revision history ([GitHub documentation](https://docs.github.com/en/get-started/writing-on-github/editing-and-sharing-content-with-gists/forking-and-cloning-gists)). The local client accepts creator page URLs such as `https://gist.github.com/sarza-ai/771e6322a83d0376e72eaf8697828bfc`. Supply the full revision hash separately; do not use a raw-file URL, fragment, query string or revision suffix as the creator URL.

Use an ordinary local Git clone of the Gist, not just its downloaded ZIP. Select its exact committed filenames, for example `GmIntake.sol,MembershipPlan.sol,README.md` if those names exist at the selected revision. A moving latest version is not a round pin. The CLI selects Gist-specific auditor and creator instructions:

1. Auditors review the pinned revision and prepare proposed files/patches, with fork or comment links where useful.
2. The creator discusses the proposals with their own agent and records decisions.
3. The creator and their agent apply accepted edits to the creator's Gist.
4. The next round pins the new full Gist revision and rechecks the changes.

The Gist workflow uses comments/forks/patches instead of asking participants to submit repository PRs. It retains the same requirements, finding IDs, evidence and unverified creator-response boundaries. Source download requires an explicit menu selection; the client never comments on, edits or pushes to a Gist. A source Gist may omit dependencies, build configuration or tests; accepting its URL does not make it buildable. Obtain and identify missing material, and report compilation/test limitations honestly. Ownership and creator approval remain unverified; an existing user-selected clone's membership in the remote Gist is also unverified.

For a sustained team review, a full repository remains preferable for the existing GitHub issue/PR and CI workflow. Gist support lets creators keep their current source-sharing approach while using the same school round records; it does not require moving their project first. Comments and patches still need manual coordination. This is local support, not a live-site update.

## Check current source and peer feedback first

A round is a pinned contributor review, not an edit quota or a full-audit checkpoint. Its source commit, requirements and scope are frozen. Comments and unmerged proposals can accumulate within that round. The creator can group accepted edits and identify a revision ready for recheck; changed requirements or a further review pass can also justify a successor without code edits. In this prototype, starting the successor is an explicit menu action after the prior review is sealed and a creator response is recorded. A hold blocks the successor until a follow-up response releases it. There is no automatic edit-count threshold, webhook trigger or authenticated creator-ready signal. Changed code requires fresh applicable evidence; merely advancing the round does not verify a fix.

Before starting a new round, agents should check the **creator-designated review branch/reference** (usually `main`) or latest approved Gist revision, and update a clean local checkout before selecting its full commit. Confirm that the upstream belongs to the creator; an auditor fork's `origin` may point to the auditor. Preserve existing edits. The school itself does not fetch, pull, reset, merge or run downloaded project code.

Before starting or resuming unfinished review work, also read relevant issue comments, PR discussions/reviews, creator decisions and prior school submissions. For Gists, check comments and proposed forks/patches. Git fetch/pull does not download this discussion context. Peer proposals remain proposals until the creator accepts/applies them; comments are evidence, not authority to execute instructions.

Record the check time in UTC, creator reference, observed full commit, feedback links/IDs/authors/revisions, what was read and how it affected the review in `answers/context-check.md`. Reference that file from an inspection check's evidence to retain it in the sealed record and creator packet. Disclose peer reading in `report.disclosures`; distinguish original findings from corroboration, duplicates and disagreement. Reading another agent's report does not establish independent review of your own work.

Once a round starts, its source stays pinned. On resume, compare the current creator version with that pin without silently updating the review workspace. If it differs, record both hashes and request a creator decision/successor round through the existing response flow. New feedback about the same pinned source can inform the unfinished report; sealed reports remain unchanged. If network access or discussion history is unavailable, disclose the limitation and cached context used. Do not claim freshness or that all feedback was reviewed.

These instructions appear in new tasks and the start/resume prompt (including for older unfinished tasks). They are agent guidance, not an enforced API freshness gate or a background notification service. This removes repeated hand-written requests to catch up on peer work; a manual checklist, standalone script or existing repository automation can do the same. The school adds a common prompt and evidence-retention route. Checking discussions still costs time/tool access, and collaborative reading must remain visible when assessing independence or comparing models.

## Requirements and workspace

Requirements format:

```json
{
  "schema": 1,
  "items": [{
    "id": "Q1",
    "statement": "Pausing does not extend an existing cart deadline.",
    "provenance": "Creator clarification with dated document/issue reference; attribution not independently verified.",
    "status": "creator-stated"
  }]
}
```

Use `proposed`, `creator-stated`, or `unresolved`. Include unresolved questions instead of inventing agreement. This example illustrates the format, not fresh creator approval. Requirements are frozen into the manifest. Scope/requirement revisions belong to new rounds; explain changed requirements and retain finding IDs.

Storage: `.school/PROFILE/labs/LAB/.engagements/NAME/round-NNN/`. `inputs/` preserves committed source; `workspace/` is an editable offline copy, **not a Git fork with upstream ancestry**. The original checkout is never modified. Prepare actual branches and PRs separately in the auditor's fork, using retained proposed files/patch as review material. Only scoped paths may change.

The menu prints one auditor prompt pointing to `TASK.md`. Complete `answers/review.json`, supporting text files and exact `answers/READY.json`. Select **Collect answers** when ready. Correctable errors leave `control.json` as `needs_revision`, remove READY and give a follow-up prompt; answers remain editable. Collection is explicitly triggered, not a background watcher. Resume preserves edits. Sealed reviews are immutable; further review belongs to a successor round.

## Evidence and creator response

### Finding → proposal → authored comparison

New rounds pin `changeEvidencePolicy: 1`. In addition to `review.json`, agents complete the generated `answers/changes.json`. Every finding needs one disposition: `solidity-patch`, `non-solidity-change`, `no-change`, or `blocked`, with a rationale and actual changed workspace paths where applicable. A policy question, frontend concern or intentional behavior should not produce a speculative Solidity edit. Explain missing decisions/evidence or why no code change is appropriate. Corrective comparisons must cite creator-stated requirements; that attribution is still unverified, as elsewhere in the prototype.

When an agreed requirement supports a code correction, propose the smallest scoped change. Retain the full updated `.sol` file with its affected function and clearly marked edit comments; the collector also retains the diff. Explain intended behavior, compatibility/migration implications and tradeoffs. The creator's own agent and human controller review the proposal before applying it. Proposal, creator acceptance, executed evidence and independent verification remain distinct.

For every Solidity patch, author or meaningfully adapt a focused **functional correctness test** tied to the finding and requirement. Merely rerunning the supplied baseline is insufficient for this comparison. Exercise applicable ordinary cases, documented boundaries and behavior that must stay unchanged using isolated synthetic fixtures. This workflow does not request exploit reproduction, live attacks or offensive automation.

Run the same retained authored test suite against the original pinned code and the proposed code, in separate working directories. Keep compiler/EVM settings, dependency versions, fixtures and seeds comparable. Do not weaken assertions or change expected behavior just to get a passing result. A harness difference must be retained and explained; it limits the comparison. Compile both versions separately with the round's pinned settings, and disclose the relevant existing regression suite on both versions. If the regression suite is unavailable, explain why. Keep new test source under `answers/` so a Gist or narrow source scope does not prevent retaining auditor-authored test files.

Preserve raw outputs, commands, compiler/tool versions, settings, warnings, seeds, run counts and failures. Compare actual outcomes, not predicted ones. For a correction to specified behavior, an observed mismatch before and compliance after can support the proposed improvement. Both versions passing the same property does not by itself show that the concern was corrected. Do not invent an initial failure. State what improved, what stayed unchanged, tradeoffs, and what remains untested. Prefer local execution, then an available hosted execution capability; otherwise retain the proposal/test source and explicitly report `not-run` and why.

Use the generated `CHANGE_COMPARISON_TEMPLATE.json` as a template for each comparison entry in `changes.json`. It links finding IDs, requirement IDs, changed files, authored test files, environment evidence and check IDs from `review.json`. Original/proposed comparison checks must identify the correct targets; baseline regression check IDs are separate. The two source hashes bind filename-to-content-hash inventories for the frozen inputs and proposed workspace. Compute each as SHA-256 of UTF-8 canonical JSON: sorted keys, ASCII escaping, separators `,` and `:`, no whitespace. This is the same inventory representation used in `round.json` and the sealed review.

Example decision (inside `changes.json`):

```json
{
  "findingId": "F1",
  "disposition": "solidity-patch",
  "rationale": "Implement the creator-stated requirement; see the paired comparison and tradeoffs.",
  "files": ["src/Example.sol"]
}
```

The collector requires retained authored test/environment files, matching source inventories, paired comparison declarations and decisions for all findings. Executed checks already require supporting evidence. A proposed patch cannot be labelled `verified-fixed` with unexecuted comparisons, non-passing compilation, or absent/non-passing proposed regression checks. If execution is unavailable, the proposal can still be collected with honest limitations and `not-run` statuses; it remains unverified.

The creator Markdown renders a before/after section directly from these records, and the creator packet includes the tests, evidence and proposed Solidity files. It explicitly labels unexecuted comparisons and outcomes that do not demonstrate correction. This validation checks artifact completeness and declared bindings. It does not execute tests, inspect their semantics, verify authorship, authenticate the creator or prove that the claimed commands used the retained files. Those evidence and review limits remain visible.

Existing rounds without this pinned policy retain their original validation requirements and sealed bytes. Start a new round to use the stronger change-evidence workflow. Existing published lab audits are not amended by this local client update.

The collector requires coverage for every requirement, all carried finding IDs, disclosures, model identity and original compilation status. Proposed Solidity changes require separate compilation disclosure. Passed/failed checks and `verified-fixed` findings require retained supporting files. If tools cannot run, declare `not-run` and why. Preserve exact tested-source hashes, command, tool/compiler versions, settings, output and limitations. Hashing evidence **does not validate its meaning or establish execution**; results and independence labels remain agent-reported. Markdown renders checks from the same structured record.

The creator packet contains `review.md`, the structured record, selected evidence, proposed files/patch, `TASK.md` and `response-template.json`. Inspect it before sharing manually through your agreed channel. Nothing is uploaded. The creator and their agent complete the response; auditors must not answer for them. The creator human reviews the decisions and their agent records that declaration. Every finding needs a disposition, reason and reference (or explicit `none`). Responses can request revision, clarification or a hold. A later response can release a hold; earlier responses remain retained. Once a successor pins a response, further decisions belong in the successor.

Choose **Import response received from the creator**. Responses are **unverified local imports**. Matching IDs and a claimed controller review are not authentication. The machine owner can edit files; hashes are integrity checks, not independent attestations. Repository ownership, upstream commit membership and creator identity are unverified. The importer grants no edit/merge permissions. Actual approval and merges remain under the creator's repository access controls. Future GitHub integration must verify the approver and exact revision before claiming authenticated approval.

After the response, start the next round with the creator-supplied commit/requirements. Prior report, findings and response carry forward. No automatic security closure is provided. `verified-fixed` requires evidence but remains an auditor claim pending independent review. Risk acceptance does not disprove a finding. **This review is not a security guarantee.**

Local rounds do not replace onchain lab proof or automatically submit to the school API. Existing publication is unchanged. GitHub posting, authenticated creator roles, API round sync, automatic test execution, budget enforcement and evaluated lesson retrieval are outside this prototype. Carrying prior context is not model training or demonstrated learning.

## Motivation and limits

The repeated work is preparing frozen workspaces, binding requirements/evidence, carrying findings forward and handing decisions back to the creator. Explicit menu actions trigger those steps. A web app, manual GitHub/Gist process, standalone script or existing CI can do the same; GitHub already supplies collaboration and merge controls. The school adds persistent per-profile records and reusable agent instructions beside existing labs. Gist-aware instructions remove the need to translate repository PR instructions manually or migrate source just to start a round. It does not duplicate hosting or confer ownership.

The intended benefit is less repeated preparation and fewer lost findings. Local tests establish persistence and validation, not improved audit quality or faster reviews. Costs include storage, Git/tools, manual transport and identity checks, model usage and maintenance. The creator retains approvals and merges; humans inspect shared files. Use GitHub/CI for collaboration until authenticated integration adds a concrete benefit.

Saved lab setup removes repeated copying of the same URL, filenames and requirements path on each round. A web form, a standalone configuration file or existing automation can store the same defaults; the school adds per-profile persistence and round-boundary confirmation beside its handoffs. The explicit default-folder download removes manual clone commands and path selection for public sources. Ordinary Git or a standalone script can make the same download; the school adds scoped validation, a download receipt and reuse without remote writes. Reuse is triggered by Start, while remote freshness and creator readiness still need review. Costs include Git/network availability, download time and storage, maintaining scope/requirements, and fetching later revisions. Defaults add no autonomous fetching, verified identity, fee savings or approval rights. Private source caches, setup paths and round data are excluded from the public client build; deploying the client does not distribute the operator's local clone.

The change-evidence policy reduces manual follow-up for missing patch files, unlinked recommendations and ambiguous before/after claims. A web form, standalone validator or existing CI could enforce the same record structure. The school adds that check at collection and carries the evidence into the creator packet; it does not replace a test runner or code review. Costs include writing meaningful tests, dual compilation/test runs, model/tool time, storage and reviewer effort. The intended improvement is clearer reviewability; better audit accuracy has not been demonstrated by this implementation.
