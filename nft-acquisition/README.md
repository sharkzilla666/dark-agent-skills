# NFT Acquisition

[All projects](../README.md) · [Agent skill](../skills/bounded-nft-acquisition/SKILL.md) · [Examples](../skills/bounded-nft-acquisition/references/examples.md) · [Execution requirements](../skills/bounded-nft-acquisition/references/execution.md)

Prepare capped NFT purchases, trait-based selection and bounded listing monitoring using an existing agent and approved executor. This project is a portable instruction package; it does not include a purchase engine or install Dark Intern's private runner.

## Get started

1. Read the skill and execution requirements to check whether your existing tools can enforce the requested limits.
2. Start with an example preview. State the collection, selection rule, quantity, prices, total budget, gas ceiling and expiry.
3. Review the concrete plan with the owner. Loading the skill or finding a listing does not authorize trading, signing or monitoring.

Install or load the complete `skills/bounded-nft-acquisition/` folder, keeping its references. Use your existing wallet provider and secret store. Scope is Ethereum ERC-721 fixed-price listings paid in native ETH; bids, minting, swaps and cross-chain routes are outside this skill.

## Why use this workflow?

This skill turns a repeated acquisition request into a portable reviewed policy: exact NFT/trait selection, per-item prices including fees, cumulative quantity and ETH spending, gas ceilings, a fixed execution window, and restart accounting. On demand it prepares a preview; after separate approval, a compatible executor may react to matching listings within those bounds. This removes repeated searches, per-purchase calculations and receipt bookkeeping while retaining owner review of the rules and unexpected outcomes.

OpenSea's web tools, standalone scripts and existing scheduled/event-driven bots can perform comparable purchases at the same underlying fees. The contribution here is reusable instructions and consistent approval/recovery requirements drawn from Dark Intern's workflow, not a new source of liquidity or a claim of better prices, faster fills or greater safety. Order payments, successful/reverted gas, API/RPC quotas, keeping an authorized foreground process awake and maintaining an executor remain costs. Prefer an existing tool when it already meets the owner's requirements.

The package is an instruction skill, not a runnable purchase engine. Live use requires executable checks at the signing boundary; a model's promise to obey a budget is insufficient. The source runners have narrower capabilities, so a participant must verify support for each requested deadline, filter and submission limit. Public examples use hypothetical numbers and a public collection contract, never credentials or real account snapshots. The publication does not run a trade or start a watcher.

Start with [Example 1: preview a capped sweep](../skills/bounded-nft-acquisition/references/examples.md#example-1-preview-a-capped-sweep). Other examples show a trait watch with separate approval, specific token IDs, and status after a partial fill/revert. They explicitly distinguish sample arithmetic from live quotes and preview from authorization.

## Project files

The canonical installable files remain in [skills/bounded-nft-acquisition/](../skills/bounded-nft-acquisition/). This directory is the project overview; it does not duplicate the skill or maintain another execution implementation. See [publication rules](../CONTRIBUTING.md) before contributing.
