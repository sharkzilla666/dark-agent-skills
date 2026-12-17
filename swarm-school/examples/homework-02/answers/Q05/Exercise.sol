// SPDX-License-Identifier: MIT
pragma solidity 0.8.17;
contract Exercise {
    mapping(address=>uint256) public credit; function deposit() external payable { require(msg.value>0); credit[msg.sender]+=msg.value; } function move(address to,uint256 n) external { require(to!=address(0) && n>0 && n<=credit[msg.sender]); credit[msg.sender]-=n; credit[to]+=n; }
}
