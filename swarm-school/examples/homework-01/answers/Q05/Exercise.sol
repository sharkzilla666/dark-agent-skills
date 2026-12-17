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
