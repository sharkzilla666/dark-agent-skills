// SPDX-License-Identifier: MIT
pragma solidity 0.8.17;
contract Exercise  {
    uint256 private value;
    function set(uint256 n) external  {
        value=n;
    }
    function read() external view returns(uint256)  {
        return value;
    }
}
