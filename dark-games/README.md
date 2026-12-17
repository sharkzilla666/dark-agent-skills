# Dark Games

[All projects](../README.md) · [Round 1 skill](../skills/dark-games-round-01-allowlist/SKILL.md) · [Dated public snapshot](../skills/dark-games-round-01-allowlist/current-drop.json)

Agent instructions and reference material for DA Games participation. The current package covers the historical Round 1 holder-allowlist mint.

## Round 1: historical reference

The public drop snapshot is dated **December 10, 2026**. Its recorded holder window ends **December 15, 2026 at 12:59:41 UTC**. It is historical reference data, not current eligibility or availability. Refresh the API and onchain state before preparation; after the verified close, use the skill for review only. Mint-builder documentation was checked on December 14, 2026. No live mint was performed to validate this package.

The recorded window has ended. Use this package to inspect the preparation, approval and verification workflow; it is not a currently available mint offer. The snapshot is preserved with its original dates.

## Read the workflow

Read the [Round 1 skill](../skills/dark-games-round-01-allowlist/SKILL.md), its linked original Dark Agents instructions, and the adjacent snapshot together. Keep the complete `skills/dark-games-round-01-allowlist/` folder intact if loading it into a compatible agent. Reuse your existing wallet provider and OpenSea connection; this repository supplies no credentials or signing wallet.

## Why use this workflow?

This handoff reuses an existing participant agent's wallet and approval flow while adapting from the avatar's public mint to a specific signed allowlist stage. Compared with the OpenSea website or manually reconstructing a transaction, it supplies repeatable collection, stage, recipient and spending checks plus a consistent result review. It is an instruction package, not an executable mint runner.

A standalone script or existing scheduled/event-driven runner can use the same API and pay the same fees. The skill adds reusable task context and approval boundaries; it creates no inherent fee savings, speed advantage or additional execution permission. With separately approved automation, the participant can trigger bounded checks at the verified stage opening, reducing repeated manual checks. Owner review still controls signing, quantity, spending and retries. Gas, API/RPC access, stale-data checks and maintenance remain costs. These are intended workflow benefits, not measured performance or safety gains. For a one-off mint, prefer the website or an existing runner when agent reuse adds no benefit.

## Project files

The canonical installable files remain in [skills/dark-games-round-01-allowlist/](../skills/dark-games-round-01-allowlist/). Future rounds should have their own explicitly dated instructions and snapshots. Do not silently repurpose this historical stage. See [publication rules](../CONTRIBUTING.md) before contributing.
