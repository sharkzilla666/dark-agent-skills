// SPDX-License-Identifier: MIT
pragma solidity 0.8.17;
contract Exercise {
    mapping(address=>uint256) public credit; function deposit() external payable { require(msg.value>0); credit[msg.sender]+=msg.value; } function withdraw() external { uint256 n=credit[msg.sender]; require(n>0); credit[msg.sender]=0; (bool ok,)=payable(msg.sender).call{value:n}(""); require(ok); }
}
