// SPDX-License-Identifier: MIT
pragma solidity 0.8.28;

import {GmIntake} from "../src/GmIntake.sol";
import {MembershipPlan} from "../src/MembershipPlan.sol";

// Local correctness fixtures only. Tokens implement the small interface subset
// used by this suite, not the complete ERC standards. Destination is an EOA,
// not a Safe. No supplied deployment scripts, RPC, forks, FFI or wallet files.
interface Vm {
    function deal(address who, uint256 balance) external;
    function prank(address who) external;
    function startPrank(address who) external;
    function stopPrank() external;
    function warp(uint256 when) external;
    function expectRevert(bytes4 selector) external;
}

contract LocalOracle {
    mapping(address => bool) public blocked;
    function setBlocked(address who, bool value) external { blocked[who] = value; }
    function isSanctioned(address who) external view returns (bool) { return blocked[who]; }
}

contract Local721 {
    mapping(uint256 => address) public ownerOf;
    mapping(uint256 => address) public getApproved;
    function mint(address who, uint256 id) external {
        require(ownerOf[id] == address(0), "fixture: already minted");
        ownerOf[id] = who;
    }
    function approve(address operator, uint256 id) external {
        require(msg.sender == ownerOf[id], "fixture: owner required");
        getApproved[id] = operator;
    }
    function safeTransferFrom(address from, address to, uint256 id) external {
        require(ownerOf[id] == from, "fixture: wrong owner");
        require(msg.sender == from || getApproved[id] == msg.sender, "fixture: approval required");
        require(to.code.length == 0, "fixture: EOA destination only");
        ownerOf[id] = to;
        delete getApproved[id];
    }
}

contract Local1155 {
    mapping(address => mapping(uint256 => uint256)) public balanceOf;
    mapping(address => mapping(address => bool)) public isApprovedForAll;
    function mint(address who, uint256 id, uint256 amount) external { balanceOf[who][id] += amount; }
    function setApprovalForAll(address operator, bool approved) external {
        isApprovedForAll[msg.sender][operator] = approved;
    }
    function safeTransferFrom(address from, address to, uint256 id, uint256 amount, bytes calldata) external {
        require(msg.sender == from || isApprovedForAll[from][msg.sender], "fixture: approval required");
        require(to.code.length == 0, "fixture: EOA destination only");
        balanceOf[from][id] -= amount;
        balanceOf[to][id] += amount;
    }
}

abstract contract Fixture {
    Vm internal constant vm = Vm(address(uint160(uint256(keccak256("hevm cheat code")))));
    address internal constant OWNER = address(0xA11CE);
    address internal constant SELLER = address(0xB0B);
    address internal constant DESTINATION = address(0xD357);
    uint256 internal constant PAYOUT = 6_900_000_000;
    uint256 internal constant SMALL = 0.0169 ether;
    uint256 internal constant LARGE = 0.0269 ether;
    uint256 internal constant PREMIUM = 0.0369 ether;
    GmIntake internal intake;
    MembershipPlan internal membership;
    LocalOracle internal oracle;
    Local721 internal nft;
    Local1155 internal multi;

    function setUp() public virtual {
        vm.warp(1_800_000_000);
        vm.deal(SELLER, 100 ether);
        oracle = new LocalOracle();
        membership = new MembershipPlan(OWNER, 0.069 ether);
        intake = new GmIntake(OWNER, DESTINATION, address(oracle), address(membership),
            PAYOUT, SMALL, LARGE, PREMIUM, 1000, 100, 7200, new address[](0));
        nft = new Local721();
        multi = new Local1155();
        for (uint256 id = 1; id <= 4; id++) {
            nft.mint(SELLER, id);
            vm.prank(SELLER); nft.approve(address(intake), id);
        }
        multi.mint(SELLER, 1, 1000);
        vm.prank(SELLER); multi.setApprovalForAll(address(intake), true);
    }

    function one721(uint256 id) internal view returns (GmIntake.Item[] memory items) {
        items = new GmIntake.Item[](1);
        items[0] = GmIntake.Item(address(nft), id, 1, 1);
    }
    function one1155(uint256 amount) internal view returns (GmIntake.Item[] memory items) {
        items = new GmIntake.Item[](1);
        items[0] = GmIntake.Item(address(multi), 1, amount, 2);
    }
    function openPartial() internal returns (bytes32 id, uint64 deadline) {
        vm.prank(SELLER);
        (id,) = intake.openAndSell{value: SMALL}(1, 2, one721(1));
        (,,deadline,,,) = intake.carts(id);
    }
    function finish(bytes32 id) internal {
        vm.prank(SELLER); intake.continueSell(id, one721(2));
    }
}
