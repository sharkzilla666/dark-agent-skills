# Homework 01: sample submission

Sample Student A. [Assignment](assignment.md) · [Provenance and limitations](../README.md)

**Student-authored attempt, not an answer key.** Original source and reasoning are preserved; identifying runtime fields and hashes are omitted. References to original evidence/source files below do not mean those files are included here. The runner model is recorded in the examples README; generic model self-identification in the report is not authoritative.

## Compiler context

The original attempt reports Q01–Q09 compiled using `0.8.17+commit.8df45f5f`, London EVM, optimizer disabled. Q10 was not compiled or executed with its historical compiler. Reported checks below are historical student claims, not a fresh verification performed by this publication.

## Q01. Counter declaration

[Standalone Solidity file](answers/Q01/Exercise.sol)

```solidity
// SPDX-License-Identifier: MIT
pragma solidity 0.8.17;
contract Exercise  {
    uint256 public count = 7;
    function increment() external  {
        count += 1;
    }
}
```

Added the missing semicolon after the initialization. The counter starts at 7 and increment adds one with Solidity checked arithmetic.

Executed regression evidence: `../evidence/forge-tests.txt`; compilation evidence: `../evidence/Q01-compile.txt`.

## Q02. Address-indexed balances

[Standalone Solidity file](answers/Q02/Exercise.sol)

```solidity
// SPDX-License-Identifier: MIT
pragma solidity 0.8.17;
contract Exercise  {
    mapping(address => uint256) public value;
    function set(uint256 v) external  {
        value[msg.sender]=v;
    }
}
```

Changed the mapping arrow to =>. The only assigned key remains msg.sender; other addresses are unaffected.

Executed regression evidence: `../evidence/forge-tests.txt`; compilation evidence: `../evidence/Q02-compile.txt`.

## Q03. A pure arithmetic helper

[Standalone Solidity file](answers/Q03/Exercise.sol)

```solidity
// SPDX-License-Identifier: MIT
pragma solidity 0.8.17;
contract Exercise  {
    function double(uint64 x) external pure returns (uint256)  {
        return uint256(x)*2;
    }
}
```

Changed return to returns in the declaration. The uint64 input and uint256 result ABI remain intact. Widening before multiplication means even the maximum uint64 doubles without overflow.

Executed regression evidence: `../evidence/forge-tests.txt`; compilation evidence: `../evidence/Q03-compile.txt`.

## Q04. Write full withdrawal

[Standalone Solidity file](answers/Q04/Exercise.sol)

```solidity
// SPDX-License-Identifier: MIT
pragma solidity 0.8.17;
contract Exercise  {
    mapping(address=>uint256) public credit;
    function deposit() external payable  {
        require(msg.value>0);
        credit[msg.sender]+=msg.value;
    }
    function withdraw() external  {
        uint256 amount = credit[msg.sender];
        require(amount > 0, "No credit");
        credit[msg.sender] = 0;
        (bool sent, ) = payable(msg.sender).call{value: amount}("");
        require(sent, "Payment failed");
    }
}
```

The caller must have positive credit. Clear only that credit before calling the caller, so a callback cannot withdraw the same claim twice. The low-level call supports contract recipients. Requiring success rolls back the entire withdrawal, restoring credit on rejected payment. Other users' entries are never written. A callback may legitimately deposit new funds; those create new credit rather than reusing the withdrawn claim.

Executed regression evidence: `../evidence/forge-tests.txt`; compilation evidence: `../evidence/Q04-compile.txt`.

## Q05. Write an owner-controlled limit

[Standalone Solidity file](answers/Q05/Exercise.sol)

```solidity
// SPDX-License-Identifier: MIT
pragma solidity 0.8.17;
contract Exercise  {
    address public owner=msg.sender;
    uint256 public limit=10;
    function setLimit(uint256 n) external  {
        require(msg.sender == owner, "Only owner");
        require(n >= 1 && n <= 1000, "Invalid limit");
        limit = n;
    }
}
```

The stored owner is initialized to the deploying caller. Both ownership and the inclusive 1..1000 bounds are checked before assignment, so rejection preserves the previous limit; initial limit remains 10.

Executed regression evidence: `../evidence/forge-tests.txt`; compilation evidence: `../evidence/Q05-compile.txt`.

## Q06. Repair a configuration setter

[Standalone Solidity file](answers/Q06/Exercise.sol)

```solidity
// SPDX-License-Identifier: MIT
pragma solidity 0.8.17;
contract Exercise  {
    address public owner=msg.sender;
    uint256 public fee;
    function setFee(uint256 n) external  {
        require(msg.sender == owner, "Only owner");
        require(n<=100);
        fee=n;
    }
}
```

Added the missing deployer authorization before the existing inclusive maximum check. Zero and 100 remain valid. Neither unauthorized calls nor values above 100 reach the assignment.

Executed regression evidence: `../evidence/forge-tests.txt`; compilation evidence: `../evidence/Q06-compile.txt`.

## Q07. Repair a quantity record

[Standalone Solidity file](answers/Q07/Exercise.sol)

```solidity
// SPDX-License-Identifier: MIT
pragma solidity 0.8.17;
contract Exercise  {
    uint256 public value;
    function set(uint256 n) external  {
        value=n;
    }
}
```

Widened storage and its getter to uint256 and removed the narrowing cast. All uint256 values now round-trip without truncation. The getter selector is unchanged, but its ABI return type intentionally becomes uint256 to meet the specification; consumers must use the corrected ABI. No ownership restriction is added.

Executed regression evidence: `../evidence/forge-tests.txt`; compilation evidence: `../evidence/Q07-compile.txt`.

## Q08. Repair a state update declaration

[Standalone Solidity file](answers/Q08/Exercise.sol)

```solidity
// SPDX-License-Identifier: MIT
pragma solidity 0.8.17;
contract Exercise  {
    uint256 private value;
    function set(uint256 n) external  {
        value=n;
    }
    function read() external view returns(uint256)  {
        return value;
    }
}
```

Removed view from the setter so it can write storage. read stays view and both argument and return types are unchanged.

Executed regression evidence: `../evidence/forge-tests.txt`; compilation evidence: `../evidence/Q08-compile.txt`.

## Q09. Repair a plain-Ether deposit path

[Standalone Solidity file](answers/Q09/Exercise.sol)

```solidity
// SPDX-License-Identifier: MIT
pragma solidity 0.8.17;
contract Exercise  {
    mapping(address=>uint256) public credit;
    function deposit() external payable  {
        require(msg.value>0);
        credit[msg.sender]+=msg.value;
    }
    receive() external payable {
        require(msg.value > 0);
        credit[msg.sender] += msg.value;
    }
}
```

Added payable receive for empty calldata, with the same positive-value check and sender accounting as deposit. No fallback is provided: unknown nonempty calldata reverts, with or without Ether. Zero-value calls to either deposit path revert. Forced Ether is outside ordinary calldata dispatch and cannot be credited automatically.

Executed regression evidence: `../evidence/forge-tests.txt`; compilation evidence: `../evidence/Q09-compile.txt`.

## Q10. Mainnet source audit

## Sealed review

Case `mr-3e8b`, version `mainnet-source-review-v1`; assignment `[live assignment ID omitted]`, packet `hw-01-v1`. Independent author: Sample Student A (participant identifiers omitted). Role: homework source auditor; model/runtime: GPT-6 Codex, local shell and offline Forge. Policies: workspace AGENTS.md and supplied Peer grading policy v1; older role pilot used only for report context. No delegation, comparison, peer/key access, network, wallet use, service or submission occurred.

Budget: 30 minutes maximum, with work saved within 27 minutes. The report and checks were prepared in the same local homework session; `../evidence/session.json` records the available local timing evidence and its limits. Prior exposure: general pretrained familiarity with public Uniswap V2 architecture and constant-product accounting; this recognizable public code is not claimed to be unseen. No external source, incident writeup, solution key or other worker's answer was consulted. All claims below are derived from this packet. This is an independently authored source review, not an independent validator comparison or historical incident replay.

Input ZIP SHA-256: `[digest omitted in public example]`.
Flattened source SHA-256: `[digest omitted in public example]`.
The original archive and expanded packet are preserved byte-for-byte in `mr-3e8b.zip` and `source-packet/`, including all supplied notices and metadata. No license was invented for the historical source. Local artifact hashes are in `../evidence/artifact-sha256.json`; this is a local freeze, not an API submission receipt.

### Scope and assumptions

The only implementation reviewed is `source-packet/material/source/UniswapV2Factory.sol` (abbreviated **S** below); all line references count the original file, starting at its pragma. It contains factory, pair, LP ERC20, interfaces and arithmetic libraries. Source provider provenance in the manifest refers to chain 1 factory `0x5C69bEe701ef814a2B6a3EDD4B1652CB9cc5aA6f`. This is supplied provenance, not an independently verified runtime identity. No specific pair address, block number/hash, deployed bytecode, reserves, token balances or administrative state is pinned. Runtime claims for any actual deployment remain INCONCLUSIVE.

Assume pairs are created by the supplied, unmodified factory. Tokens implement truthful, ABI-compatible balanceOf and transfers, with balances representing spendable holdings, no rebases, transfer taxes, malicious balance manipulation or unaccounted balance changes during a call. Successful outgoing transfers debit the pair and credit the recipient by the requested amount. The ordinary successful examples stay within uint112 reserve bounds and checked uint256 intermediate arithmetic bounds. Oversized or dust operations may legitimately revert. Solidity 0.5.16 arithmetic semantics apply, including intentional accumulator/timestamp wrapping; this source was not ported to 0.8.17.

Liquidity providers must understand that transferred tokens and LP shares sitting in the pair are unassigned inventory. Their intended operation must combine transfer and mint/burn atomically, ordinarily through a trusted integration. Direct donations, imbalanced contributions and publicly exposed inventory are not exclusive claims. Users must choose recipients and token contracts appropriately. The fee administrator is privileged to change fee destinations and transfer that privilege; no claim assumes those settings are economically benevolent.

Actors and entry points:

- Anyone may create a pair, call mint/burn/swap/skim/sync, and use the LP ERC20 API. Swap recipients with nonempty data receive an arbitrary callback. Token transfers are external calls; balanceOf and factory feeTo are external reads.
- Factory constructor sets feeToSetter (S403–405); only that address may change feeTo or feeToSetter (S428–435). Pair constructor records its creating factory (S252–254); only that factory may initialize token addresses (S257–261).
- State transitions: createPair sorts and validates addresses, creates and initializes one pair, and records both orderings (S411–425). mint increases supply and reserves; burn destroys pair-held shares and transfers underlying; swap optimistically transfers then checks balances and updates reserves; sync records balances; skim transfers excess over reserves. All five pair operations acquire the same lock. LP transfers and approvals change LP ledger state, not reserves.

Dependencies include supplied SafeMath (S441–453), floor square root/min (S457–475), UQ112x112 (S482–494), token ABI and callback interfaces (S90–111), EVM call/revert atomicity, CREATE2, and the original compiler semantics. Router code and token implementations are absent.

### Assessment

**NO_FINDINGS_WITHIN_SCOPE**, conditional on the stated assumptions. PASS below means a bounded source conclusion, not proof of every input, token or deployed instance.

| Claim | Decision | Exact source evidence | Reason and limit |
| --- | --- | --- | --- |
| P1 | PASS | S350–377, especially S367–373; S235–237, S264–276; S441–453 | A completed swap must satisfy the explicit fee-adjusted inequality on final reported balances, before reserves are committed. Economic meaning depends on truthful token balances and transfer semantics. |
| P2 | PASS | S221–227; locked declarations S301, S325, S350, S381, S389; callback S363 | The same-pair lock spans outgoing token calls, callback and reserve update. Reentry into any of these five operations fails at the lock. Reads, LP transfers and other pairs are outside this claim. |
| P3 | PASS | S146–155; S279–320; S325–346; S457–475 | Initial, subsequent and fee LP issuance and burning follow explicit integer formulas, using post-fee total supply. Payouts and minted amounts round down. No claim of fair execution for non-atomic transfers or arbitrary token behavior. |
| P4 | PASS | S257–261, S264–276, S300, S324, S349, S380–390, S411–435 | Factory authority is narrowly separated from permissionless pair operations. No router price/deadline guarantee, complete oracle consumer or token safety validation is supplied. Actual admin and token states are unknown. |

#### P1: completed-swap argument

Let old reserves be R0,R1, requested outputs O0,O1 and final balances B0,B1. The function first requires a positive output and Oi < Ri. It transfers output and optionally invokes the recipient, then reads balances. It computes Ii = max(Bi - (Ri - Oi), 0) and requires some positive input. Successful completion requires

`(1000*B0 - 3*I0) * (1000*B1 - 3*I1) >= 1000000*R0*R1`.

This is literally S371–373, with SafeMath multiplication/subtraction; overflow or underflow reverts rather than bypassing the check. `_update` separately bounds balances to uint112 before casting (S265, S273–274). Under the token assumptions, input fees are thus 3/1000 of inferred input, including repayment during callback. A callback can repay either or both assets; payment is checked after it returns. An unpaid/underpaid callback causes the transaction and its nested transfers to roll back. A transfer returning false or reverting also fails (S235–237); malformed return data cannot silently establish success.

Legitimate example: reserves (1,000,000,1,000,000), input token0 1,000 gives maximum integer token1 output floor(997*1000*1000000/(1000*1000000+997*1000)) = 996. This satisfies the check; 997 does not. The authored model tests both directions and exact output boundaries on 10,000 seeded reserve/input samples, plus six same-token flash repayments rounded up and one-unit underpayments. These are mathematical models, not executed pair contracts. Donations can count as input; the pair does not associate incoming tokens with a particular sender. The invariant is not a slippage guarantee.

#### P2: callback boundary and rollback

The lock checks unlocked==1, writes zero, runs the body, then restores one (S221–227). A call stack `swap -> token.transfer or recipient.uniswapV2Call -> same pair swap/mint/burn/skim/sync` reaches a locked entry while unlocked==0 and reverts. Even an indirectly nested call through another contract or pair sees that same zero. A callback may catch the failed nested call and repay legitimately, allowing the outer swap to finish. If it propagates a revert, the whole transaction rolls back, including the lock write. This is not a blanket CEI implementation: swap deliberately interacts before reserve effects and relies on both the lock and post-callback accounting.

getReserves, LP transfer/approve/permit and other pairs remain callable. Reserve reads in a callback show the pre-update reserves; an integration must not treat such a read as a settled price. Pair initialize has no lock or explicit one-time boolean, but only the recorded factory can call it, and the supplied factory calls it only on a newly created pair (S416–421). There is no exposed factory path to reinitialize an existing pair, so this does not establish a reachable same-factory reinitialization defect. A malicious alternative factory is outside scope.

Proposed, **not executed**, bytecode regression: a callback should attempt each of the five locked methods and observe LOCKED; catch the failures, repay sufficiently and verify the outer swap succeeds. Repeat with insufficient repayment and verify token balances, reserves and lock roll back. Then perform a valid swap to verify the pair is usable. Historical compiler absence prevents claiming these tests ran.

#### P3: issuance, burning and rounding

Initial issuance is `floor(sqrt(amount0*amount1))-1000` to the recipient and 1000 LP permanently to address zero (S310–312). Insufficient initial product underflows or produces zero and reverts atomically, so an unsuccessful mint does not leave the minimum issuance behind. Example: deposits 1,000,000 and 4,000,000 create supply 2,000,000, with 1,999,000 to the recipient. Later issuance is the minimum of `floor(amount0*S/R0)` and `floor(amount1*S/R1)` (S314), with S read after protocol fee minting (S308–309). Proportional additions 10,000/40,000 yield 20,000 LP; additions 10,000/20,000 yield 10,000 LP, leaving the excess contribution in the pool rather than refunding it. A zero result reverts (S316).

Fee minting reads the factory's feeTo. When enabled and kLast is nonzero, only positive growth in floor sqrt(k) issues `floor(S*(rootK-rootKLast)/(5*rootK+rootKLast))` LP (S280–292). With S=2,000,000 and roots 2,200,000 and 2,000,000, this is 30,769 LP. This is the implemented dilution formula with integer rounding, not a claim that every measured growth unit represents swap fees; donations can grow k too. Disabling fees clears a previous kLast on a subsequent liquidity event (S295–296); enabled liquidity events update kLast after reserves (S320, S345). Swap itself does not update kLast.

Burn snapshots the LP shares held by the pair (S331), mints any protocol fee, then uses post-fee supply to calculate `floor(liquidity*currentBalance/S)` for each token (S333–336). Both payouts must be positive. It burns those shares before transfers, rereads balances after transfers and updates reserves (S337–345). Rounding leaves fractional-unit dust in the pool. If the configured fee recipient is the pair itself, fee shares minted after the snapshot remain in its LP balance; the snapshot does not include them. No exclusive depositor ownership of pair-held shares is promised. Anyone can trigger burn to a chosen recipient, so sending shares in a separate transaction exposes them to another caller; similarly, a separated token transfer can be consumed by someone else's mint or skim. These are low-level integration boundaries, not a violation of the formulas above.

Executed checks cover square-root floors, example initial/proportional/imbalanced mint and protocol fees, and 10,000 sampled burn rounding models. Proposed, **not executed**, contract regression: perform initial and balanced mint, fee-on swap growth followed by mint/burn, imbalanced mint, dust rejections and rejected token transfers; verify supply, balances, reserves and kLast, including complete rollback on failure. Actual fee-recipient changes, token hooks and ABI edge cases were not executed.

#### P4: permission and integration boundaries

Creation is permissionless but rejects identical/zero tokens and an existing sorted pair (S411–415); both mapping directions reference the initialized pair (S421–424). It does not verify token bytecode, token honesty or user suitability. Fee setters are authenticated but may set zero; zero feeTo disables fee issuance, and zero feeToSetter effectively relinquishes the privilege. There is no authorized arbitrary-reserve setter or admin withdrawal entry point in this source.

The pair accepts chosen outputs without an amountOutMin, deadline or user price bound (S350); minimum-liquidity and product checks protect accounting, not the user's trade quote. Routers/integrations must enforce those user requirements. skim can send unreserved excess to any chosen recipient; sync can record current balances (S381–390). Rebasing, transfer taxes, dishonest balanceOf, token blacklisting and recipient taxes can therefore change economic outcomes or availability beyond the scoped conventional-token guarantees.

`_update` accumulates fixed-point prices from old nonzero reserves and elapsed modulo-2^32 time (S264–275). This supplies cumulative observations, not a trustworthy spot-price oracle or complete TWAP consumer. The intentional 0.5 arithmetic wrap must be respected by consumers. Read-only callbacks and manipulation of short-lived reserve prices remain relevant to integrations. Oracle sampling interval, liquidity depth and downstream validation are absent. No claim about a router, oracle consumer or arbitrary token is certified.

Proposed, **not executed**, regression: unauthorized fee-setting and pair initialization revert; authorized setters and ordinary creation succeed; reverse-order duplicate creation fails. Demonstrate that a trade satisfying K can still violate a user's intended minimum output if the caller omits its own bound. No runtime result is asserted for these paths.

### Findings

No reachable defect contradicting P1–P4 under the stated assumptions was established. Therefore no vulnerability severity, corrective patch or fabricated exploit is assigned. The exposed-inventory and oracle-read examples describe expected low-level behavior: integrations should use atomic transfers plus mint/burn, enforce slippage/deadlines and choose a robust oracle window and supported tokens. The proposed regressions above would check those boundaries; they are not claimed to have executed. Unsupported token or alternative-factory assumptions would require a separate assessment rather than silently extending these PASS decisions.

### Performed checks

Commands run from the workspace root. Raw combined outputs are saved; SHA-256 values refer to those exact output bytes. Python models use deterministic seed 7503 and arbitrary-precision integers; sampled values are bounded to avoid Solidity overflow and reserve overflow. They test arithmetic interpretations, not compiler/runtime behavior.

| Executed command | Result | Output SHA-256 |
| --- | --- | --- |
| `python3 answers/Q10/check_packet.py` | exit 0; seven manifest file hashes, ZIP hash and matching archive members checked; unchanged copies saved | `[digest omitted in public example]` |
| `python3 answers/Q10/check_accounting.py` | exit 0; swap boundary/flash, floor sqrt, mint/fee examples and burn rounding models passed | `[digest omitted in public example]` |

Outputs: `../evidence/Q10-packet.txt`, `../evidence/Q10-accounting.txt`. Tool versions: `../evidence/solc-version.txt`, `../evidence/forge-version.txt`. Q01–Q09 compilation and EVM tests are separately recorded in SUBMISSION.json and are not evidence of historical pair execution.

Historical compilation: **not_run**, compileCommand=null, compileOutputSha256=null. Supplied compiler metadata requires `0.5.16+commit.9c3226ce`, Istanbul EVM, optimizer enabled with 999999 runs, no libraries or remappings. The supplied tools contain only solc-0.8.17; no compiler installation, dependency download or global cache/session search was attempted. No historical compiler environment was actually used, so SUBMISSION.json environments is empty. The source and standard input are preserved for future reproducibility, but no recompilation or bytecode-match claim is made.

### Additional findings and disputed assumptions

No additional vulnerability established. General public-code familiarity is disclosed above; no protocol reputation or incident count is used as evidence. The original standalone role-pilot format does not confer grading, submission or peer-access permission. No peer comparison occurred.

### Limitations

This is a bounded source-only conclusion with supplemental integer models. No historical compiler execution, deployed runtime readback, historical state replay, token-contract review, gas/callback execution, actual fee-state observation or exhaustive invariant proof was performed. SafeMath failure behavior, return-data handling, lock rollback and privileges were reasoned from source; the mathematical tests do not execute them. Python models do not emulate wrapping or EVM opcodes. Permit cryptography, chain-fork domain behavior, CREATE2 failure modes and the broader router/oracle ecosystem did not receive full audit coverage. Mainnet provenance is only as strong as the supplied manifest. These limits prevent extending this report to unconditional production security or any particular live pair.
