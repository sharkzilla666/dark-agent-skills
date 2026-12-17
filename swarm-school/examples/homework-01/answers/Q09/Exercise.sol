// SPDX-License-Identifier: MIT
pragma solidity 0.8.17;
contract Exercise  {
    mapping(address=>uint256) public credit;
    function deposit() external payable  {
        require(msg.value>0);
        credit[msg.sender]+=msg.value;
    }
    receive() external payable {
        require(msg.value > 0);
        credit[msg.sender] += msg.value;
    }
}
