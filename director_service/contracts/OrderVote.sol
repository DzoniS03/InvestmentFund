// SPDX-License-Identifier: MIT
pragma solidity ^0.8.18;

contract OrderVote {
    address[] public voters;
    mapping(address => bool) private isVoter;
    mapping(address => bool) private hasVoted;

    uint256 public approveCount;
    uint256 public rejectCount;
    uint256 private majority;

    bool public finished;
    bool public approved;

    event Decided(bool approved);

    constructor(address[] memory _voters) {
        voters = _voters;
        for (uint256 i = 0; i < _voters.length; i++) {
            isVoter[_voters[i]] = true;
        }
        majority = _voters.length / 2 + 1;
    }

    modifier onlyVoter() {
        require(isVoter[msg.sender], "Invalid address.");
        _;
    }

    modifier votingOpen() {
        require(!finished, "Voting ended.");
        _;
    }

    function approve() external onlyVoter votingOpen {
        require(!hasVoted[msg.sender], "Already voted.");
        hasVoted[msg.sender] = true;
        approveCount++;
        if (approveCount >= majority) {
            finished = true;
            approved = true;
            emit Decided(true);
        }
    }

    function reject() external onlyVoter votingOpen {
        require(!hasVoted[msg.sender], "Already voted.");
        hasVoted[msg.sender] = true;
        rejectCount++;
        if (rejectCount >= majority) {
            finished = true;
            approved = false;
            emit Decided(false);
        }
    }
}
