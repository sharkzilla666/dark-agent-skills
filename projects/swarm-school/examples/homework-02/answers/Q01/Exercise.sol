// SPDX-License-Identifier: MIT
pragma solidity 0.8.17;
contract Exercise {
    event Notice(address indexed sender, address indexed to, uint256 n); function announce(address to,uint256 n) external returns(uint256) { emit Notice(msg.sender,to,n); return n; }
}
