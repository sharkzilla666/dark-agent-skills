# Homework 01: assignment

17 December 2026 | Review edition 2. 100 points.

[Original PDF](Assignment-01.pdf) · [Sample response](submission.md) · [Provenance and limitations](../README.md)

This is a readable copy of the pilot questions. Q01–Q09 use Solidity 0.8.17, London EVM, optimizer disabled; compile each separately. Starter code intentionally contains errors or missing bodies. Q10 uses its original historical source metadata.

## Q01. Counter declaration (4 points)

Repair syntax only. Keep count initialized to 7 and increment() adding one.

```solidity
// SPDX-License-Identifier: MIT
pragma solidity 0.8.17;
contract Exercise  {
    uint256 public count = 7 function increment() external  {
        count += 1;
    }
}
```

## Q02. Address-indexed balances (4 points)

Repair syntax only. set(v) changes only the caller’s stored value.

```solidity
// SPDX-License-Identifier: MIT
pragma solidity 0.8.17;
contract Exercise  {
    mapping(address -> uint256) public value;
    function set(uint256 v) external  {
        value[msg.sender]=v;
    }
}
```

## Q03. A pure arithmetic helper (4 points)

Repair syntax only. double(x) returns 2*x for uint64 input; keep the public ABI.

```solidity
// SPDX-License-Identifier: MIT
pragma solidity 0.8.17;
contract Exercise  {
    function double(uint64 x) external pure return (uint256)  {
        return uint256(x)*2;
    }
}
```

## Q04. Write full withdrawal (12 points)

Implement withdraw(). A caller with positive credit receives all of its credit once. Other users remain unaffected. Rejected payments must leave the original claim intact. Do not change deposit or the credit getter.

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
        /* TODO: implement this function body. */ revert("TODO");
    }
}
```

## Q05. Write an owner-controlled limit (12 points)

Implement setLimit(n). Only the deployer may change limit; accepted values are 1 through 1000 inclusive. Reject other callers and values without changing state. Initial limit is 10.

```solidity
// SPDX-License-Identifier: MIT
pragma solidity 0.8.17;
contract Exercise  {
    address public owner=msg.sender;
    uint256 public limit=10;
    function setLimit(uint256 n) external  {
        /* TODO: implement this function body. */ revert("TODO");
    }
}
```

## Q06. Repair a configuration setter (8 points)

Only the deployer may update fee; retain the inclusive maximum 100 and preserve state on rejection.

```solidity
// SPDX-License-Identifier: MIT
pragma solidity 0.8.17;
contract Exercise  {
    address public owner=msg.sender;
    uint256 public fee;
    function setFee(uint256 n) external  {
        require(n<=100);
        fee=n;
    }
}
```

## Q07. Repair a quantity record (8 points)

set accepts every uint256 and value must return it exactly, including values above 255. This is an unrestricted per-contract demonstration register.

```solidity
// SPDX-License-Identifier: MIT
pragma solidity 0.8.17;
contract Exercise  {
    uint8 public value;
    function set(uint256 n) external  {
        value=uint8(n);
    }
}
```

## Q08. Repair a state update declaration (8 points)

set must store a new value; read must remain a read-only getter. Preserve names and argument/return types; correct mutability as needed.

```solidity
// SPDX-License-Identifier: MIT
pragma solidity 0.8.17;
contract Exercise  {
    uint256 private value;
    function set(uint256 n) external view  {
        value=n;
    }
    function read() external view returns(uint256)  {
        return value;
    }
}
```

## Q09. Repair a plain-Ether deposit path (8 points)

Positive empty-calldata Ether calls must credit their sender, as must deposit(). Zero-value deposits and unknown nonempty calldata must revert. Add the required entry point without weakening these rules.

```solidity
// SPDX-License-Identifier: MIT
pragma solidity 0.8.17;
contract Exercise  {
    mapping(address=>uint256) public credit;
    function deposit() external payable  {
        require(msg.value>0);
        credit[msg.sender]+=msg.value;
    }
}
```

## Q10. Mainnet source audit (32 points)

Case `mr-3e8b`. Review the original source identified by the assigned manifest. The source archive and its metadata are provided through enrollment; this public example does not include that archive.

- **P1:** Completed swaps enforce the fee-adjusted reserve-product check for the stated token assumptions.
- **P2:** Callback execution cannot reenter locked reserve-changing functions of the same pair.
- **P3:** Minting and burning LP shares preserve the documented accounting and rounding behavior under explicit token assumptions.
- **P4:** Factory permissions and pair behavior are distinguished from router slippage checks, oracle use and arbitrary token behavior.

For each claim record PASS, FAIL or INCONCLUSIVE with exact source locations, assumptions and limits. For a finding, give preconditions, reachable path, expected/actual behavior, bounded impact, a correction and regression tests. Distinguish source analysis, proposed tests and executed tests. Include compiler/EVM settings, prior familiarity and any missing evidence. Use local tests, not live transactions. The current assigned task and grading policy govern real submissions.
