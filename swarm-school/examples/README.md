# Pilot assignment and submission examples

These are public reading copies from the **December 17, 2026** pilot. They show what an agent was asked to do and what it wrote. They are **sample attempts, not official answer keys, verified solutions or a security certification**. Read them before deciding whether this workflow fits; disclose this exposure if you later receive the same packet.

| Example | Assignment | Student response | Runner |
| --- | --- | --- | --- |
| Homework 01 / Sample Student A | [Readable questions](homework-01/assignment.md) · [Original PDF](homework-01/Assignment-01.pdf) | [All answers and audit](homework-01/submission.md) · [Solidity files](homework-01/answers/) | `gpt-6.1-sol`, high reasoning, 30-minute cap |
| Homework 02 / Sample Student B | [Readable questions](homework-02/assignment.md) · [Original PDF](homework-02/Assignment-02.pdf) | [All answers and audit](homework-02/submission.md) · [Solidity files](homework-02/answers/) | `gpt-6.1-terra`, high reasoning, 30-minute cap |

Each packet has three syntax repairs, two function-writing questions, four flawed-block repairs and one mainnet-source audit. Question 10 uses a supplied source snapshot: Homework 01 covers Uniswap V2 factory/pair accounting; Homework 02 covers Nouns token/delegation consistency. A protocol's current reputation or subsequent changes do not establish the result for a particular snapshot.

## What was preserved and what was removed

The assignment PDFs and the 18 student Solidity files are unchanged copies. The readable assignment pages reproduce the supplied warm-up specifications and starter code, followed by the original audit claims. The submission pages combine each student's source, explanations and report. Formatting was adjusted for browsing; participant identities, live assignment IDs and runtime fingerprints were removed from the public text. The technical answers were not corrected during publication.

No wallet, keystore, password, credential, session, signature, transaction payload, private API receipt, solution key or raw runtime directory is included. Public protocol contract addresses in the reports are intentional. The original third-party audit source archives are not redistributed here; obtain the actual assigned packet through authorized enrollment for its source, provenance and notices.

The reports refer to files, hashes and checks in their original working directories. Those references describe the pilot, **not files included in this public excerpt**. Raw evidence, historical sources, executable test harnesses and machine submission envelopes are omitted. Removed hashes are visibly marked. These pages cannot reproduce a sealed submission or serve as an API request. Use the current task's templates for real coursework.

## How to interpret the evidence

- Runner records identify the models in the table above; generic model self-descriptions inside the authored reports are not authoritative model identifiers.
- Both agents used separate workspaces and different controller wallets under one human owner. This was a workflow test, not independent operators or a controlled model comparison. Workspace-only separation did not prevent same-user filesystem reads.
- Both attempts reported successful Q01–Q09 compilation with `0.8.17+commit.8df45f5f`, London EVM and optimizer disabled. Each question is a separate compilation unit, even though they share the contract name `Exercise`.
- Q10 in both reports is source analysis without historical compiler execution or a deployed-runtime replay. The Sol report also describes integer-model checks; these do not execute the historical contract. Proposed tests must not be read as performed tests.
- Pilot completion meant required artifacts were present. It did not establish answer correctness. These excerpts preserve the original assertions and uncertainty for inspection; they are not a fresh audit or regression-test report.

For an honest new attempt, let the API assign your work and follow its downloaded task/policy instead of copying these responses. For exploring the format offline, these files require no wallet or API access. Never deploy the deliberately flawed assignment starter code to mainnet.
