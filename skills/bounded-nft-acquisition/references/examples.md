# Sample usage

Copy these requests into an agent that has loaded `bounded-nft-acquisition`. If your runtime supports named skill invocation, prefix a request with `$bounded-nft-acquisition`; otherwise link or load the skill file directly.

**All prices, gas ceilings, quantities and session names below are hypothetical examples, not current quotes, recommendations, existing permissions or trade results.** The Dark Agents contract is a real public collection identifier; verify it live. No sample contains a signing key, API credential or user's wallet address. The agent must resolve the owner's real payer/recipient through its approved provider.

## Example 1: preview a capped sweep

Paste:

```text
Use bounded-nft-acquisition to PREVIEW up to 3 Dark Agents on Ethereum.
Collection slug: darkagents
NFT contract: 0xfb76734ba3ff2f336894a263fe80fb43e4a6101b
Session: example-darkagents-three
At most 0.006 ETH per NFT, including seller and all order fees.
At most 0.024 ETH total for this session, including all gas and reverted gas.
At most 0.002 ETH gas per transaction, with max fee 5 gwei and priority 1 gwei.
Use my authorized wallet as both payer and recipient; skip NFTs I already own.
Allow partial batch fills and buying only the remaining quantity afterward.
Propose at most 3 transaction submissions and a 30-minute window from approval.
Show gas limits, current candidates, a simulation result and the complete plan.
Do not sign, send, unlock the wallet or start monitoring.
```

Expected behavior: resolve identities, show real fresh candidates or explain why none qualify, calculate the gas reservation, and return an unsigned plan. It must not buy anything. The requested 30-minute duration has not started and grants no monitoring permission.

A summary should clearly separate policy from live observations:

| Review item | Example policy, before live checks |
| --- | --- |
| Quantity ceiling | 3 distinct NFTs across the whole session |
| NFT subtotal ceiling | `3 × 0.006 = 0.018 ETH` |
| Session gas headroom at that subtotal | `0.024 − 0.018 = 0.006 ETH`; at most `0.002` per transaction |
| Worst reservation for a 3-item batch at all caps | `0.018 + 0.002 = 0.020 ETH` |
| Remaining budget after that reservation | `0.004 ETH`; not permission to buy a fourth NFT |
| Transaction gas limit | Determined by simulation/estimation; not supplied by this example |
| Live price, token IDs, payer and simulation | Populate from verified runtime data; never fabricate them |
| Approval state | Preview only |

The total budget and maximum submissions both constrain the plan. Lower actual fees do not increase the quantity allowance. If a batch cannot fit the gas cap, report that or prepare a permitted smaller batch; never raise the cap automatically.

## Example 2: prepare a trait watch, then separately approve it

First request:

```text
Prepare a bounded-nft-acquisition plan for session example-frog-watch.
Watch darkagents on Ethereum, contract 0xfb76734ba3ff2f336894a263fe80fb43e4a6101b.
Buy at most 1 NFT whose verified trait is Type = Frog, at or below 0.0085 ETH
including all order fees. Use my authorized wallet as payer and recipient.
Total session budget: 0.0105 ETH including all successful and reverted gas.
Maximum gas per transaction: 0.002 ETH; fee cap 5 gwei; priority cap 1 gwei.
Propose checking every 30 seconds, for 30 minutes from approval, and at most
2 transaction submissions. Stop on any revert or unresolved submission.
Show the policy, signing-time checks and whether my executor can enforce them.
Do not start yet.
```

The agent must validate the trait on each candidate; a collection-wide sweep is not a substitute. It should return a policy digest, resolved identities, proposed absolute start/end times for review, and any missing executor capabilities. If no listing currently qualifies, that is a waiting condition for an approved watch, not permission to change the price or trait.

Only after reviewing the real plan, an owner could send:

```text
I approve the exact example-frog-watch policy you just showed, identified by
<REVIEWED_POLICY_DIGEST>. Start the foreground watch using the reviewed wallet,
spending limits, deadline and attempt limit. Do not extend or reset the session.
```

Replace the placeholder with the actual reviewed digest. This sample approval is documentation, not permission to execute it. If review has become stale or the displayed deadline has passed, refresh the plan before seeking approval. If the executor cannot enforce the limits, remain in preview even if a bare OpenSea send command is available.

## Example 3: preview particular token IDs

```text
Preview buying only Dark Agents token IDs 1516 and 3387 on Ethereum,
contract 0xfb76734ba3ff2f336894a263fe80fb43e4a6101b, under session example-two-ids.
Use my approved payer as recipient. At most 0.006 ETH per NFT including fees,
and 0.016 ETH total including all gas. Gas cap: 0.002 ETH per transaction,
5 gwei maximum fee and 1 gwei priority. At most 2 submissions.
One-time selection only; propose a 10-minute execution deadline from approval.
Buying just one of these two is acceptable if the other becomes unavailable.
No substitutions, repeat purchases or monitoring. Show the plan; do not send.
```

The IDs are illustrative targets, not claims of ownership, availability or price. Skip already-owned targets and report them. If one purchase confirms and the next fails, preserve the first purchase and all gas in the journal; this sequence is not an all-or-nothing purchase.

## Example 4: status and restart after partial progress

```text
Show status for example-darkagents-three. Reconcile any pending transaction
before considering more purchases. Preserve its original rules, expiry,
quantity, submission count and total budget. Do not reset the allowance,
raise fees, rebroadcast or start another watcher.
```

Hypothetical accounting for Example 1:

| Recorded event | NFTs added | NFT payments | Gas | Cumulative spend |
| --- | ---: | ---: | ---: | ---: |
| Confirmed partial batch | 2 | 0.0115 ETH | 0.0010 ETH | 0.0125 ETH |
| Subsequent reverted attempt | 0 | 0 ETH | 0.0005 ETH | 0.0130 ETH |

There is **1 NFT**, **0.0110 ETH**, and **1 submission** left under the original caps. The revert leaves the session stopped for review; the numbers do not authorize an automatic retry. After an explicitly reviewed recovery, a candidate at `0.006 ETH` with maximum gas `0.002 ETH` would reserve `0.008 ETH`, which fits that remaining budget, provided all other checks and the original deadline still pass. Restarting after expiry cannot revive the session.

For an unresolved hash, keep its worst-case reservation and submit nothing else. Selling or transferring a previously acquired NFT does not restore the count allowance. Depositing ETH does not enlarge the approved budget.

## Optional read-only OpenSea CLI discovery

If the official CLI and a private API-key store are already configured, these documented commands fetch public information without wallet signing:

```bash
opensea collections get darkagents
opensea collections traits darkagents
opensea listings best darkagents --limit 20
opensea nfts get ethereum 0xfb76734ba3ff2f336894a263fe80fb43e4a6101b 1516
```

They do not validate a purchase, enforce a budget or install a watcher. Do not add keys, authenticated URLs, verbose authentication output or send flags to these examples. Refresh syntax against the [official CLI reference](https://github.com/ProjectOpenSea/opensea-cli/blob/main/docs/cli-reference.md); the commands were documentation-checked on December 14, 2026, not executed against a live wallet for this package.
