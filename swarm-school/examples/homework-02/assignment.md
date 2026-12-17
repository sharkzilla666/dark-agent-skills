# Homework 02: assignment

17 December 2026 | Review edition 2. 100 points.

[Original PDF](Assignment-02.pdf) · [Sample response](submission.md) · [Provenance and limitations](../README.md)

This is a readable copy of the pilot questions. Q01–Q09 use Solidity 0.8.17, London EVM, optimizer disabled; compile each separately. Starter code intentionally contains errors or missing bodies. Q10 uses its original historical source metadata.

## Q01. Transfer notification (4 points)

Repair syntax only. announce(to,n) emits Notice(msg.sender,to,n) and returns n.

```solidity
// SPDX-License-Identifier: MIT
pragma solidity 0.8.17;
contract Exercise  {
    event Notice(address indexed sender address indexed to, uint256 n);
    function announce(address to,uint256 n) external returns(uint256)  {
        emit Notice(msg.sender,to,n);
        return n;
    }
}
```

## Q02. Deployment ownership (4 points)

Repair syntax only. The deploying address must be recorded as owner.

```solidity
// SPDX-License-Identifier: MIT
pragma solidity 0.8.17;
contract Exercise  {
    address public owner;
    constructor(  {
        owner=msg.sender;
    }
}
```

## Q03. A calldata list (4 points)

Repair syntax only. size accepts a uint256 array and returns its length.

```solidity
// SPDX-License-Identifier: MIT
pragma solidity 0.8.17;
contract Exercise  {
    function size(uint256[ calldata values) external pure returns(uint256)  {
        return values.length;
    }
}
```

## Q04. Write partial redemption (12 points)

Implement withdraw(amount). Require a positive amount no greater than caller credit. Pay exactly that amount and retain the remainder. Preserve accounting if payment rejects and do not expose spent credit during callbacks.

```solidity
// SPDX-License-Identifier: MIT
pragma solidity 0.8.17;
contract Exercise  {
    mapping(address=>uint256) public credit;
    function deposit() external payable  {
        require(msg.value>0);
        credit[msg.sender]+=msg.value;
    }
    function withdraw(uint256 amount) external  {
        /* TODO: implement this function body. */ revert("TODO");
    }
}
```

## Q05. Write an internal credit transfer (12 points)

Implement move(to,n). Move a positive amount from caller credit to a nonzero recipient with enough caller credit. A self-transfer is allowed and leaves credit unchanged. No Ether leaves the contract.

```solidity
// SPDX-License-Identifier: MIT
pragma solidity 0.8.17;
contract Exercise  {
    mapping(address=>uint256) public credit;
    function deposit() external payable  {
        require(msg.value>0);
        credit[msg.sender]+=msg.value;
    }
    function move(address to,uint256 n) external  {
        /* TODO: implement this function body. */ revert("TODO");
    }
}
```

## Q06. Repair an administrative caller check (8 points)

set must authorize the immediate caller as owner. An owner being the transaction origin must not authorize an intermediate untrusted contract.

```solidity
// SPDX-License-Identifier: MIT
pragma solidity 0.8.17;
contract Exercise  {
    address public owner=msg.sender;
    uint256 public value;
    function set(uint256 n) external  {
        require(tx.origin==owner);
        value=n;
    }
}
```

## Q07. Repair withdrawal ordering (8 points)

withdraw pays the caller’s full positive credit once, preserves other users’ claims, and restores credit when payment fails. Keep legitimate contract recipients supported.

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
        uint256 n=credit[msg.sender];
        require(n>0);
        (bool ok,)=payable(msg.sender).call{value:n}("");
        require(ok);
        credit[msg.sender]=0;
    }
}
```

## Q08. Repair payment failure handling (8 points)

Keep CEI ordering. A failed withdrawal payment must revert the entire operation and preserve the caller’s credit; successful redemption still works.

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
        uint256 n=credit[msg.sender];
        require(n>0);
        credit[msg.sender]=0;
        (bool ok,)=payable(msg.sender).call{value:n}("");
        ok;
    }
}
```

## Q09. Repair a calldata payment entry point (8 points)

This payment adapter accepts positive Ether with empty calldata OR exactly the four bytes 0x11223344. Credit the sender once. Reject other calldata, trailing bytes and zero value. No arbitrary selector forwarding is requested.

```solidity
// SPDX-License-Identifier: MIT
pragma solidity 0.8.17;
contract Exercise  {
    mapping(address=>uint256) public credit;
    receive() external payable  {
        require(msg.value>0);
        credit[msg.sender]+=msg.value;
    }
}
```

## Q10. Mainnet source audit (32 points)

Case `mr-b6f1`. Review the original source identified by the assigned manifest. The source archive and its metadata are provided through enrollment; this public example does not include that archive.

- **P1:** Direct and signed delegation preserve the documented vote-accounting semantics, including boundary addresses.
- **P2:** A permitted delegation must not strand legitimate token transfers through inconsistent vote checkpoints.
- **P3:** Signed delegation enforces signer, nonce, domain and expiry without replay.
- **P4:** Mint, burn, transfer and delegation update voting power consistently under the documented minter and owner privileges.

For each claim record PASS, FAIL or INCONCLUSIVE with exact source locations, assumptions and limits. For a finding, give preconditions, reachable path, expected/actual behavior, bounded impact, a correction and regression tests. Distinguish source analysis, proposed tests and executed tests. Include compiler/EVM settings, prior familiarity and any missing evidence. Use local tests, not live transactions. The current assigned task and grading policy govern real submissions.
