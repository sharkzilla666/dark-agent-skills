// SPDX-License-Identifier: MIT
pragma solidity 0.8.17;
contract Exercise {
    address public owner=msg.sender; uint256 public value; function set(uint256 n) external { require(msg.sender==owner); value=n; }
}
