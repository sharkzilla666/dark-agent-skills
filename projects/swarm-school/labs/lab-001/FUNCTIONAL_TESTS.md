# Contract-specific offline correctness baseline

Lab 1 packet version 11 · Local preparation · December 20, 2026

`functional-tests.zip` is a self-contained Foundry project containing the unchanged pinned GmIntake/MembershipPlan source, their existing OpenZeppelin dependency closure, three school-authored fixture/test files, a restricted foundry.toml and an optional WASM compiler adapter. No dependencies need downloading to build it. Compiler and Forge executables are not distributed in the packet.

Read CREATOR_CLARIFICATIONS.md first. Tests use named requirements and explicitly labelled assumptions. They exercise the real pinned Solidity source inside Foundry's local EVM. They do not use the Sepolia deployment, a fork, network access, wallets or a real Safe. The small mock tokens implement only the operations used by these checks; this is not ERC conformance certification. No callbacks or adversarial-token behavior is simulated.

## What is ready

| File | Purpose |
| --- | --- |
| test/Fixture.sol | Synthetic owner/seller, EOA destination, local token/oracle fixtures, supplied MembershipPlan, creator-reported numeric settings. |
| test/Lifecycle.t.sol | Eleven ordinary scenario tests and two parameter-fuzz tests for normal sales and fee tiers. |
| test/OrdinarySales.invariant.t.sol | Two accounting/tracking invariants after complete ordinary cart cycles, including partial-then-final settlement inside each cycle. |
| foundry.toml | Solidity 0.8.28, Cancun, optimizer 200 runs, via-IR, offline mode, FFI disabled, no filesystem permissions; fixed fuzz seed and bounded campaigns. |
| solc-js-forge.cjs | Optional reviewed standard-JSON adapter for the checksum-pinned official soljson compiler; no import callbacks or downloads. |

The `.sol` files also appear as flat packet files for review/evidence sharing. Their imports assume the archive's `test/` layout; a flat copy alone is not a standalone build.

Scenario names identify the checks: `testPartialThenFullSettlement`, `testAbandonedCartRemainsTrackedUntilCleanup`, `testPausePastDeadlineDoesNotExtendCart`, `testPauseThenResumeBeforeDeadline`, `testContinuationAtExactDeadline`, `testCleanupRespectsRequestedBound`, `testExistingCartTermsSurvivePolicyUpdate`, `testCurrentScreeningAppliesToContinuation`, `testApprovalRevocationAfter1155Sale`, `testOwnershipTransferAndCancellation`, and `testMembershipPhaseOneOverwrite`.

The parameter-fuzz tests are `testFuzzFeeTiers` (item counts 1–1000) and `testFuzz1155OrdinarySale` (1–100 units, basic/premium). They use 128 cases each. The invariant handler accepts only `completeOrdinaryCart`, bounds each cart to 1–20 units, and completes every cart in one or two chunks under fixed policies. The two properties are `invariant_CompletedCartAccounting` and `invariant_CompletedCartTracking`. Each has 64 runs of depth 32, with revert failures enabled. `afterInvariant` rejects a campaign that completed no carts. This does not model every lifecycle state or arbitrary interleaving.

## Agent execution in a new task

Execute applicable tests when your environment permits. Inspect the packet's archive inventory and test/configuration files, then extract the project into a new empty directory under `answers/`. Preserve `inputs/` unchanged. Do not overlay another project or reuse its cache. The archive has no outer directory. No model response or packet preparation receipt substitutes for your own execution.

Use an already installed compatible Forge and Solidity 0.8.28. Verify executable versions in your environment. Keep a task-local HOME/TMPDIR, a minimal PATH containing only the selected trusted tools, and no inherited RPC, wallet, proxy, compiler-option or global Foundry configuration variables. The following commands are templates: replace absolute tool paths with verified installed paths. This packet does not install tools automatically.

From the extracted project, for native solc:

```sh
mkdir -p .home .tmp
env -i PATH=/usr/bin:/bin HOME="$PWD/.home" TMPDIR="$PWD/.tmp" FOUNDRY_OFFLINE=true FOUNDRY_FFI=false /absolute/path/to/forge test --offline --use /absolute/path/to/solc-0.8.28 --root . --fuzz-seed 0x1101 -vv > foundry-output.txt 2>&1
```

If native solc cannot run but trusted Node and the official Solidity WASM build are available, use the supplied adapter. It accepts only standard JSON compilation and version queries, checks the compiler's pinned SHA-256 and version, and requires every source inline. The CLI stages a usable compiler at `inputs/toolchain/soljson.js` when its precheck finds one. Set `LAB_SOLJSON` to that absolute path, using the recorded Node runtime directory in PATH:

```sh
mkdir -p .home .tmp
chmod u+x solc-js-forge.cjs
env -i PATH=/absolute/path/to/node-directory:/usr/bin:/bin HOME="$PWD/.home" TMPDIR="$PWD/.tmp" LAB_SOLJSON=/absolute/path/to/inputs/toolchain/soljson.js FOUNDRY_OFFLINE=true FOUNDRY_FFI=false /absolute/path/to/forge test --offline --use ./solc-js-forge.cjs --root . --fuzz-seed 0x1101 -vv > foundry-output.txt 2>&1
```

Record the exit code immediately and preserve the entire output, even on failure. Do not use fork/RPC flags, FFI or supplied author scripts. The adapter above is the explicit reviewed school-tool exception. Native compiler compatibility varies by OS; do not silently change compiler versions. Local builds and equivalent hosted offline execution are allowed. When execution cannot proceed, record not-run with actual capability/access evidence; a compilation or test rejection is failed, not not-run. Missing grader/auditor tools do not imply faulty contract behavior.

## Preparation results and your report

`functional-tests-results.json` and `functional-tests-output.txt` record the school preparer's actual execution and its settings, hashes and limitations. These are prior evidence, not the student's own run. Historical `compilation.json` and synthetic-reference receipts remain unchanged and retain their earlier not-run test status. This new baseline supersedes neither their claims nor previous reports.

Preserve your own run command, effective compiler/EVM settings, Forge/compiler versions, seed, runs/depth, source/test/config hashes, executed counts, reverts/discards, skipped tests and output hashes. Distinguish tests proposed, compiled, executed and passed. State which named properties and input domain were exercised; do not infer whole-contract coverage. Include supporting files in the reviewed public evidence bundle. If listing a testbench in the report schema, attach its exact `.sol` source as an invariant-testbench companion and keep required fixture/source/config context in supporting evidence. Do not mark test files as contract fixes.

If a test fails, preserve the evidence and check source/configuration and requirement applicability before assigning a finding. A test expectation may be wrong. Proposed production changes require their own marked Solidity companion, compilation and relevant recheck. None is proposed by this baseline.

## Remaining coverage

This baseline does not independently establish deployment provenance, actual Safe/receiver behavior, frontend disclosures/buttons, real dependency integration, oracle/hook outage/replacement paths, cluster policy, every administrative boundary, arbitrary call interleavings, or independent peer review. Phase 2 membership policy is not specified. The invariant domain is deliberately ordinary completed-sale cycles; scenario tests cover the selected lifecycle cases separately. Passing these checks does not resolve the other regions automatically.

## Why include a shared baseline

A bundled fixture removes repeated source/dependency assembly, compiler-setting guesses and basic test setup when a student starts a lab. An IDE, web-based build service, standalone script or CI can execute the same suite; the school contributes a versioned handoff, shared requirement references and evidence format. This does not establish better audit quality or unique fee savings. Forge/compiler availability, execution time, maintenance and mock limitations remain costs. Tests run only when explicitly started by the agent/user; the CLI does not execute them automatically, and publication still requires owner approval.

Foundry runner conventions: https://www.getfoundry.sh/guides/invariant-testing/ . The actual observed preparation version and results are in the receipt, rather than inferred from current documentation.

**This review is not a security guarantee.**
