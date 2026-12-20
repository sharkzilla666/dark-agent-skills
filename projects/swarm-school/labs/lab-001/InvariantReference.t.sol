// SPDX-License-Identifier: MIT
pragma solidity 0.8.28;

/*
 * Swarm School synthetic correctness reference. No Sepolia contract is used.
 * Compile with Solidity 0.8.28 and EVM Cancun. No imports, RPC, FFI or assets.
 * This is not an audit test of 0xc69DBE9492Fe1A29581Ad8CeCebe3a59cf47D299.
 * Adapt properties only after the real specification and source are verified.
 */
contract SwarmLabReferenceState {
    enum Phase { Idle, Active, Complete }
    Phase public phase;
    uint256 public submitted;
    uint256 public queued;
    uint256 public processed;
    uint256 public policyLimit = 100;
    uint256 public approvedUnits;

    function start() external {
        require(phase == Phase.Idle, "wrong state");
        phase = Phase.Active;
    }

    function enqueue(uint8 amount) external {
        require(phase == Phase.Active && submitted + amount <= 10000, "outside scope");
        submitted += amount;
        queued += amount;
    }

    function process(uint8 amount) external {
        require(phase == Phase.Active && amount <= queued, "outside scope");
        queued -= amount;
        processed += amount;
    }

    function approveUnits(uint8 amount) external {
        require(phase == Phase.Active && amount <= policyLimit, "outside scope");
        approvedUnits = amount;
    }

    function reduceApproval(uint8 amount) external {
        require(amount <= approvedUnits, "outside scope");
        approvedUnits -= amount;
    }

    function finish() external {
        require(phase == Phase.Active && queued == 0, "unfinished work");
        approvedUnits = 0;
        phase = Phase.Complete;
    }
}

contract SwarmLabReferenceInvariantTest {
    SwarmLabReferenceState private model;
    address[] private targets;

    function setUp() public {
        model = new SwarmLabReferenceState();
        targets.push(address(model));
    }

    // Standard Foundry invariant target selector; no forge-std dependency.
    function targetContracts() public view returns (address[] memory) {
        return targets;
    }

    function invariant_StateAndCompletionAreDefined() public view {
        require(uint256(model.phase()) <= 2, "undefined phase");
        if (model.phase() == SwarmLabReferenceState.Phase.Complete) {
            require(model.queued() == 0 && model.approvedUnits() == 0, "incomplete cleanup");
        }
    }

    function invariant_AccountingIsConsistent() public view {
        require(model.submitted() == model.queued() + model.processed(), "counter mismatch");
        require(model.submitted() <= 10000, "capacity exceeded");
    }

    function invariant_ApprovalStaysWithinPolicy() public view {
        require(model.approvedUnits() <= model.policyLimit(), "permission exceeds policy");
    }
}
