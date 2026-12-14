# Execution requirements

Read before connecting the skill to a purchase executor. These requirements describe the behavior needed to execute its policy; this package does not supply that executor. They adapt Dark Intern's existing single-purchase, trait-sniping and batch-sweep checks. Explicit deadlines and submission limits must be enforced by the participant's executor; do not assume that every source runner implements every policy described here.

## Wallet and policy boundary

Bind policy approval to chain, contract, wallet, recipient, selector, caps, mode, deadline, partial-fill choice and retry/submission limits. Retain the owner's approval evidence separately from transaction outcomes. Keep credentials outside the plan and public reports.

Hold an exclusive wallet/session lock through preparation, signing and durable submission recording. Reconcile existing transactions before preparing another; also compare latest and pending nonces to detect unrelated wallet use. A local lock only coordinates cooperating processes. Unexpected external nonce movement or an unknown pending transaction stops execution.

Use decimal-string inputs and exact integer wei internally. A request for strictly less than a price is different from less-than-or-equal; at ETH's precision, an exclusive bound can be represented by one wei below the exact converted threshold. Never infer a missing gas or aggregate cap from available balance.

## Listing and transaction checks

For each candidate, verify the approved chain/contract/token, source seller, current owner, trait evidence when requested, fixed price, one-unit ERC-721 item, order hash, order status and unexpired time window. Check every payment recipient and amount against the order. All seller and fee payments count toward the per-NFT ceiling; unexpected unsigned tips or other assets fail validation.

Require fulfillment to preserve the checked order terms and effective NFT recipient. Decode its call using the verified deployed protocol ABI. The expected Ethereum Seaport 1.6 address is `0x0000000000000068F116a894984e2DB1123eB395`; independently verify deployment and route before signing. A conduit is not a valid fulfillment transaction destination. Validate supported zones/conduits and any attribution suffix rather than trusting an arbitrary destination or stripping bytes blindly.

This route buys with native ETH. It requires no buyer approval to spend ERC-20s or existing NFTs. An approval step, wrap, swap, bridge, unknown function, foreign recipient or unexpected value is a scope mismatch; stop rather than following every returned action.

Immediately before signing, refresh order validity, relevant ownership/traits, chain, fees, balance and nonce; enforce an explicit short freshness interval chosen by the executor and reviewed with the plan. Simulate the exact `from`, `to`, calldata and value, using the selected gas limit. Verify expected NFT and ETH transfers where simulation exposes them. If the route cannot be decoded or checked reliably, do not send it.

OpenSea CLI's dry-run/plan-digest flow helps compare trade terms. It does not replace this session's cumulative accounting, deadline, gas checks or durable submission journal. Do not use a send path whose actual gas fields or rebuilt transaction bypass those checks. Refresh the [official marketplace guidance](https://github.com/ProjectOpenSea/opensea-skill/blob/main/opensea-marketplace/SKILL.md) for current supported actions.

## Budget and quantity at the signing boundary

For this Ethereum native-ETH route, enforce all of the following in executable checks:

```text
remaining_quantity = approved_quantity - distinct_confirmed_acquisitions
spent = confirmed_NFT_payments + gas_paid_on_successes_and_reverts
gas_reservation = gas_limit * max_fee_per_gas
next_reservation = transaction_value + gas_reservation

each_NFT_total_payment <= per_NFT_price_cap
selected_unique_NFT_count <= remaining_quantity
gas_reservation <= approved_max_gas_per_transaction
gas_limit <= approved_gas_limit_ceiling
max_fee_per_gas <= approved_fee_ceiling
max_priority_fee_per_gas <= approved_priority_ceiling
max_priority_fee_per_gas <= max_fee_per_gas
spent + unresolved_reservations + next_reservation <= approved_total_budget
next_reservation <= freshly_verified_available_ETH
submission_count < approved_max_submissions
current_time < original_approved_deadline
session_approval_is_active_and_not_revoked
```

Unresolved submissions block another send regardless of remaining funds. Store their worst-case reservation until reconciliation. Do not count expected refunds, expected future deposits or unconfirmed transfers as available spending room. Keep policy caps unchanged if the wallet balance increases. Recheck the deadline and submit limit immediately at submission as well as before signing.

If a final transaction returns funds in a partial fill, release only refunds supported by verified receipt effects; otherwise retain a conservative reservation and stop for reconciliation. Count full transaction gas even when fewer NFTs arrive. No unused gas or refund restores the acquisition count or submission count.

## Partial fills

Available-order batch fulfillment may skip listings that became unavailable. Each NFT in every possible accepted subset must independently satisfy its price and trait rules. A basket where a cheap item merely makes a more expensive item appear acceptable does not meet a per-NFT cap.

The owner must approve receiving fewer than the requested batch quantity. Without that approval, use a route with understood atomic behavior or present separately reviewed single-item purchases; do not promise that sequential transactions are atomic. After a verified partial fill, any approved continuation selects only the remaining quantity and reserves against the reduced budget. An unproven failure or inconsistent receipt stops automatic execution.

## Submission, restart and final evidence

Before broadcasting, durably store session identity, policy digest, transaction hash, nonce, intended token/order identities, maximum value/gas reservation, preparation time and submission-attempt state. Do not persist raw signed transactions, order signatures, wallet passwords, session tokens or authenticated endpoints. A crash after this record but before acknowledgement remains uncertain and must be reconciled, not assumed unsent.

This skill uses at most one automatic broadcast attempt per prepared transaction. Transport failures do not trigger a second send. Read-only receipt/status checks may retry within the approved limits and `Retry-After`; never start a second nonce while the first outcome is unknown. Recovery or replacement is a separate reviewed action accounting for the old transaction and budget.

Verify receipt hash, sender, destination, success status, canonical block and the participant's chosen confirmation policy. Match Seaport fills and ERC-721 transfers to the intended orders and recipient; check ownership before declaring success. A changed/reorganized receipt requires reconciliation. Save actual payments and `gasUsed * effectiveGasPrice`, confirmed unique token IDs and remaining limits. Do not infer success from API indexing, RPC acknowledgement or a transaction hash alone.

## Sources and validation scope

Technical sources checked December 14, 2026:

- [OpenSea marketplace skill](https://github.com/ProjectOpenSea/opensea-skill/blob/main/opensea-marketplace/SKILL.md): signing and transaction validation.
- [Marketplace API reference](https://github.com/ProjectOpenSea/opensea-skill/blob/main/opensea-marketplace/references/marketplace-api.md): order and fulfillment structures.
- [OpenSea CLI reference](https://github.com/ProjectOpenSea/opensea-cli/blob/main/docs/cli-reference.md): discovery and dry-run commands.
- [Get NFT](https://docs.opensea.io/reference/get_nft): indexed token metadata and ownership fields, cross-checked onchain where relevant.
- [Seaport documentation](https://github.com/ProjectOpenSea/seaport/blob/main/docs/SeaportDocumentation.md): fulfillment behavior and transfer routing.

The public skill is documentation derived from reviewed local tooling, not a release of those private runners or a claim that another agent can enforce these invariants automatically. Example arithmetic and package checks are offline; no live acquisition or unattended runner is executed to validate this publication.
