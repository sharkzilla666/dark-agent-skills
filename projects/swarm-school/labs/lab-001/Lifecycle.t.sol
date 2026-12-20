// SPDX-License-Identifier: MIT
pragma solidity 0.8.28;
import {Fixture, GmIntake} from "./Fixture.sol";

contract LifecycleTest is Fixture {
    function testPartialThenFullSettlement() public {
        uint256 beforeBalance = SELLER.balance;
        (bytes32 id,) = openPartial();
        require(nft.ownerOf(1) == DESTINATION && nft.ownerOf(2) == SELLER, "partial ownership");
        require(intake.reservedPayout() == PAYOUT && intake.isOpenCart(id), "partial reserve/tracking");
        require(intake.openCartCount() == 1 && intake.nextReceiptId() == 1, "partial counts");
        finish(id);
        require(nft.ownerOf(2) == DESTINATION, "final ownership");
        require(!intake.isOpenCart(id) && intake.openCartCount() == 0, "completed cart tracking");
        require(intake.reservedPayout() == 0 && intake.nextReceiptId() == 2, "completed accounting");
        require(SELLER.balance == beforeBalance - SMALL + 2 * PAYOUT, "single fee and payouts");
        require(address(intake).balance == SMALL - 2 * PAYOUT, "intake balance");
    }

    // Q1 / Q3: expiration does not itself remove storage tracking or refund fees.
    function testAbandonedCartRemainsTrackedUntilCleanup() public {
        (bytes32 id, uint64 deadline) = openPartial();
        uint256 sellerBalance = SELLER.balance;
        vm.warp(uint256(deadline) + 1);
        require(intake.isOpenCart(id), "expired cart should still be tracked");
        require(intake.releaseExpired(1) == 1, "cleanup result");
        require(!intake.isOpenCart(id) && intake.reservedPayout() == 0, "cleanup accounting");
        require(nft.ownerOf(2) == SELLER && SELLER.balance == sellerBalance, "no transfer or refund");
    }

    function testPausePastDeadlineDoesNotExtendCart() public {
        (bytes32 id, uint64 deadline) = openPartial();
        vm.prank(OWNER); intake.pause();
        vm.warp(uint256(deadline) + 1);
        vm.prank(OWNER); intake.unpause();
        (,,uint64 afterDeadline,,,) = intake.carts(id);
        require(afterDeadline == deadline, "deadline changed");
        vm.expectRevert(GmIntake.CartExpired.selector);
        finish(id);
        require(nft.ownerOf(2) == SELLER, "undelivered NFT changed owner");
    }

    function testPauseThenResumeBeforeDeadline() public {
        (bytes32 id, uint64 deadline) = openPartial();
        vm.prank(OWNER); intake.pause();
        require(intake.reservedPayout() == PAYOUT, "pause released reserve");
        vm.warp(uint256(deadline) - 1);
        vm.prank(OWNER); intake.unpause();
        finish(id);
        require(nft.ownerOf(2) == DESTINATION, "resume settlement");
    }

    // Exact inclusive boundary is a baseline expectation from pinned source,
    // not a claim the creator separately specified the equality boundary.
    function testContinuationAtExactDeadline() public {
        (bytes32 id, uint64 deadline) = openPartial();
        vm.warp(deadline); finish(id);
        require(nft.ownerOf(2) == DESTINATION, "deadline equality");
    }

    function testCleanupRespectsRequestedBound() public {
        vm.startPrank(SELLER);
        (bytes32 first,) = intake.openAndSell{value: SMALL}(1, 2, one721(1));
        (bytes32 second,) = intake.openAndSell{value: SMALL}(1, 2, one721(2));
        vm.stopPrank();
        vm.warp(block.timestamp + 7201);
        require(intake.releaseExpired(1) == 1 && intake.openCartCount() == 1, "first bounded cleanup");
        require(intake.releaseExpired(1) == 1 && intake.openCartCount() == 0, "second bounded cleanup");
        require(!intake.isOpenCart(first) && !intake.isOpenCart(second), "cleanup tracking");
    }

    // Q2: the existing cart keeps its terms and can continue in smaller chunks.
    function testExistingCartTermsSurvivePolicyUpdate() public {
        vm.prank(SELLER);
        (bytes32 id,) = intake.openAndSell{value: SMALL}(1, 4, one1155(1));
        (,,uint64 deadline,,,) = intake.carts(id);
        vm.startPrank(OWNER);
        intake.setFees(SMALL + 1, LARGE + 1, PREMIUM + 1);
        intake.setCartDeadline(3600);
        intake.setCartLimits(1000, 1);
        vm.stopPrank();
        for (uint256 i = 0; i < 3; i++) {
            vm.prank(SELLER); intake.continueSell(id, one1155(1));
        }
        (,,uint64 afterDeadline,uint256 total,uint256 filled,uint256 fee) = intake.carts(id);
        require(afterDeadline == deadline && total == 4 && filled == 4 && fee == SMALL, "frozen cart terms");
        require(multi.balanceOf(DESTINATION, 1) == 4, "delivery");
    }

    function testCurrentScreeningAppliesToContinuation() public {
        (bytes32 id,) = openPartial();
        oracle.setBlocked(SELLER, true);
        vm.expectRevert(GmIntake.Sanctioned.selector); finish(id);
        oracle.setBlocked(SELLER, false);
        vm.prank(OWNER); intake.setDenied(SELLER, true);
        vm.expectRevert(GmIntake.Denied.selector); finish(id);
        require(nft.ownerOf(2) == SELLER && intake.reservedPayout() == PAYOUT, "screened continuation changed cart");
        vm.prank(OWNER); intake.setDenied(SELLER, false);
        finish(id);
    }

    function testApprovalRevocationAfter1155Sale() public {
        vm.startPrank(SELLER);
        intake.openAndSell{value: SMALL}(1, 1, one1155(1));
        multi.setApprovalForAll(address(intake), false);
        vm.stopPrank();
        require(!multi.isApprovedForAll(SELLER, address(intake)), "fixture approval not revoked");
        // Token-level workflow only; this does not test the creator's UI button.
    }

    function testOwnershipTransferAndCancellation() public {
        address nextOwner = address(0xCAFE);
        vm.prank(OWNER); intake.transferOwnership(nextOwner);
        require(intake.owner() == OWNER && intake.pendingOwner() == nextOwner, "pending transfer");
        vm.prank(OWNER); intake.transferOwnership(address(0));
        require(intake.owner() == OWNER && intake.pendingOwner() == address(0), "cancel transfer");
        vm.prank(OWNER); intake.transferOwnership(nextOwner);
        vm.prank(nextOwner); intake.acceptOwnership();
        require(intake.owner() == nextOwner && intake.pendingOwner() == address(0), "accept transfer");
    }

    function testFuzzFeeTiers(uint16 countSeed) public view {
        uint256 count = 1 + uint256(countSeed) % 1000;
        require(intake.quoteFee(1, count) == (count <= 100 ? SMALL : LARGE), "basic fee tier");
        require(intake.quoteFee(2, count) == PREMIUM, "premium fee tier");
    }

    function testFuzz1155OrdinarySale(uint8 countSeed, uint8 productSeed) public {
        uint256 count = 1 + uint256(countSeed) % 100;
        uint8 product = 1 + productSeed % 2;
        uint256 fee = product == 1 ? SMALL : PREMIUM;
        uint256 beforeBalance = SELLER.balance;
        vm.prank(SELLER);
        (bytes32 id,) = intake.openAndSell{value: fee}(product, count, one1155(count));
        require(multi.balanceOf(DESTINATION, 1) == count, "delivered units");
        require(SELLER.balance == beforeBalance - fee + count * PAYOUT, "seller accounting");
        require(!intake.isOpenCart(id) && intake.reservedPayout() == 0, "completed tracking");
    }

    function testMembershipPhaseOneOverwrite() public {
        require(!membership.feeWaived(SELLER), "initial fee waiver");
        vm.startPrank(OWNER);
        membership.record(SELLER, 1000);
        membership.record(SELLER, 2000);
        vm.stopPrank();
        (uint64 start,uint64 end,bool recorded) = membership.memberships(SELLER);
        require(start == 2000 && end == 2000 + 365 days && recorded, "overwrite semantics");
        require(!membership.feeWaived(SELLER), "phase one waiver");
        require(address(membership).balance == 0, "record moved ETH");
    }
}
