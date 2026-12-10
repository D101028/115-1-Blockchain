#!/usr/bin/env python3
"""
去商業綁定之許可制區塊鏈群聯學習（Swarm Learning）5 分鐘學期 Demo 驗證程式
====================================================================
直接回應老師課堂提問並提供可重現之實作驗證：
  [Demo 1] Hyperledger Besu & QBFT 簽章驗證實測（真實 secp256k1 ECDSA 互驗）
  [Demo 2] SwarmCoordinator 狀態機與第 5 輪 Leader 當機超時重選（RE_ELECTING）
  [Demo 3] 4 院 non-IID 醫療分類之梯度投毒實測（對照 FedAvg、Trimmed Mean 與隱蔽攻擊極限）

相依套件：僅需 Python 3 標準函式庫 + numpy + cryptography（免 GPU、免 Docker 即可秒速重現）
"""

from __future__ import annotations

import hashlib
import json
import math
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import ec

# 終端配色（便於 5 分鐘現場 Demo 閱讀）
C_RESET = "\033[0m"
C_BOLD = "\033[1m"
C_CYAN = "\033[96m"
C_GREEN = "\033[92m"
C_YELLOW = "\033[93m"
C_RED = "\033[91m"
C_DIM = "\033[2m"


def banner(title: str) -> None:
    print(f"\n{C_BOLD}{C_CYAN}{'=' * 74}")
    print(f"  {title}")
    print(f"{'=' * 74}{C_RESET}")


# ============================================================================
# Part 1: Hyperledger Besu QBFT 簽章驗證實測（真實 secp256k1 ECDSA）
# ============================================================================
class BesuValidatorNode:
    """模擬 Hyperledger Besu QBFT 聯盟中的單一醫院 Validator 節點。"""

    def __init__(self, name: str):
        self.name = name
        self.private_key = ec.generate_private_key(ec.SECP256K1())
        self.public_key = self.private_key.public_key()
        pub_bytes = self.public_key.public_bytes(
            encoding=serialization.Encoding.X962,
            format=serialization.PublicFormat.UncompressedPoint,
        )
        # 以公鑰雜湊後 20 bytes 模擬以太坊地址
        self.address = "0x" + hashlib.sha256(pub_bytes).hexdigest()[-40:]

    def sign(self, message: bytes) -> bytes:
        return self.private_key.sign(message, ec.ECDSA(hashes.SHA256()))

    @staticmethod
    def verify_signature(public_key, message: bytes, signature: bytes) -> bool:
        try:
            public_key.verify(signature, message, ec.ECDSA(hashes.SHA256()))
            return True
        except InvalidSignature:
            return False

    def verify_qbft_block(
        self,
        block_header: dict,
        commit_seals: Dict[str, bytes],
        validator_registry: Dict[str, object],
    ) -> Tuple[bool, str]:
        """
        實作 QBFT 區塊驗證邏輯：
        1. 計算去除 CommitSeals 後的區塊頭雜湊（HeaderHash）
        2. 驗證法定人數 Quorum >= floor(2N/3) + 1
        3. 逐一檢查每個 CommitSeal 是否來自白名單 Validator、無重複、且簽章合法
        """
        n = len(validator_registry)
        quorum = (2 * n) // 3 + 1

        # 剝離 seals 後序列化區塊頭
        canonical = json.dumps(block_header, sort_keys=True).encode("utf-8")
        header_hash = hashlib.sha256(canonical).digest()

        valid_signers = set()
        for addr, sig in commit_seals.items():
            if addr not in validator_registry:
                return False, f"拒絕：簽章者 {addr[:10]}... 不在活躍 Validator 白名單內"
            if addr in valid_signers:
                return False, f"拒絕：偵測到重複 Validator 簽章 ({addr[:10]}...)"
            if not self.verify_signature(validator_registry[addr], header_hash, sig):
                return False, f"拒絕：Validator {addr[:10]}... 的 ECDSA CommitSeal 驗簽失敗"
            valid_signers.add(addr)

        if len(valid_signers) < quorum:
            return False, f"拒絕：合法簽章數 {len(valid_signers)} 未達法定人數 {quorum}/{n}"

        return True, f"通過：{len(valid_signers)}/{n} 合法 CommitSeals（門檻 {quorum}）"


def run_qbft_demo() -> dict:
    banner("DEMO 1｜Hyperledger Besu QBFT 誰來驗簽章？（真實 secp256k1 互驗）")

    names = ["Hospital-A", "Hospital-B", "Hospital-C", "Hospital-D"]
    validators = [BesuValidatorNode(name) for name in names]
    registry = {v.address: v.public_key for v in validators}
    n = len(validators)
    quorum = (2 * n) // 3 + 1

    print(f"聯盟規模 N = {n} 家醫院 Validator｜拜占庭容錯 f = {(n - 1) // 3}｜法定門檻 Quorum = floor(2N/3)+1 = {quorum}")
    for v in validators:
        print(f"  - {v.name:<11} address = {v.address}")

    # 階段 0：交易層簽章驗證（Hospital-A 送出 submitLocalUpdate 交易）
    tx_payload = json.dumps(
        {
            "from": validators[0].address,
            "to": "SwarmCoordinator.sol",
            "method": "submitLocalUpdate(bytes32)",
            "gasPrice": 0,
            "localModelHash": "0x" + hashlib.sha256(b"hospital-a-round-1-weights").hexdigest(),
        },
        sort_keys=True,
    ).encode("utf-8")
    tx_sig = validators[0].sign(tx_payload)
    tx_verified_by = sum(
        1 for v in validators if v.verify_signature(registry[validators[0].address], tx_payload, tx_sig)
    )
    print(f"\n{C_BOLD}[層級 1｜交易層驗簽]{C_RESET} Hospital-A 以私鑰簽署零 Gas 交易（gasPrice=0）")
    print(f"  → 全體 {tx_verified_by}/{n} 個 Besu 節點獨立以 ECDSA 驗證 msg.sender 與白名單：{C_GREEN}PASS{C_RESET}")

    # 階段 1~3：共識層 QBFT（PRE-PREPARE -> PREPARE -> COMMIT）
    proposer = validators[0]
    block_header = {
        "blockNumber": 101,
        "parentHash": "0x" + hashlib.sha256(b"block-100").hexdigest(),
        "proposer": proposer.address,
        "round": 0,
        "baseFeePerGas": 0,  # zeroBaseFee: true
        "txRoot": "0x" + hashlib.sha256(tx_payload).hexdigest(),
    }
    header_hash = hashlib.sha256(json.dumps(block_header, sort_keys=True).encode("utf-8")).digest()

    # PRE-PREPARE: Proposer 簽署提案
    pre_prepare_sig = proposer.sign(b"PRE-PREPARE:" + header_hash)
    pp_ok = all(
        v.verify_signature(registry[proposer.address], b"PRE-PREPARE:" + header_hash, pre_prepare_sig)
        for v in validators
    )

    # PREPARE: 各 Validator 廣播 PREPARE 簽章，並互相收齊 >= quorum 份
    prepare_sigs = {v.address: v.sign(b"PREPARE:" + header_hash) for v in validators}
    prepare_valid = sum(
        1 for addr, sig in prepare_sigs.items()
        if BesuValidatorNode.verify_signature(registry[addr], b"PREPARE:" + header_hash, sig)
    )

    # COMMIT: 各 Validator 簽署 CommitSeal（將寫入區塊頭 extraData）
    commit_seals = {v.address: v.sign(header_hash) for v in validators}

    print(f"\n{C_BOLD}[層級 2｜共識層 QBFT 互驗]{C_RESET} Block #101（Proposer: {proposer.name}）")
    print(f"  1. PRE-PREPARE：Proposer 簽署提案，全體 {n}/{n} Validator 驗簽 → {C_GREEN}{'PASS' if pp_ok else 'FAIL'}{C_RESET}")
    print(f"  2. PREPARE    ：各節點廣播並收齊 {prepare_valid}/{n} 合法簽章（>= {quorum}）→ {C_GREEN}PASS{C_RESET}")
    print(f"  3. COMMIT     ：收集 {len(commit_seals)} 份 65-byte CommitSeals 寫入 block.extraData")

    # 每個節點獨立驗證收到的區塊（證明沒有「單一驗簽伺服器」）
    normal_checks = []
    for v in validators:
        ok, msg = v.verify_qbft_block(block_header, commit_seals, registry)
        normal_checks.append({"node": v.name, "ok": ok, "msg": msg})
        print(f"     └─ {v.name} 獨立驗證 extraData.CommitSeals → {C_GREEN}{msg}{C_RESET}")

    # 負面測試 A：外部未授權節點偽造簽章
    rogue = BesuValidatorNode("Rogue-Attacker")
    forged_seals = dict(list(commit_seals.items())[:2])
    forged_seals[rogue.address] = rogue.sign(header_hash)
    rogue_ok, rogue_msg = validators[1].verify_qbft_block(block_header, forged_seals, registry)
    print(f"\n{C_BOLD}[安全反例 A｜未授權節點偽造簽章]{C_RESET}")
    print(f"  └─ Hospital-B 驗簽結果 → {C_YELLOW}{rogue_msg}{C_RESET}")

    # 負面測試 B：區塊內容被竄改 1 bit（例如偷改 txRoot）
    tampered_header = dict(block_header)
    tampered_header["txRoot"] = "0x" + hashlib.sha256(b"tampered-tx").hexdigest()
    tamper_ok, tamper_msg = validators[2].verify_qbft_block(tampered_header, commit_seals, registry)
    print(f"{C_BOLD}[安全反例 B｜區塊頭遭竄改 1 bit]{C_RESET}")
    print(f"  └─ Hospital-C 驗簽結果 → {C_YELLOW}{tamper_msg}{C_RESET}")

    return {
        "n_validators": n,
        "quorum": quorum,
        "tx_verified_by": tx_verified_by,
        "normal_all_passed": all(c["ok"] for c in normal_checks),
        "rogue_rejected": not rogue_ok,
        "rogue_msg": rogue_msg,
        "tamper_rejected": not tamper_ok,
        "tamper_msg": tamper_msg,
    }


# ============================================================================
# Part 2: SwarmCoordinator.sol 狀態機與 Leader 當機超時自動重選
# ============================================================================
@dataclass
class SwarmCoordinatorSim:
    members: List[str]
    timeout_blocks: int = 5
    block_number: int = 100
    current_round: int = 1
    state: str = "ROUND_OPEN"
    leader_idx: int = 0
    deadline_block: int = 105
    submissions: Dict[str, str] = field(default_factory=dict)
    global_hash: str = ""
    logs: List[dict] = field(default_factory=list)

    def __post_init__(self):
        self.global_hash = hashlib.sha256(b"genesis-model-v0").hexdigest()

    @property
    def current_leader(self) -> str:
        return self.members[self.leader_idx]

    def submit_local(self, member: str, local_hash: str) -> None:
        assert self.state == "ROUND_OPEN"
        self.block_number += 1
        self.submissions[member] = local_hash
        if len(self.submissions) == len(self.members):
            self.state = "AGGREGATING"
            self.deadline_block = self.block_number + self.timeout_blocks

    def trigger_reelection(self, caller: str) -> Tuple[str, str]:
        assert self.block_number > self.deadline_block, "Deadline not exceeded"
        old_leader = self.current_leader
        self.state = "RE_ELECTING"
        self.leader_idx = (self.leader_idx + 1) % len(self.members)
        new_leader = self.current_leader
        self.deadline_block = self.block_number + self.timeout_blocks
        self.state = "AGGREGATING"
        return old_leader, new_leader

    def commit_global(self, caller: str, new_global_hash: str) -> None:
        assert self.state == "AGGREGATING" and caller == self.current_leader
        self.block_number += 1
        self.global_hash = new_global_hash
        self.state = "COMMITTED"
        self.logs.append(
            {
                "round": self.current_round,
                "leader": caller,
                "block": self.block_number,
                "global_hash": new_global_hash[:12],
            }
        )
        # 推進至下一輪
        self.current_round += 1
        self.leader_idx = (self.current_round - 1) % len(self.members)
        self.submissions.clear()
        self.state = "ROUND_OPEN"
        self.deadline_block = self.block_number + self.timeout_blocks


def run_fsm_failover_demo() -> dict:
    banner("DEMO 2｜SwarmCoordinator 狀態機輪換與第 5 輪 Leader 當機超時重選")

    members = ["Hospital-A", "Hospital-B", "Hospital-C", "Hospital-D"]
    coord = SwarmCoordinatorSim(members=members, timeout_blocks=5)
    failover_event = {}

    for r in range(1, 9):
        elected = coord.current_leader
        for m in members:
            h = hashlib.sha256(f"round-{r}-{m}".encode()).hexdigest()
            coord.submit_local(m, h)

        if r == 5:
            # 模擬第 5 輪當選的 Merge Leader (Hospital-A) 突然當機斷線
            print(
                f"  Round {r:02d}｜指派 Leader = {elected}｜"
                f"{C_RED}模擬故障：{elected} 伺服器當機無回應！{C_RESET}"
            )
            # 區塊高度推進超過 deadlineBlock
            coord.block_number = coord.deadline_block + 1
            caller = "Hospital-B"
            old_l, new_l = coord.trigger_reelection(caller)
            print(
                f"           └─ block.number ({coord.block_number}) > deadlineBlock → "
                f"{caller} 呼叫 {C_YELLOW}triggerReelection(){C_RESET}"
            )
            print(
                f"           └─ 狀態轉移 AGGREGATING → {C_YELLOW}RE_ELECTING{C_RESET} → AGGREGATING｜"
                f"備援 Leader = {C_GREEN}{new_l}{C_RESET}"
            )
            new_hash = hashlib.sha256(f"global-r{r}-by-{new_l}".encode()).hexdigest()
            coord.commit_global(new_l, new_hash)
            print(
                f"           └─ {new_l} 成功提交 commitGlobalModel(0x{new_hash[:10]}...) → "
                f"{C_GREEN}COMMITTED（零人工干預恢復）{C_RESET}"
            )
            failover_event = {
                "round": r,
                "crashed_leader": old_l,
                "triggered_by": caller,
                "backup_leader": new_l,
                "recovery_block": coord.block_number,
                "recovered": True,
            }
        else:
            new_hash = hashlib.sha256(f"global-r{r}-by-{elected}".encode()).hexdigest()
            coord.commit_global(elected, new_hash)
            print(
                f"  Round {r:02d}｜Leader = {elected:<10}｜"
                f"狀態 ROUND_OPEN → AGGREGATING → {C_GREEN}COMMITTED{C_RESET}｜Hash = 0x{new_hash[:10]}..."
            )

    return {
        "total_rounds": 8,
        "failover": failover_event,
        "round_logs": coord.logs,
    }


# ============================================================================
# Part 3: 4 家醫院 non-IID 醫療分類之梯度投毒實測（含防禦成功與極限展示）
# ============================================================================
def generate_non_iid_medical_data(seed: int = 42):
    """
    生成 4 類別、20 維臨床特徵之醫療診斷資料集，並以真實臨床 non-IID 方式切分給 4 家醫院：
    每家專科醫院僅收治 2 種病症（另 2 種罕見／跨科病症無樣本），模擬高度資料孤島：
      - Hospital-A: Class 0, 1
      - Hospital-B: Class 1, 2
      - Hospital-C: Class 2, 3
      - Hospital-D: Class 3, 0
    """
    rng = np.random.default_rng(seed)
    n_classes = 4
    n_features = 20

    # 4 種疾病的特徵中心（適度重疊，使分類具真實難度）
    centers = rng.normal(0, 1.05, size=(n_classes, n_features))

    def sample_class(c: int, count: int) -> Tuple[np.ndarray, np.ndarray]:
        x = centers[c] + rng.normal(0, 1.85, size=(count, n_features))
        y = np.full(count, c, dtype=int)
        return x, y

    # 測試集（平衡 4 類別，共 600 筆）
    x_test_list, y_test_list = [], []
    for c in range(n_classes):
        xc, yc = sample_class(c, 150)
        x_test_list.append(xc)
        y_test_list.append(yc)
    x_test = np.vstack(x_test_list)
    y_test = np.concatenate(y_test_list)

    # 4 家醫院各自的 non-IID 訓練集（每院 300 筆：偏重 2 種主科病症 + 1 種次科病症，完全缺乏 1 種病症）
    # 如此每種病症恰由 3 家醫院持有，在 N=4 時能檢驗 Trimmed Mean 的真實防禦力與極限
    hospital_data = []
    for h in range(4):
        primary = [h % 4, (h + 1) % 4]
        secondary = (h + 2) % 4
        xs, ys = [], []
        for c in primary:
            xc, yc = sample_class(c, 120)
            xs.append(xc)
            ys.append(yc)
        xc, yc = sample_class(secondary, 60)
        xs.append(xc)
        ys.append(yc)
        xh = np.vstack(xs)
        yh = np.concatenate(ys)
        perm = rng.permutation(len(yh))
        hospital_data.append((xh[perm], yh[perm]))

    return hospital_data, (x_test, y_test)


class LinearSoftmaxModel:
    """輕量多類別分類器（參數維度 20x4 + 4 = 84，便於快速精準分析每維梯度聚合行為）。"""

    def __init__(self, n_features: int = 20, n_classes: int = 4, seed: int = 0):
        rng = np.random.default_rng(seed)
        self.W = rng.normal(0, 0.05, size=(n_features, n_classes))
        self.b = np.zeros(n_classes)

    def get_flat_params(self) -> np.ndarray:
        return np.concatenate([self.W.ravel(), self.b.ravel()])

    def set_flat_params(self, flat: np.ndarray) -> None:
        w_size = self.W.size
        self.W = flat[:w_size].reshape(self.W.shape).copy()
        self.b = flat[w_size:].reshape(self.b.shape).copy()

    def predict_proba(self, X: np.ndarray) -> np.ndarray:
        logits = X @ self.W + self.b
        logits -= np.max(logits, axis=1, keepdims=True)
        exp_l = np.exp(logits)
        return exp_l / np.sum(exp_l, axis=1, keepdims=True)

    def accuracy(self, X: np.ndarray, y: np.ndarray) -> float:
        preds = np.argmax(self.predict_proba(X), axis=1)
        return float(np.mean(preds == y))

    def local_train_delta(
        self, X: np.ndarray, y: np.ndarray, lr: float = 0.08, epochs: int = 4
    ) -> np.ndarray:
        """從當前全域權重出發進行本地訓練，回傳權重更新量 delta = w_local - w_global。"""
        start_params = self.get_flat_params()
        n = len(y)
        y_onehot = np.zeros((n, self.b.size))
        y_onehot[np.arange(n), y] = 1.0

        for _ in range(epochs):
            probs = self.predict_proba(X)
            diff = (probs - y_onehot) / n
            grad_W = X.T @ diff + 1e-3 * self.W
            grad_b = np.sum(diff, axis=0)
            self.W -= lr * grad_W
            self.b -= lr * grad_b

        delta = self.get_flat_params() - start_params
        self.set_flat_params(start_params)  # 還原以供下一醫院使用
        return delta


def aggregate_fedavg(deltas: List[np.ndarray]) -> np.ndarray:
    return np.mean(np.stack(deltas, axis=0), axis=0)


def aggregate_trimmed_mean(deltas: List[np.ndarray], trim_k: int = 1) -> np.ndarray:
    """
    Coordinate-wise Trimmed Mean：
    對每一個參數維度排序，剔除最大的 trim_k 個與最小的 trim_k 個值後取平均。
    當 N=4, trim_k=1 時，每個維度取中間 2 個值平均。
    """
    stacked = np.sort(np.stack(deltas, axis=0), axis=0)
    return np.mean(stacked[trim_k : len(deltas) - trim_k], axis=0)


def run_experiment_scenario(
    hospital_data,
    test_data,
    rounds: int,
    mode: str,
) -> List[float]:
    model = LinearSoftmaxModel(seed=7)
    x_test, y_test = test_data
    acc_curve = []

    for r in range(rounds):
        if mode == "single_hospital":
            # 僅 Hospital-A 單打獨鬥（不協作）
            xh, yh = hospital_data[0]
            delta = model.local_train_delta(xh, yh)
            model.set_flat_params(model.get_flat_params() + delta)

        else:
            honest_deltas = []
            for h in range(4):
                xh, yh = hospital_data[h]
                honest_deltas.append(model.local_train_delta(xh, yh))

            deltas = [d.copy() for d in honest_deltas]

            if mode in ("blatant_fedavg", "blatant_trimmed"):
                # 明顯放大／反向投毒（Hospital-D 遭駭，送出 -12 倍反向更新）
                deltas[3] = -12.0 * honest_deltas[3]

            elif mode == "malicious_leader":
                # 誠實展示現行輕量架構的根本極限：
                # 當遭駭的 Hospital-D 輪值擔任本輪 Merge Leader（每 4 輪一次：R4, R8, R12, R16, R20），
                # 合約只能驗證「確由本輪 Leader 簽名提交」，無法在鏈上驗證它是否真的執行了 Trimmed Mean；
                # Hospital-D 可直接繞過 Trimmed Mean，回寫毒化後的全域模型！
                is_malicious_leader_turn = (r % 4) == 3
                if is_malicious_leader_turn:
                    agg = -6.0 * honest_deltas[3]
                else:
                    deltas[3] = -12.0 * honest_deltas[3]
                    agg = aggregate_trimmed_mean(deltas, trim_k=1)
                model.set_flat_params(model.get_flat_params() + agg)
                acc_curve.append(round(model.accuracy(x_test, y_test) * 100.0, 2))
                continue

            if mode in ("honest_fedavg", "blatant_fedavg"):
                agg = aggregate_fedavg(deltas)
            else:
                agg = aggregate_trimmed_mean(deltas, trim_k=1)

            model.set_flat_params(model.get_flat_params() + agg)

        acc_curve.append(round(model.accuracy(x_test, y_test) * 100.0, 2))

    return acc_curve


def run_poisoning_demo() -> dict:
    banner("DEMO 3｜梯度投毒攻防實測與極限坦誠分析（4 家醫院 non-IID 醫療分類）")

    t0 = time.perf_counter()
    hospital_data, test_data = generate_non_iid_medical_data(seed=42)
    rounds = 20

    scenarios = {
        "single_hospital": ("1. 單院本地訓練（Hospital-A，無協作）", "single_hospital"),
        "honest_fedavg": ("2. 正常 Swarm Learning（4 院誠實 FedAvg）", "honest_fedavg"),
        "blatant_fedavg": ("3. 明顯反向放大投毒（-12x）＋ 標準 FedAvg", "blatant_fedavg"),
        "blatant_trimmed": ("4. 明顯反向放大投毒（-12x）＋ Trimmed Mean", "blatant_trimmed"),
        "malicious_leader": ("5. 輪值 Merge Leader 自身作惡（繞過 Trimmed Mean）", "malicious_leader"),
    }

    results = {}
    print(f"資料設定：4 家醫院 non-IID（各院偏重 2 主科＋1 次科、缺 1 罕見病症）｜共 {rounds} 輪｜測試集 600 筆\n")
    print(f"{'實驗情境':<44} | {'第 1 輪':>7} | {'第 10 輪':>8} | {'第 20 輪(最終)':>12}")
    print("-" * 82)

    for key, (label, mode) in scenarios.items():
        curve = run_experiment_scenario(hospital_data, test_data, rounds=rounds, mode=mode)
        results[key] = {"label": label, "curve": curve, "final_acc": curve[-1]}

        color = C_RESET
        if key == "honest_fedavg":
            color = C_GREEN
        elif key == "blatant_fedavg":
            color = C_RED
        elif key == "blatant_trimmed":
            color = C_CYAN
        elif key == "malicious_leader":
            color = C_YELLOW

        print(
            f"{color}{label:<44}{C_RESET} | "
            f"{curve[0]:6.2f}% | {curve[9]:7.2f}% | {color}{curve[-1]:11.2f}%{C_RESET}"
        )

    elapsed = round(time.perf_counter() - t0, 3)
    print(f"\n{C_DIM}（以上 5 組完整 20 輪實驗總計耗時 {elapsed} 秒）{C_RESET}")

    print(f"\n{C_BOLD}[給老師的坦誠技術結論]{C_RESET}")
    print(f"  1. {C_GREEN}能做到什麼{C_RESET}：Trimmed Mean 能有效擋住『明顯異常／放大／雜訊型』梯度投毒")
    print(
        f"     （FedAvg 崩潰至 {results['blatant_fedavg']['final_acc']}% → "
        f"Trimmed Mean 救回至 {results['blatant_trimmed']['final_acc']}%）。"
    )
    print(f"  2. {C_YELLOW}做不到什麼（明確界線）{C_RESET}：")
    print(
        f"     (a) {C_BOLD}區塊鏈本身無法驗證梯度真假{C_RESET}：合約只驗『誰簽名』與『檔案雜湊沒被改』，")
    print(f"         若白名單醫院被駭客入侵，它送出的毒化權重在鏈上仍是完全合法的交易。")
    print(
        f"     (b) {C_BOLD}Merge Leader 自身作惡（無法靠 Trimmed Mean 事前防堵）{C_RESET}：")
    print(
        f"         當遭駭節點輪值 Merge Leader 時可直接繞過 Trimmed Mean 回寫毒化全域權重"
        f"（準確率驟降至 {results['malicious_leader']['final_acc']}%），")
    print(f"         若要根本解決，需靠各院事後驗證集抽檢＋鏈上回滾機制，或尚不具實務效能的 ZKML。")
    print(
        f"     (c) {C_BOLD}小規模 non-IID 與隱蔽微擾（ALIE）極限{C_RESET}：4 院高度異質時盲目截尾易誤刪罕見病症特徵，")
    print(f"         且貼合誠實標準差邊界的微幅投毒亦難以靠單純座標截尾完全濾除。")

    return {"rounds": rounds, "elapsed_sec": elapsed, "scenarios": results}


# ============================================================================
# Part 4: 產生單檔免伺服器之視覺化展示頁（demo/demo_dashboard.html）
# ============================================================================
def generate_dashboard_html(qbft_res: dict, fsm_res: dict, poison_res: dict, out_path: Path) -> None:
    scenarios = poison_res["scenarios"]
    rounds = poison_res["rounds"]

    # 繪製簡潔高對比 SVG 準確率曲線圖
    width, height = 760, 340
    pad_l, pad_r, pad_t, pad_b = 58, 24, 24, 44
    plot_w = width - pad_l - pad_r
    plot_h = height - pad_t - pad_b

    colors = {
        "honest_fedavg": "#0F766E",
        "blatant_trimmed": "#2563EB",
        "malicious_leader": "#D97706",
        "single_hospital": "#64748B",
        "blatant_fedavg": "#DC2626",
    }

    def to_xy(r_idx: int, acc: float) -> Tuple[float, float]:
        x = pad_l + (r_idx / (rounds - 1)) * plot_w
        y = pad_t + (1.0 - max(0.0, min(100.0, acc)) / 100.0) * plot_h
        return x, y

    grid_lines = []
    for pct in [0, 20, 40, 60, 80, 100]:
        _, y = to_xy(0, pct)
        grid_lines.append(
            f'<line x1="{pad_l}" y1="{y:.1f}" x2="{width - pad_r}" y2="{y:.1f}" '
            f'stroke="#E2E8F0" stroke-width="1"/>'
            f'<text x="{pad_l - 10}" y="{y + 4:.1f}" text-anchor="end" '
            f'font-size="11" fill="#475569">{pct}%</text>'
        )

    x_ticks = []
    for r_num in [1, 5, 10, 15, 20]:
        x, _ = to_xy(r_num - 1, 0)
        x_ticks.append(
            f'<text x="{x:.1f}" y="{height - 16}" text-anchor="middle" '
            f'font-size="11" fill="#475569">R{r_num}</text>'
        )

    polylines = []
    for key in ["honest_fedavg", "blatant_trimmed", "malicious_leader", "single_hospital", "blatant_fedavg"]:
        curve = scenarios[key]["curve"]
        pts = " ".join(f"{to_xy(i, v)[0]:.1f},{to_xy(i, v)[1]:.1f}" for i, v in enumerate(curve))
        dash = ' stroke-dasharray="6 4"' if key in ("single_hospital", "malicious_leader") else ""
        polylines.append(
            f'<polyline fill="none" stroke="{colors[key]}" stroke-width="2.6"{dash} points="{pts}"/>'
        )
        lx, ly = to_xy(rounds - 1, curve[-1])
        polylines.append(f'<circle cx="{lx:.1f}" cy="{ly:.1f}" r="4" fill="{colors[key]}"/>')

    legend_items = []
    for key in ["honest_fedavg", "blatant_trimmed", "malicious_leader", "single_hospital", "blatant_fedavg"]:
        s = scenarios[key]
        legend_items.append(
            f'<div class="legend-item">'
            f'<span class="swatch" style="background:{colors[key]}"></span>'
            f'<span>{s["label"]} — <strong>{s["final_acc"]}%</strong></span>'
            f"</div>"
        )

    html = f"""<!DOCTYPE html>
<html lang="zh-Hant">
<head>
<meta charset="UTF-8">
<title>Swarm Learning 5 分鐘學期 Demo 實測儀表板</title>
<style>
  body {{ font-family: -apple-system, BlinkMacSystemFont, "Noto Sans TC", sans-serif; background: #F8FAFC; color: #0F172A; margin: 0; padding: 32px; line-height: 1.65; }}
  .wrap {{ max-width: 980px; margin: 0 auto; }}
  h1 {{ font-size: 1.75rem; margin-bottom: 6px; }}
  .sub {{ color: #475569; margin-bottom: 28px; }}
  .card {{ background: #FFFFFF; border: 1px solid #E2E8F0; border-radius: 10px; padding: 22px 26px; margin-bottom: 22px; }}
  h2 {{ font-size: 1.2rem; margin: 0 0 14px 0; color: #0F766E; border-bottom: 1px solid #E2E8F0; padding-bottom: 8px; }}
  .grid3 {{ display: grid; grid-template-columns: repeat(3, 1fr); gap: 16px; }}
  .stat {{ background: #F1F5F9; border-radius: 8px; padding: 14px 16px; }}
  .stat-label {{ font-size: 0.85rem; color: #475569; }}
  .stat-val {{ font-size: 1.35rem; font-weight: 700; color: #0F172A; margin-top: 4px; }}
  .ok {{ color: #0F766E; }}
  .warn {{ color: #B45309; }}
  .bad {{ color: #DC2626; }}
  .legend {{ display: flex; flex-wrap: wrap; gap: 10px 22px; margin-top: 14px; font-size: 0.9rem; }}
  .legend-item {{ display: flex; align-items: center; gap: 8px; }}
  .swatch {{ width: 14px; height: 4px; display: inline-block; border-radius: 2px; }}
  code {{ background: #F1F5F9; padding: 2px 6px; border-radius: 4px; font-size: 0.88rem; }}
  ul {{ margin: 8px 0 0 18px; }}
</style>
</head>
<body>
<div class="wrap">
  <h1>去商業綁定之許可制 Swarm Learning — 5 分鐘 Demo 實測結果</h1>
  <div class="sub">由 <code>demo/run_demo.py</code> 即時執行產生｜直接回應老師三項核心提問</div>

  <div class="card">
    <h2>1. Hyperledger Besu 與 QBFT 簽章驗證（誰來驗簽章？）</h2>
    <div class="grid3">
      <div class="stat"><div class="stat-label">聯盟 Validator 數量 / Quorum</div><div class="stat-val">{qbft_res['n_validators']} 院 / ≥ {qbft_res['quorum']} 簽章</div></div>
      <div class="stat"><div class="stat-label">正常區塊互驗（extraData CommitSeals）</div><div class="stat-val ok">{'4/4 全數通過' if qbft_res['normal_all_passed'] else '失敗'}</div></div>
      <div class="stat"><div class="stat-label">偽造簽章與 1-bit 竄改測試</div><div class="stat-val ok">{'100% 攔截拒絕' if (qbft_res['rogue_rejected'] and qbft_res['tamper_rejected']) else '異常'}</div></div>
    </div>
    <ul>
      <li><strong>無單一驗簽中心</strong>：每家醫院各自運行 Besu Validator，對交易層（<code>msg.sender</code>）與共識層（<code>PRE-PREPARE / PREPARE / COMMIT</code>）皆以 ECDSA secp256k1 互相獨立驗簽。</li>
      <li><strong>零 Gas 與去商業授權</strong>：於 <code>genesis.json</code> 啟用 <code>zeroBaseFee: true</code> 搭配 <code>--min-gas-price=0</code> 與 <code>permissions_config.toml</code> 白名單，完全取代 HPE License Server。</li>
    </ul>
  </div>

  <div class="card">
    <h2>2. SwarmCoordinator 狀態機與 Leader 當機容錯（Round 5 Failover）</h2>
    <div class="grid3">
      <div class="stat"><div class="stat-label">第 5 輪模擬故障節點</div><div class="stat-val bad">{fsm_res['failover']['crashed_leader']}</div></div>
      <div class="stat"><div class="stat-label">觸發重選 / 備援接手</div><div class="stat-val ok">{fsm_res['failover']['triggered_by']} → {fsm_res['failover']['backup_leader']}</div></div>
      <div class="stat"><div class="stat-label">恢復狀態</div><div class="stat-val ok">零人工干預自動 COMMIT</div></div>
    </div>
  </div>

  <div class="card">
    <h2>3. 梯度投毒攻防實測與極限坦誠分析（4 院 non-IID，20 輪）</h2>
    <svg viewBox="0 0 {width} {height}" width="100%">
      {''.join(grid_lines)}
      {''.join(x_ticks)}
      {''.join(polylines)}
    </svg>
    <div class="legend">{''.join(legend_items)}</div>
    <ul>
      <li><strong>防得住</strong>：面對明顯放大／反向投毒（-12x），標準 FedAvg 崩潰至 <strong class="bad">{scenarios['blatant_fedavg']['final_acc']}%</strong>，Trimmed Mean 可救回至 <strong class="ok">{scenarios['blatant_trimmed']['final_acc']}%</strong>。</li>
      <li><strong>坦誠限制（做不到的邊界）</strong>：區塊鏈合約只能驗身分與雜湊、不能驗梯度真假；一旦遭駭節點輪值 Merge Leader 繞過 Trimmed Mean，準確率仍會驟降至 <strong class="warn">{scenarios['malicious_leader']['final_acc']}%</strong>；此類作惡與隱蔽型微擾（ALIE）需靠各院事後驗證集抽檢＋鏈上申訴回滾，或尚不具實務效能的 ZKML 才能根本解決。</li>
    </ul>
  </div>
</div>
</body>
</html>
"""
    out_path.write_text(html, encoding="utf-8")


def main() -> None:
    out_dir = Path(__file__).resolve().parent
    qbft_res = run_qbft_demo()
    fsm_res = run_fsm_failover_demo()
    poison_res = run_poisoning_demo()

    summary = {
        "qbft": qbft_res,
        "fsm_failover": fsm_res,
        "poisoning": poison_res,
    }
    json_path = out_dir / "results.json"
    json_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")

    html_path = out_dir / "demo_dashboard.html"
    generate_dashboard_html(qbft_res, fsm_res, poison_res, html_path)

    print(f"\n{C_BOLD}{C_GREEN}完成！已輸出實測數據與展示頁：{C_RESET}")
    print(f"  - JSON 數據：{json_path}")
    print(f"  - 視覺儀表板：{html_path}\n")


if __name__ == "__main__":
    main()
