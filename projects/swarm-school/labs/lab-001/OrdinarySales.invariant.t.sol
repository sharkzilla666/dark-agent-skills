// SPDX-License-Identifier: MIT
pragma solidity 0.8.28;
import {Fixture, GmIntake, Local1155} from "./Fixture.sol";

// A deliberately narrow normal-operation model: one seller, compliant fixture
// token, EOA destination, unchanged policies, and a complete cart per action.
// It is not an arbitrary-call, hostile-token or reentrancy campaign.
contract OrdinarySalesHandler {
    GmIntake public immutable intake;
    Local1155 public immutable token;
    address public immutable destination;
    uint256 public successfulCarts;
    uint256 public deliveredUnits;
    uint256 public feesPaid;
    uint256 public payoutsReceived;
    uint256 public receipts;

    constructor(GmIntake intake_, Local1155 token_) {
        intake = intake_; token = token_; destination = intake_.destination();
        token_.setApprovalForAll(address(intake_), true);
    }
    receive() external payable { payoutsReceived += msg.value; }

    function completeOrdinaryCart(uint16 unitsSeed, uint8 productSeed, uint16 chunkSeed) external {
        uint256 units = 1 + uint256(unitsSeed) % 20;
        uint256 chunk = 1 + uint256(chunkSeed) % units;
        uint256 tokenId = successfulCarts + 1;
        uint8 product = 1 + productSeed % 2;
        uint256 fee = product == 1 ? 0.0169 ether : 0.0369 ether;
        token.mint(address(this), tokenId, units);
        GmIntake.Item[] memory items = new GmIntake.Item[](1);
        items[0] = GmIntake.Item(address(token), tokenId, chunk, 2);
        (bytes32 id,) = intake.openAndSell{value: fee}(product, units, items);
        receipts++;
        require(intake.reservedPayout() == (units - chunk) * 6_900_000_000, "partial reserve");
        if (chunk < units) {
            require(intake.isOpenCart(id), "partial tracking");
            items[0].amount = units - chunk;
            intake.continueSell(id, items);
            receipts++;
        }
        require(!intake.isOpenCart(id), "completed cart remains tracked");
        require(token.balanceOf(destination, tokenId) == units, "destination units");
        require(token.balanceOf(address(this), tokenId) == 0, "seller units");
        successfulCarts++;
        deliveredUnits += units;
        feesPaid += fee;
    }
}

contract OrdinarySalesInvariantTest is Fixture {
    struct FuzzSelector { address addr; bytes4[] selectors; }
    OrdinarySalesHandler internal handler;
    function setUp() public override {
        super.setUp();
        handler = new OrdinarySalesHandler(intake, multi);
        vm.deal(address(handler), 100 ether);
    }
    // Foundry's target discovery interface, without a forge-std dependency.
    function targetContracts() external view returns (address[] memory targets) {
        targets = new address[](1); targets[0] = address(handler);
    }
    function targetSelectors() external view returns (FuzzSelector[] memory targets) {
        targets = new FuzzSelector[](1);
        bytes4[] memory selectors = new bytes4[](1);
        selectors[0] = OrdinarySalesHandler.completeOrdinaryCart.selector;
        targets[0] = FuzzSelector(address(handler), selectors);
    }
    function invariant_CompletedCartAccounting() public view {
        require(handler.payoutsReceived() == handler.deliveredUnits() * PAYOUT, "payout accounting");
        require(address(intake).balance + handler.payoutsReceived() == handler.feesPaid(), "fee accounting");
        require(address(handler).balance == 100 ether - handler.feesPaid() + handler.payoutsReceived(), "seller balance");
    }
    function invariant_CompletedCartTracking() public view {
        require(intake.openCartCount() == 0 && intake.reservedPayout() == 0, "completed tracking/reserves");
        require(intake.nonces(address(handler)) == handler.successfulCarts(), "nonce count");
        require(intake.nextReceiptId() == handler.receipts(), "receipt count");
    }
    function afterInvariant() public view {
        require(handler.successfulCarts() > 0, "empty campaign is not coverage");
    }
}
