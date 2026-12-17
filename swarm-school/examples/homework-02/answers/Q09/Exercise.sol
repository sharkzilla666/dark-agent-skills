// SPDX-License-Identifier: MIT
pragma solidity 0.8.17;
contract Exercise {
    mapping(address=>uint256) public credit; receive() external payable { require(msg.value>0); credit[msg.sender]+=msg.value; } fallback() external payable { require(msg.value>0 && msg.data.length==4 && msg.sig==0x11223344); credit[msg.sender]+=msg.value; }
}
