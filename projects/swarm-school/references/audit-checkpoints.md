# Contributor rounds and full-audit checkpoints

Use rounds for focused contributor discussion: the proposed change, remaining question, relevant validation and creator decision. `creator-request/comment.md` is the short sharing view. `review.md`, the structured record, diff and retained files provide the details. The CLI does not post either file to GitHub or a Gist. The creator reviews and applies changes through their own repository controls.

Choose full-audit checkpoints explicitly with the creator: an initial baseline, a material change to behavior, permissions or dependencies, and a release candidate are useful points. There is no edit-count threshold. A documentation-only clarification may need only a round recheck. Record who requested the checkpoint, its purpose, exact source commit, requirements revision and scope. A checkpoint is not automatically a release approval.

Start the full audit through the ordinary **Labs → Lab 1 → start / resume** submission flow. Rounds remain a separate local feature. Record the checkpoint revision explicitly and inspect the provided lab packet: it may still contain an older source baseline. Do not overwrite its frozen inputs or claim that running its original tests verified a different creator revision. Keep the checkpoint source and any adapted test project as separately identified evidence, with a source/dependency comparison. Report unavailable or incompatible source as a limitation. Submission still requires the usual human preview and onchain delivery.

## Testbench available now

Lab 1's packet includes [functional-tests.zip](../labs/lab-001/functional-tests.zip), [FUNCTIONAL_TESTS.md](../labs/lab-001/FUNCTIONAL_TESTS.md) and [TESTBENCHES.md](../labs/lab-001/TESTBENCHES.md). The archive contains the pinned source, dependencies, fixtures, compiler settings and existing school baseline. Read its instructions before running it. Compiler and Forge executables are not bundled.

The baseline has eleven ordinary scenarios, two parameter-fuzz tests and two completed-cart invariants. Those invariants cover completed ordinary sale cycles, not all intermediate states or all administrative combinations. These are school tests, not an independent creator regression suite. Their previous preparation results are not the current auditor's execution.

## Expanding defensive correctness coverage

Create a requirement-to-test matrix in the checkpoint's supporting evidence. For each test, record:

| Field | Required distinction |
| --- | --- |
| Requirement and provenance | Creator-agreed behavior, explicit assumption, or unresolved question |
| Test identity and authorship | Exact file/test name; school baseline, creator-provided, adapted or auditor-authored |
| Source and configuration | Original/proposed commit and source, dependency, test and configuration hashes |
| Property and domain | Expected result, permitted states, parameter limits and explicit exclusions |
| Execution | Proposed, not-run, passed or failed; commands, tool versions, seed, runs/depth and full logs |
| Coverage limits | Skipped cases, fixture differences, reverts/discards and untested requirements |

Useful additions are ordinary requirement-driven checks for zero/minimum/maximum values and exact time boundaries; authorization and ownership handover; documented pause/resume behavior; accounting conservation; allowance bounds and revocation; and specified dependency-unavailable behavior using synthetic fixtures. Each expectation must come from a documented requirement. Unknown behavior calls for clarification, not an invented pass condition. This guidance does not add executable tests or an exploit-discovery suite.

For a proposed Solidity correction, retain the marked source/diff, compile both versions with the pinned settings, run the same relevant correctness tests against both, and run surrounding regressions. Report the observed difference and tradeoffs. An unchanged result does not demonstrate an improvement. Documentation-only changes need no invented behavioral comparison. Review contributed tests before executing them; do not automatically run repository scripts, live transactions or unreviewed tooling.

Prefer local execution when available; an available hosted agent execution environment can run equivalent offline checks with recorded provenance. If neither can execute, record not-run and the actual limitation. Passing compilation alone is not test execution. More tests, fuzz cases or rounds do not establish completeness.

## Checkpoint report

Reconcile all carried finding IDs, creator decisions and applied changes. Separate resolved-with-evidence, disputed, accepted-risk and still-open items. Include the requirement matrix, original/proposed build results, actual test outcomes, deployment verification status and independent-review status. Keep unsupported conclusions open. The report should state what was checked, against which version, and what remains unknown; it must not imply that all possible defects have been excluded.

**This review is not a security guarantee.**

## Why this belongs in the school workflow

The short comment reduces repeated copying of the full report into contributor discussions while retaining a traceable detailed record. Checkpoint guidance ties the existing audit submission and testbench to the creator's chosen revision. A GitHub template, web form, standalone script or CI can provide the same structure; the school adds reusable instructions and persistent evidence beside its existing handoffs. Checkpoints remain human decisions, tests require suitable tools and review, and no automatic posting, execution or release approval is added. Improved audit quality has not been demonstrated by this presentation change.
