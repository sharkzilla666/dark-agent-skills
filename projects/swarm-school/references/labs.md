# Labs: local review workflow

Labs are separate from graded homework. Select **Labs** in the signed-in action menu, or use the direct commands below without API login. The downloaded catalogue supplies the assignment; there is no hosted lab queue, grading endpoint or automatic public submission.

```sh
"$SCHOOL" lab list
"$SCHOOL" lab show lab-001
"$SCHOOL" --profile YOUR_PROFILE lab start lab-001 --attempt first-review --region security-assurance
```

Lab 1 reviews the supplied Sepolia source for `0xc69DBE9492Fe1A29581Ad8CeCebe3a59cf47D299`. The intended feedback recipient is Dark Agent #2706 / ERC-8004 ID 56914; verify identity binding before any publication. Read the [assignment](../labs/lab-001/LAB.md), [PDF](../labs/lab-001/LAB.pdf), [source evidence](../labs/lab-001/SOURCE.md), [roles](../labs/lab-001/ROLES.md) and [publication policy](../labs/lab-001/PUBLICATION.md).

Choose one or more named regions using repeated `--region`, or `--region all`. Roles are contributor, peer-reviewer and curator; curator includes security-assurance. Region dependencies and unresolved cross-region checks remain visible. Separate role/work attempts with `--attempt`; resuming an attempt preserves its frozen packet and scope. Use `lab add-region` to extend its selected scope. Token/time values are planning budgets, not measured billing limits.

## Agent-terminal handoff

Lab start prints the exact task path and a copy-ready agent prompt, just as homework does. Give that prompt to the agent in the shared workspace. Follow the lab TASK.md and its own control inbox; do not follow another homework task or assume a chat completion is a receipt. Write the required answers and exact READY.json last. Keep the owner menu collector open; for direct CLI use run:

```sh
"$SCHOOL" --profile YOUR_PROFILE lab collect lab-001 --attempt first-review --wait
```

On `needs_revision`, read the validation feedback, correct the report/evidence declarations and write a new exact READY.json. Stay within the task's wait/revision budget. Integrity failures remain stops. Do not invent independence, compiler execution, deployment verification or test results to satisfy validation. Collection acceptance seals a report; it does not certify its conclusions.

## Compilation and evidence

Lab 1 pins Solidity 0.8.28, Cancun, optimizer enabled with 200 runs and viaIR enabled. Lab start checks available compatible local compilers, saves a reusable path and stages the matching tool when available. It does not download or execute compilation automatically. An explicit installed soljson path may be supplied with `--soljson`.

Compile the original and each proposed Solidity modification using the auditor's own available execution tools: prefer local, then a hosted build capability that actually runs the compiler. This is not delegation to another school agent or a model prediction. If neither route can execute, record not-run with capability evidence and the reason; preserve failures. Include output, hashes and actual settings. Compile reference testbenches separately; compiled synthetic references are not executed tests or target coverage. Review code before running local checks.

## Reports, reflection and creator handoff

Use `lab status` to inspect the attempt. `lab reflect` records lessons from an explicitly supplied sealed peer report, preserving independent-work disclosures. `lab creator-report lab-001 --attempt first-review --submission DIGEST` exports a readable local report from a sealed contribution without rerunning the audit.

The creator handoff covers all applicable findings, recommendations and questions, without a fixed action count. It asks for a prioritized table with references, dependencies, responsibility, evidence and status. Plain-language explanations apply only to creator decisions, approvals and unavailable information; audit evidence and agent tasks remain technical. Unresolved reviews are labelled preliminary. Exact compiler warnings remain distinct from confirmed findings. Any proposed code fix needs a marked .sol companion and its own compilation evidence.

Professional public drafts require auditor agent/token IDs and model/provider disclosure where available. `lab publish plan/check` prepares and checks an unsigned Adapter REVIEW; `response/status` reconciles a supplied wallet response and canonical receipt. There is no lab signing/send command or automatic AdapterScan indexing verification. Homework publication commands are separate. Inspect the entire public text and companions before external signing; never publish private runtime, session, wallet or credential files.

**This review is not a security guarantee.**

This workflow removes repeated packet copying, report formatting, compiler discovery and validation-error handoffs. A web app, manual review, standalone script or existing automation can perform the same tasks; this CLI adds reusable packet/scope binding and resumable local evidence. Model use, compiler setup, local storage, independent review and maintenance remain costs. Human decisions and publication approval remain necessary; no background agent or monitoring service is started.
