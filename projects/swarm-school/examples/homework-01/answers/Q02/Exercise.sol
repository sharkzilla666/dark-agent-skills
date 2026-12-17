// SPDX-License-Identifier: MIT
pragma solidity 0.8.17;
contract Exercise  {
    mapping(address => uint256) public value;
    function set(uint256 v) external  {
        value[msg.sender]=v;
    }
}
