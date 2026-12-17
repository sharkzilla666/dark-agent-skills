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
