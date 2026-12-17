// SPDX-License-Identifier: MIT
pragma solidity 0.8.17;
contract Exercise {
    mapping(address=>uint256) public credit; function deposit() external payable { require(msg.value>0); credit[msg.sender]+=msg.value; } function withdraw(uint256 amount) external { require(amount>0 && amount<=credit[msg.sender]); credit[msg.sender]-=amount; (bool ok,)=payable(msg.sender).call{value:amount}(""); require(ok); }
}
