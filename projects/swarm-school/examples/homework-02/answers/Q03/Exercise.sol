// SPDX-License-Identifier: MIT
pragma solidity 0.8.17;
contract Exercise {
    function size(uint256[] calldata values) external pure returns(uint256) { return values.length; }
}
