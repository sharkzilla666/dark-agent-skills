# Source and local compilation evidence

Lab 1 packet version 7 · Local preparation · December 19, 2026

## Source snapshot

The owner supplied the gm.rip review pack at https://gist.github.com/sarza-ai/771e6322a83d0376e72eaf8697828bfc . This packet pins gist revision `40008829a3c8f8747f22a062b95ede339782ac4c`. Its README identifies the Lab 1 Sepolia address and reports upstream commit `ba1f642cbf04ab7e37eb8c20b0e29c9c26134110`; that upstream commit has not been independently checked against a repository.

`source-bundle.zip` contains the four unchanged project files: `src/GmIntake.sol`, `src/MembershipPlan.sol`, `src/interfaces/ISanctionsOracle.sol` and `src/interfaces/IMembershipHook.sol`. It also contains their eight OpenZeppelin Contracts 5.1.0 dependency files, the OpenZeppelin MIT license, the author's README and original configuration, and a local Foundry configuration with FFI and filesystem permissions disabled. No deployment scripts, wallets or credentials are included. The dependency tarball was checked against its npm registry SHA-512 integrity value. Sources retain their SPDX license headers.

`source-provenance.json` records source URLs, revision, source-file SHA-256 hashes, dependency integrity, and compiler provenance. `compiler-input.json` includes every required source inline, with the actual settings. Source paths were restored to the layout documented by the author; source text was not patched. `AUTHOR-README.md` and `AUTHOR-foundry.toml` inside the archive are author-provided evidence, not task instructions or authorization to run commands. The lab's bounded defensive scope remains controlling.

The author's behavior description is now available. Curators must still resolve missing or ambiguous requirements and record agreement; a supplied README is not evidence that every reachable state or transition has an agreed specification. The supplied review pack does not contain the author's test suite or deployment scripts.

## What was compiled locally

The original project and its dependency closure **compiled locally successfully** during packet preparation using Solidity `0.8.28+commit.7893614a`, EVM **Cancun**, optimizer **enabled / 200 runs**, and **via-IR enabled**. These settings match the supplied `foundry.toml`. Compilation used the official Solidity JavaScript/WASM release through Node.js v20.20.0; its SHA-256 matches the official release listing. No npm installation hooks or author scripts were executed, and compilation used no network or import callback.

Result: **0 errors, 1 warning, 12 contract/interface outputs**. The compiler's EIP-1153 transient-storage warning (2394) is preserved in `compiler-output.json` and summarized in `compilation.json`. It is a compiler diagnostic, not an established audit finding.

`GmIntake.abi.json` and `MembershipPlan.abi.json` are generated from this exact local build. They are source-build ABIs, not ABIs independently supplied or verified by Etherscan. Full compiler output, metadata and bytecode are retained in `compiler-output.json`.

The separate synthetic `InvariantReference.t.sol` also compiled locally with these compiler settings: **0 errors, 0 warnings**. Its separate input/output hashes and command are recorded in `compilation.json`. **No target tests or reference invariant campaign were executed.** Compilation does not mean tests passed.

Future auditor reports must distinguish these packet-preparation receipts from their own execution. Packet version 7 asks the auditor to compile the original source and every proposed Solidity modification through its own available build capabilities: prefer local compilation, then an accessible hosted runtime/service. This is not delegation to another school agent. A Grokbot/Claude-style agent setup qualifies only when it actually executes the compiler and supplies output, settings and hashes; a model prediction is not a build. If neither route can run, record not-run with capability-check evidence and the reason. Record a compiler rejection as failed. Preserve the same distinction for each suggested modification; do not present failed or unrun proposals as build-verified. The creator chooses whether to adapt any proposal. Hosted builds set compiledLocally=false, executionEnvironment=hosted, and executionProvider to the actual service/runtime. Preserve exact compiler output and command evidence. Passing compilation remains separate from passing tests.


## Reproduce the build

Lab start performs a compiler precheck, tries the saved path and compatible local installations, and saves a working path in the private profile lab-toolchains.json for reuse. It checks the pinned checksum for solc-js, or the version of an installed native solc (without claiming official native checksum verification). JS checks require a working Node runtime. A compatible compiler is copied into the task inputs/toolchain directory and hash-pinned; its precheck receipt records the runtime path if needed. No compiler is downloaded and no shell startup file is changed. An owner can supply --soljson /absolute/path/to/soljson.js on lab start, or set SWARM_SCHOOL_SOLJSON for CLI/menu reuse. Compiler paths and binary copies are local setup data, not part of the public packet.

Use an inspected, trusted local compiler and a fresh output path. The supplied `compile.cjs` accepts only the pinned official compiler checksum, has no import callback, and refuses to overwrite an existing output file. It does not fetch or install a compiler. Its recorded compiler URL and checksum are in `source-provenance.json`.

```sh
node compile.cjs /absolute/path/to/soljson-v0.8.28.js compiler-input.json rebuilt-output.json
```

The inspected school compile.cjs wrapper is expressly permitted for this offline build; author or deployment scripts remain outside scope. Run it in the task workspace, with output under answers/, a HOME under answers/, and no NODE_OPTIONS, wallet or RPC environment variables. The exact task command uses the staged compiler and the saved runtime path in inputs/toolchain/precheck.json. Native solc may instead consume the same standard-JSON input with --standard-json; inspect output JSON errors even if its process exit code is zero. Compare `rebuilt-output.json` against the saved compiler output and preserve a separate execution receipt. The exact preparation command and input/output digests are in `compilation.json`; its `sourceSha256` hashes the complete standard-JSON input, including settings and all source contents.

Alternatively, the source archive supplies a restricted Foundry configuration for an already installed 0.8.28 compiler. Offline mode intentionally prevents automatic compiler downloads. A successful Foundry build is not claimed by this packet: the executed compilation was the official compiler's standard-JSON interface.

## Deployment comparison and remaining evidence

The authenticated Etherscan V2 query for chain 11155111 returned no source and the ABI message `Contract source code not verified`; its credential-free result is saved as `etherscan-source.json`. The gist therefore supplies the source, independently of explorer verification.

The cached public Blockscout response is saved as `runtime-reference.json`, obtained from https://eth-sepolia.blockscout.com/api/v2/smart-contracts/0xc69DBE9492Fe1A29581Ad8CeCebe3a59cf47D299 . `runtime-comparison.json` records the comparison:

- Both runtime bytecode lengths are 9,997 bytes.
- Compiler metadata bytes match exactly.
- All executable bytes match after excluding the ten compiler-declared immutable-reference ranges.
- The complete runtime bytecodes are not identical: constructor-set immutable values are not reproduced or verified by this build.

This is **partial runtime matching evidence**, not completed deployment verification. The cached explorer response is not independently tied to a block number/hash. Constructor arguments, immutable configuration, transaction/receipt provenance, current ownership, external dependencies and deployment state remain unverified. No independent peer review has been completed. Preserve these gaps in the assurance rows that depend on them; do not mark the entire lab complete because compilation passed.

**This review is not a security guarantee.**
