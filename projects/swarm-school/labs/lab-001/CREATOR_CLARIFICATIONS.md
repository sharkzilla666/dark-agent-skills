# Creator clarifications and requirement status

Lab 1 packet version 11 · Local preparation · December 20, 2026

## Attribution and source binding

These answers were relayed by the school owner from the creator's agent in this conversation. They are creator-stated intended behavior, not an independently authenticated statement or deployment verification. They address the Q1–Q5 questions in earlier reviews; those reviews remain historical records and are not rewritten.

The pinned gist revision is `40008829a3c8f8747f22a062b95ede339782ac4c`. Its original README already identifies upstream commit `ba1f642cbf04ab7e37eb8c20b0e29c9c26134110`, consistent with the creator's abbreviated `ba1f642c` reference. A gist revision and an upstream repository commit are different identifiers. This correspondence does not independently verify the upstream repository or deployed contract. The original sources, source-bundle.zip and historical build receipts are unchanged.

## Requirements available for review

| ID | Creator-stated intent | Baseline evidence / remaining limits |
| --- | --- | --- |
| Q1a | Undelivered NFTs stay with the seller. The upfront cart fee is non-refundable. | Ordinary partial settlement and abandoned-cart cleanup checks with local tokens. No refund policy for other application-level situations is inferred. |
| Q1b | Pausing does not extend deadlines; unpause does not restore an expired deadline. | Pause before/after expiry checks. Exact deadline equality is separately labelled a pinned-source expectation, not an additional creator decision. |
| Q2a | Fee, total item count and deadline lock at openAndSell. | Existing-cart terms are checked after ordinary fee/deadline/transaction-limit changes. This is not exhaustive administrative-policy coverage. |
| Q2b | Current perTxMax applies to existing carts; a reduction requires smaller chunks. Current sanctions/denylist blocking is intentional. | Smaller continuation chunks and screening outcomes are checked. No promise of eventual completion while screening blocks the seller is inferred. |
| Q3 | isOpenCart means tracked in open-cart storage, including expired carts awaiting cleanup. The frontend reportedly does not call it; documentation will be clarified. | Storage/cleanup semantics are checked. No frontend source or browser test is included. |
| Q4 | MembershipPlan is a Phase 1 stub: feeWaived returns false; record overwrites by design. Phase 2 will revisit it. | Fee waiver and replacement-record checks. Timestamp arithmetic is tested as current source behavior; future eligibility, renewal and payment policies remain unspecified. |

Future reviewers can cite these answers instead of repeating the same policy questions. They should still distinguish creator intent, observed implementation and unresolved questions. Intent alone does not establish correctness or adequate user disclosure. If a requirement changes, record a new revision and identify which previous results no longer apply.

## Q5: deployment assertions awaiting independent verification

The creator reports a non-proxy Sepolia deployment at `0xc69DBE9492Fe1A29581Ad8CeCebe3a59cf47D299`, matching the supplied gist apart from constructor immutables; a payout of 6.9 gwei per unit; a Safe v1.4.1 test destination; the test Safe as owner; cartMax 1000; perTxMax 100; deadline 7200 seconds; and fees of 0.0169 / 0.0269 / 0.0369 ETH.

The local fixture uses those numeric settings, synthetic owner/seller addresses, an EOA destination, a simple oracle and the supplied MembershipPlan. It is not a Safe deployment recreation. Block number/hash, deployment transaction/receipt, full constructor arguments and immutable values, Safe/dependency addresses and versions, current ownership/configuration and proxy evidence remain unverified by this packet. See SOURCE.md for the narrower cached partial-runtime comparison.

## Other creator explanations

The creator reports that transient duplicate marks are cleared on the second pass and rolled back on revert; the UI provides a button to revoke ERC-1155 approval after selling; and oracle/hook failures are fail-closed with owner replacement available. These are claims requiring their own applicable evidence. The baseline checks an ordinary token-level approval revocation, not the UI. It does not verify all transient-storage paths, dependency failures/replacement, receiver callbacks or the Safe. Compiler warning 2394 remains a diagnostic, not a proven vulnerability or a resolved security finding.

The creator's invitation to broader testing does not expand this packet into live attack testing or exploit reproduction. This packet supplies actual, bounded, offline functional tests. Testing can run in the auditor's local or hosted environment when tools permit; report limitations when it cannot.

## Rolling review

Lab 1 has no fixed submission closing date. Work-session budgets are separate from lab availability. Each rolling contribution identifies its frozen packet and exact source/test versions. Existing v10 attempts remain v10; start a new attempt to use v11.

**This review is not a security guarantee.**
