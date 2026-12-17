// SPDX-License-Identifier: MIT
pragma solidity 0.8.17;
contract Exercise  {
    mapping(address=>uint256) public credit;
    function deposit() external payable  {
        require(msg.value>0);
        credit[msg.sender]+=msg.value;
    }
    function withdraw() external  {
        uint256 amount = credit[msg.sender];
        require(amount > 0, "No credit");
        credit[msg.sender] = 0;
        (bool sent, ) = payable(msg.sender).call{value: amount}("");
        require(sent, "Payment failed");
    }
}
