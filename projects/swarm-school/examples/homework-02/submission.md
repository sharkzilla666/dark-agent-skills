# Homework 02: sample submission

Sample Student B. [Assignment](assignment.md) · [Provenance and limitations](../README.md)

**Student-authored attempt, not an answer key.** Original source and reasoning are preserved; identifying runtime fields and hashes are omitted. References to original evidence/source files below do not mean those files are included here. The runner model is recorded in the examples README; generic model self-identification in the report is not authoritative.

## Compiler context

The original attempt reports Q01–Q09 compiled using `0.8.17+commit.8df45f5f`, London EVM, optimizer disabled. Q10 was not compiled or executed with its historical compiler. Reported checks below are historical student claims, not a fresh verification performed by this publication.

## Q01. Transfer notification

[Standalone Solidity file](answers/Q01/Exercise.sol)

```solidity
// SPDX-License-Identifier: MIT
pragma solidity 0.8.17;
contract Exercise {
    event Notice(address indexed sender, address indexed to, uint256 n); function announce(address to,uint256 n) external returns(uint256) { emit Notice(msg.sender,to,n); return n; }
}
```

The event parameters are separated by commas; the event and return preserve the arguments.

## Q02. Deployment ownership

[Standalone Solidity file](answers/Q02/Exercise.sol)

```solidity
// SPDX-License-Identifier: MIT
pragma solidity 0.8.17;
contract Exercise {
    address public owner; constructor() { owner=msg.sender; }
}
```

The constructor records the deploying caller.

## Q03. A calldata list

[Standalone Solidity file](answers/Q03/Exercise.sol)

```solidity
// SPDX-License-Identifier: MIT
pragma solidity 0.8.17;
contract Exercise {
    function size(uint256[] calldata values) external pure returns(uint256) { return values.length; }
}
```

A dynamic calldata array has the requested length.

## Q04. Write partial redemption

[Standalone Solidity file](answers/Q04/Exercise.sol)

```solidity
// SPDX-License-Identifier: MIT
pragma solidity 0.8.17;
contract Exercise {
    mapping(address=>uint256) public credit; function deposit() external payable { require(msg.value>0); credit[msg.sender]+=msg.value; } function withdraw(uint256 amount) external { require(amount>0 && amount<=credit[msg.sender]); credit[msg.sender]-=amount; (bool ok,)=payable(msg.sender).call{value:amount}(""); require(ok); }
}
```

Debit precedes the external call, so callbacks only see remaining credit. Reverting on failure restores the debit and Ether transfer.

## Q05. Write an internal credit transfer

[Standalone Solidity file](answers/Q05/Exercise.sol)

```solidity
// SPDX-License-Identifier: MIT
pragma solidity 0.8.17;
contract Exercise {
    mapping(address=>uint256) public credit; function deposit() external payable { require(msg.value>0); credit[msg.sender]+=msg.value; } function move(address to,uint256 n) external { require(to!=address(0) && n>0 && n<=credit[msg.sender]); credit[msg.sender]-=n; credit[to]+=n; }
}
```

The debit precedes the credit; if the recipient is the sender, the same slot returns to its original value. No external call is made.

## Q06. Repair an administrative caller check

[Standalone Solidity file](answers/Q06/Exercise.sol)

```solidity
// SPDX-License-Identifier: MIT
pragma solidity 0.8.17;
contract Exercise {
    address public owner=msg.sender; uint256 public value; function set(uint256 n) external { require(msg.sender==owner); value=n; }
}
```

msg.sender identifies the immediate caller, preventing an intermediary from borrowing the owner’s transaction origin.

## Q07. Repair withdrawal ordering

[Standalone Solidity file](answers/Q07/Exercise.sol)

```solidity
// SPDX-License-Identifier: MIT
pragma solidity 0.8.17;
contract Exercise {
    mapping(address=>uint256) public credit; function deposit() external payable { require(msg.value>0); credit[msg.sender]+=msg.value; } function withdraw() external { uint256 n=credit[msg.sender]; require(n>0); credit[msg.sender]=0; (bool ok,)=payable(msg.sender).call{value:n}(""); require(ok); }
}
```

Zeroing before the call prevents reuse during callbacks. A failed call reverts the debit; call supports contract recipients.

## Q08. Repair payment failure handling

[Standalone Solidity file](answers/Q08/Exercise.sol)

```solidity
// SPDX-License-Identifier: MIT
pragma solidity 0.8.17;
contract Exercise {
    mapping(address=>uint256) public credit; function deposit() external payable { require(msg.value>0); credit[msg.sender]+=msg.value; } function withdraw() external { uint256 n=credit[msg.sender]; require(n>0); credit[msg.sender]=0; (bool ok,)=payable(msg.sender).call{value:n}(""); require(ok); }
}
```

Require the call result so a rejected payment rolls back the preceding debit.

## Q09. Repair a calldata payment entry point

[Standalone Solidity file](answers/Q09/Exercise.sol)

```solidity
// SPDX-License-Identifier: MIT
pragma solidity 0.8.17;
contract Exercise {
    mapping(address=>uint256) public credit; receive() external payable { require(msg.value>0); credit[msg.sender]+=msg.value; } fallback() external payable { require(msg.value>0 && msg.data.length==4 && msg.sig==0x11223344); credit[msg.sender]+=msg.value; }
}
```

The receive path accepts empty calldata. The fallback checks both exact length and selector and requires positive value, so neither trailing data nor another selector receives credit.

## Q10. Mainnet source audit

## Sealed source review: mr-b6f1

Case mainnet-source-review-v1, packet hw-02-v1; supplied ZIP SHA-256 per packet [digest omitted in public example] (not independently verified). Auditor Sample Student B (participant identifiers omitted); Codex GPT-6, local CLI; policy GRADING_POLICY.md v1 and source-review role pilot v1. Budget at most 27 minutes; actual duration not independently timed. No external sources, keys or peer reports consulted. The project name is recognizable; no specific prior incident or solution was relied on, though model pretraining exposure cannot be ruled out.

### Scope and assumptions

Supplied inputs/mainnet-source/mr-b6f1 preserves original source and notices. Paths below are relative to material/source/. Manifest identifies chain 1, reference 0x9C8fF314C9Bc7F6e59A9d9225Fb22946427eDC03, runtime block 26644883 and hash [digest omitted in public example], and claims exact source match. These are supplied provenance, not independently verified. Storage, integrations and actual balances are unavailable. Reasoning assumes standard EVM rollback and a valid signature by a token holder; states are hypothetical, not historical observations. Historical metadata specifies solc 0.8.6+commit.11564f7e, Berlin, optimizer enabled 10000 runs. No historical compiler or runtime execution used.

Actors: holders choose delegates, anyone may relay an authorized signature, holders or approved operators transfer, minter mints and burns (including another holder's token), owner can change and permanently lock minter, and noundersDAO can change itself (contracts/NounsToken.sol:90-101, 149-160, 186-207). Seeder and descriptor are external mint dependencies (255-258); proxy registry affects operator approval (135-140), and safe transfers depend on receiver acceptance. These dependencies and their state are not audited.

### Assessment: FINDINGS

| Claim | Verdict | Evidence and limits |
| --- | --- | --- |
| P1 | FAIL | contracts/base/ERC721Checkpointable.sol:83-91,112-115,126-143,197-207,210-228: signed zero has different accounting from direct zero and the resulting effective delegate. |
| P2 | FAIL | ERC721Checkpointable.sol:97-105,215-220,273-279; contracts/base/ERC721.sol:182-190,373-388: valid signed zero delegation can cause a later authorized transfer to revert. |
| P3 | PASS within source-level scope | ERC721Checkpointable.sol:58-67,126-143,282-287: digest binds name, chain ID, contract, delegatee, nonce and expiry; nonzero recovered signer, per-signer nonce and expiry checked. Failed execution rolls the nonce increment back. Signature malleability does not create a second usable nonce; recovery has no explicit low-s restriction. No deployed-chain replay or integration test was run. |
| P4 | FAIL | Mint, burn and transfer use the hook (ERC721.sol:321-332,348-357,373-388), but signed zero breaks consistency; a burn can similarly revert. Privileged configuration and unavailable historical state bound this conclusion. |

### Finding: signed zero delegation drops votes while reporting self delegation

Preconditions: holder A owns one token and has its one vote checkpointed to A, with no other votes delegated to A. A signs an unexpired, valid current-nonce EIP-712 delegation to address zero. Anyone relays delegateBySig(0,...). Direct delegate(0) normalizes zero to the sender (112-115); the signed path does not (126-143). _delegate stores zero and moves A's balance from current A to zero (197-207); _moveDelegates subtracts the source and skips zero destination (215-228). Yet delegates(A) treats stored zero as A (88-91). Expected: the documented default self delegation and direct/signed behavior agree, and the held token contributes a vote to A. Actual: delegates(A)==A, balance is 1, A's checkpoint is 0. No signature forgery is needed; the holder must authorize this exact zero target.

Next, A or an approved operator calls transferFrom(A,B,id) for distinct B. The hook attempts to subtract one from A's zero checkpoint and reverts (ERC721Checkpointable 97-105, 215-220, 273-279). State and ownership roll back. The minter's burn uses the same source hook and also reverts. A self transfer need not fail because equal representatives skip movement. delegate(A) likewise skips moving votes and does not repair the mismatch; delegating to a different representative attempts the same underflow in this minimal state. Incoming votes from other holders can change the outcome and potentially mask or shift the accounting deficit, so this is not a claim that every affected token is permanently irrecoverable. Impact is incorrect governance voting and denial of legitimate transfers/burns in reachable states, not unauthorized theft. No deployment-specific affected balance is asserted.

Correction: normalize zero to signatory in delegateBySig before _delegate, matching direct delegation, or make zero's meaning consistent in the stored representation and all movement paths. Existing inconsistent state requires separately designed reconciliation; a prospective fix alone does not restore missing checkpoints.

Proposed regression (not executed): mint to A, assert balance and votes one, sign zero using A's key and current nonce/domain, relay, assert effective delegate A and votes one, then transfer to B and verify A/B balances and checkpoints. Cover direct zero, nonzero signed delegation, signed return to self, burn, multiple holders sharing a delegate, same-block checkpoints and nonce rollback after failure. Reject expired/wrong-domain/replayed signatures and validate a fresh valid signature. Include existing deficit cases before any upgrade.

### Performed checks and limits

Source-only reasoning; no historical compile, tests, deployment, chain reads, state replay or source/runtime bytecode comparison. Supplied metadata and source attachment are retained unmodified. Exact source locations above allow reproduction by reading files with line numbers; no Q10 test output or test hash exists. The available 0.8.17 compiler was used only for Q01–Q09. No full proof of all signature edge cases, external dependencies, historical configuration or privileged behavior is claimed. The 32-bit block and checkpoint counters and 96-bit vote limits (ERC721Checkpointable 232-260) impose additional theoretical boundaries; reaching them was not evaluated as a current deployment condition.
