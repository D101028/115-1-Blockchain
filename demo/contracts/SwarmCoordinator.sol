// SPDX-License-Identifier: Apache-2.0
pragma solidity ^0.8.20;

/**
 * @title SwarmCoordinator
 * @notice 去商業綁定之許可制 Swarm Learning 協調合約（對應 Hyperledger Besu 零 Gas 環境）
 * @dev 僅於鏈上紀錄實名白名單、輪次狀態機、動態 Leader 輪換與 bytes32 模型雜湊，
 *      實體 .pt 權重檔透過私有鏈下存儲（Private IPFS / mTLS）交換。
 */
contract SwarmCoordinator {
    enum RoundState {
        ROUND_OPEN,
        AGGREGATING,
        COMMITTED,
        RE_ELECTING
    }

    struct RoundInfo {
        uint256 roundId;
        RoundState state;
        address currentLeader;
        uint256 leaderIndex;
        uint256 deadlineBlock;
        bytes32 globalModelHash;
        uint256 submissionCount;
        uint256 reelectionCount;
    }

    address[] public members;
    mapping(address => bool) public isWhitelisted;
    uint256 public currentRound;
    uint256 public roundTimeoutBlocks;

    // roundId => RoundInfo
    mapping(uint256 => RoundInfo) public rounds;
    // roundId => member => local model SHA-256 hash
    mapping(uint256 => mapping(address => bytes32)) public localSubmissions;
    // roundId => member => submitted flag
    mapping(uint256 => mapping(address => bool)) public hasSubmitted;

    event RoundStarted(uint256 indexed roundId, address indexed leader, uint256 deadlineBlock);
    event LocalUpdateSubmitted(uint256 indexed roundId, address indexed member, bytes32 localHash);
    event AggregationStarted(uint256 indexed roundId, address indexed leader, uint256 deadlineBlock);
    event LeaderReelected(uint256 indexed roundId, address indexed oldLeader, address indexed newLeader, uint256 newDeadlineBlock);
    event GlobalModelCommitted(uint256 indexed roundId, address indexed leader, bytes32 globalHash);

    modifier onlyMember() {
        require(isWhitelisted[msg.sender], "Not a whitelisted hospital member");
        _;
    }

    constructor(address[] memory _initialMembers, uint256 _roundTimeoutBlocks, bytes32 _genesisModelHash) {
        require(_initialMembers.length >= 4, "QBFT consortium requires at least 4 members");
        roundTimeoutBlocks = _roundTimeoutBlocks;

        for (uint256 i = 0; i < _initialMembers.length; i++) {
            address m = _initialMembers[i];
            require(m != address(0) && !isWhitelisted[m], "Invalid or duplicate member");
            members.push(m);
            isWhitelisted[m] = true;
        }

        // 啟動第 1 輪，確定性輪換選出首位 Merge Leader
        currentRound = 1;
        _initRound(1, _genesisModelHash);
    }

    function _initRound(uint256 _roundId, bytes32 _prevGlobalHash) internal {
        uint256 leaderIdx = (_roundId - 1) % members.length;
        address leader = members[leaderIdx];
        uint256 deadline = block.number + roundTimeoutBlocks;

        rounds[_roundId] = RoundInfo({
            roundId: _roundId,
            state: RoundState.ROUND_OPEN,
            currentLeader: leader,
            leaderIndex: leaderIdx,
            deadlineBlock: deadline,
            globalModelHash: _prevGlobalHash,
            submissionCount: 0,
            reelectionCount: 0
        });

        emit RoundStarted(_roundId, leader, deadline);
    }

    /**
     * @notice 各醫院完成本地訓練後，提交本地權重檔之 32-byte SHA-256 雜湊
     * @dev 區塊鏈僅驗證 msg.sender 白名單身分與雜湊存證，無法於鏈上檢驗梯度語意是否遭投毒
     */
    function submitLocalUpdate(bytes32 _localModelHash) external onlyMember {
        RoundInfo storage r = rounds[currentRound];
        require(r.state == RoundState.ROUND_OPEN, "Round not open for submissions");
        require(!hasSubmitted[currentRound][msg.sender], "Already submitted this round");
        require(_localModelHash != bytes32(0), "Empty hash");

        localSubmissions[currentRound][msg.sender] = _localModelHash;
        hasSubmitted[currentRound][msg.sender] = true;
        r.submissionCount += 1;

        emit LocalUpdateSubmitted(currentRound, msg.sender, _localModelHash);

        // 當所有聯盟成員（或達法定門檻）繳交完成，進入 AGGREGATING 並重設聚合截止區塊
        if (r.submissionCount == members.length) {
            r.state = RoundState.AGGREGATING;
            r.deadlineBlock = block.number + roundTimeoutBlocks;
            emit AggregationStarted(currentRound, r.currentLeader, r.deadlineBlock);
        }
    }

    /**
     * @notice 本輪 Merge Leader 聚合完畢後回寫新全域模型雜湊，並自動推進至下一輪
     */
    function commitGlobalModel(bytes32 _newGlobalModelHash) external onlyMember {
        RoundInfo storage r = rounds[currentRound];
        require(r.state == RoundState.AGGREGATING, "Not in AGGREGATING state");
        require(msg.sender == r.currentLeader, "Only current Merge Leader can commit");
        require(_newGlobalModelHash != bytes32(0), "Empty global hash");

        r.globalModelHash = _newGlobalModelHash;
        r.state = RoundState.COMMITTED;

        emit GlobalModelCommitted(currentRound, msg.sender, _newGlobalModelHash);

        currentRound += 1;
        _initRound(currentRound, _newGlobalModelHash);
    }

    /**
     * @notice 若當選之 Merge Leader 當機逾時（block.number > deadlineBlock），
     *         任何誠實聯盟成員皆可觸發超時重選，即時指派下一位備援 Leader
     */
    function triggerReelection() external onlyMember {
        RoundInfo storage r = rounds[currentRound];
        require(
            r.state == RoundState.AGGREGATING || r.state == RoundState.ROUND_OPEN,
            "Cannot re-elect in current state"
        );
        require(block.number > r.deadlineBlock, "Leader deadline not yet exceeded");

        r.state = RoundState.RE_ELECTING;
        address oldLeader = r.currentLeader;

        uint256 nextIdx = (r.leaderIndex + 1) % members.length;
        address newLeader = members[nextIdx];

        r.leaderIndex = nextIdx;
        r.currentLeader = newLeader;
        r.deadlineBlock = block.number + roundTimeoutBlocks;
        r.reelectionCount += 1;
        r.state = RoundState.AGGREGATING;

        emit LeaderReelected(currentRound, oldLeader, newLeader, r.deadlineBlock);
    }

    function getMemberCount() external view returns (uint256) {
        return members.length;
    }
}
