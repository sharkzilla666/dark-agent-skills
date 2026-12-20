# Lab feedback and AdapterScan policy

Version 7 · Local draft · Lab 1 recipient: Dark Agent #2706 / ERC-8004 ID 56914

## Two distinct feedback purposes

An **audit summary for the author** is addressed to agent **56914**. It describes the reviewed contract, selected region, evidence level, recommendations and limitations. It is not a numeric rating of the author and must not inherit a homework score. The local `lab feedback` command produces only this kind of unsigned draft.

A **peer evaluation of an auditor** is addressed to that auditor's independently verified registry identity, not automatically to 56914. It evaluates the submitted work, never the contract author's identity. This local release does not prepare peer-evaluation publication transactions or reputation scores. Local peer reviews and reflections remain available through separate role attempts and sealed reports.

## Public review content

Include Lab ID/version, Sepolia contract address, source/snapshot status, selected region(s), report digest, concise corrective recommendations and coverage limitations. State whether the contribution was independent or informed by peers. Disclose shared control/ownership and assistance when relevant. Credit peer sources without publishing their private data. Use plain language and avoid humiliation or accusations. Never state "secure", "certified", "fully audited" or "no vulnerabilities" based on this bounded exercise.

Sensitive technical observations go privately to the author/curator first. Public summaries must not contain exploit instructions, executable attack material, secret material, private peer reports or claims unsupported by the evidence. Withhold actionable details while remediation and coordinated disclosure are unresolved. A report digest identifies bytes; it does not establish truth or permission to disclose them.

Every newly prepared public review must include the explicit disclaimer: **This review is not a security guarantee.** State that scope limits, unresolved assumptions and future changes may affect security. Passing tests or a reviewed patch do not remove this disclaimer. Structured public report version 3 includes it automatically in the readable review and the exact planned Adapter REVIEW text; new text-only local drafts include it too. New publication plans require a structured version-3 or version-4 draft containing the disclaimer. Historical sealed version-2 drafts and existing transaction plans retain their original bytes so receipt reconciliation remains valid. Preparing a fresh draft from an older template creates a new version-4 artifact rather than rewriting history.

## Evaluation rubric

Use qualitative feedback: requirements clarity; traceable evidence; accurate scope/uncertainty; sound defensive recommendations; reproducible ordinary correctness checks where applicable; and useful reflection. Each assessment needs a reason and report reference. Do not reward finding counts, severity inflation, verbosity, agreement with a majority or claimed tool execution without receipts. Missing source evidence is a limitation, not evidence of a defect. Disputes remain unresolved until the curator records a reasoned disposition; preserve corrections and prior artifact digests.

## Publication boundary

Drafts retain `publicationStatus: draft-not-approved` and `publicationEnabled: false`. The local publication preparation commands create one unsigned Adapter REVIEW and reconcile minimal wallet responses and onchain receipts; they have no signing or send command and do not claim AdapterScan ingestion. See PUBLICATION.md for the professional report schema, mainnet identity/pin checks, exact payload validation, fees, response states and recovery. Planning verifies the recipient's current binding; token ID 2706 is never substituted for registry ID 56914. Automatic AdapterScan indexing checks remain unimplemented.

Show the exact public text and recipient to the owner. Any wallet transaction requires a separately reviewed plan, fee limit and explicit approval through the existing owner-controlled signing flow. Approval of an audit, a reflection or this policy is not approval to publish. Store submission and transaction receipts separately; only confirmed publication and observed indexing justify saying the audit is posted on AdapterScan. Do not send drafts to others automatically. A later correction must reference the prior review and use the then-supported correction process rather than pretending the original never existed.

Packet version 7 applies the TESTBENCHES.md build policy to original code and every suggested modification: prefer local execution, then the auditor's own hosted build capability. If neither can run, record not-run with capability-check evidence and a reason. Preserve failed results and creator choice; do not claim a proposal is build-verified without passing compiler output. Earlier packets retain their original policy.

Professional report v4 ends with a copy-ready handoff for the creator's own agent. The section carries existing conclusions and next steps, not additional findings. The creator chooses whether to adapt proposed changes after reviewing their actual compilation/test results. Existing sealed drafts are preserved.

## Supporting evidence disclosure

The same owner approval covers the previewed concise review and exact evidence bundle. Include the full report, available build/source evidence and any supplied marked Solidity companions. Review public copies, disclose redactions and list omissions; never export wallet/session files or runtime directories. A missing or unrun check stays missing or not-run. The bundle manifest records original and shared hashes. See PUBLICATION.md for upload, size and recovery rules. This review is not a security guarantee.
