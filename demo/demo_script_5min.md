# 5 分鐘學期 Demo 展演腳本與操作指南

> **時間控管**：總長 **5 分鐘（300 秒）**。緊扣 `rule.md` 要求——以「釐清上次報告老師提出的 3 個核心疑問」為主軸，並現場展示對應的設定檔、智能合約與實測程式結果。

---

## 展演前準備（30 秒內可就緒）
1. 開啟兩個視窗：
   - **視窗 A（編輯器／檔案檢視）**：準備好開啟 `demo/besu/genesis.json`、`demo/besu/permissions_config.toml`、`demo/contracts/SwarmCoordinator.sol`。
   - **視窗 B（終端機＋瀏覽器）**：停留在專案根目錄，並預先開啟 `demo/demo_dashboard.html`（執行 `python3 demo/run_demo.py` 後會即時更新）。

---

## 分段講稿與操作節奏

### 00:00 – 00:25｜開場與本次 Demo 聚焦重點（25 秒）
> 老師、同學大家好。今天的 5 分鐘 Demo，我們不講重複的背景，直接針對上次報告老師提出的三個關鍵問題做技術釐清，並展示我們的輕量實作與實測數據：
> 1. **Hyperledger Besu 的內部細節檢視**
> 2. **QBFT 到底是由誰來驗簽章**
> 3. **梯度投毒攻擊到底防不防得住（包含做不到的邊界坦誠說明）**

---

### 00:25 – 01:30｜問題一：Hyperledger Besu 的細節檢視（65 秒）
**【操作】**：切換畫面展示 `demo/besu/genesis.json`、`demo/besu/permissions_config.toml` 與 `demo/besu/docker-compose.yml`。

> 首先看第一個問題：**Hyperledger Besu 實際上怎麼運作，為什麼能取代 HPE 的 License Server？**
> - Besu 是 Linux Foundation 底下採 **Apache 2.0 完全開源**的 Java 版以太坊客戶端，支援標準 EVM、Solidity 與 Python `Web3.py`。
> - 在我們撰寫的 `genesis.json` 裡可以看到三個關鍵設定：
>   1. **`"zeroBaseFee": true`**（搭配啟動參數 `--min-gas-price=0`）：把 EIP-1559 基礎手續費鎖死為 **0**，聯盟醫院完全不用發幣、也不用管 Gas 波動。
>   2. **`"qbft"` 區塊參數**：設定 `blockperiodseconds: 2`（2 秒出塊）與 `requesttimeoutseconds: 4`，並在 `extraData` 寫入 RLP 編碼的 4 家醫院初始 Validator 地址。
>   3. **雙層白名單權限（`permissions_config.toml`）**：Besu 原生支援 **Node Allowlist（限制哪些醫院機房 IP/enode 能連線）** 與 **Account Allowlist（限制哪些地址能送交易）**，直接把封閉商業的 License Server 換成聯盟共同維護的開源白名單。

---

### 01:30 – 02:45｜問題二：QBFT 到底是「誰來驗簽章」？（75 秒）
**【操作】**：於終端機執行：
```bash
python3 demo/run_demo.py
```
並指向終端輸出的 **DEMO 1** 與 **DEMO 2** 區塊。

> 第二個問題老師問得很精準：**QBFT 裡沒有中央伺服器，那是誰來驗簽章？**
> 答案是：**沒有單一驗簽中心——聯盟裡的「每一個 Validator 節點（以及所有同步節點）」都會用 ECDSA secp256k1 獨立互驗！** 而且分成兩層：
> 1. **交易層驗簽**：醫院送出 `submitLocalUpdate` 時用私鑰簽署交易，所有 Besu 節點各自驗證 `msg.sender` 是否在白名單內。
> 2. **共識層 QBFT 三階段互驗**：
>    - **PRE-PREPARE**：本輪 Proposer 提出區塊並簽名，其餘 Validator 驗證 Proposer 身分。
>    - **PREPARE**：各 Validator 廣播簽章，互相收齊法定門檻 $\lfloor 2N/3 \rfloor + 1$（4 家醫院就是 **至少 3 份**）。
>    - **COMMIT**：各 Validator 對「去除簽章後的區塊頭雜湊」簽下 65-byte 的 **CommitSeal**，打包寫進區塊頭的 `extraData`。任何節點收到區塊後，都直接對 `extraData` 跑 `ecrecover`，確認有 $\ge 3$ 位不重複的白名單 Validator 簽名才接受區塊。
> - 現場程式用真實 secp256k1 金鑰示範：正常情況 4 院全數獨立驗過；**反例 A** 塞入未授權節點偽造簽章立刻被 Hospital-B 拒絕；**反例 B** 偷改區塊頭 1 bit，Hospital-C 立刻驗簽失敗拒絕。
> - 同時下方 **DEMO 2** 也驗證了 `SwarmCoordinator.sol` 的容錯狀態機：第 5 輪我們刻意讓當選 Leader（Hospital-A）當機，超過 `deadlineBlock` 後 Hospital-B 自動呼叫 `triggerReelection()` 進入 `RE_ELECTING` 並無縫接手完成第 5 輪。

---

### 02:45 – 04:30｜問題三：到底怎麼防梯度投毒？能做到與做不到的邊界（105 秒）
**【操作】**：切換到瀏覽器中的 `demo/demo_dashboard.html`（或終端機 **DEMO 3** 表格）。

> 最後是第三個問題：**到底怎麼防梯度投毒攻擊？** 我們用 4 家醫院 non-IID 醫療分類（各院缺 1 種罕見病症）跑了 5 組 20 輪實測，直接向老師報告「**防得住什麼**」以及「**坦白講防不住什麼**」：
> 1. **先看防得住的部分**：
>    - 單院自己練（Hospital-A）因為缺罕見病症，準確率卡在 **66.00%**；4 院誠實 Swarm Learning（FedAvg）提升到 **82.00%**（+16%）。
>    - 如果 Hospital-D 遭駭發動「**-12 倍反向放大投毒**」，標準 FedAvg 直接崩潰到 **6.00%**；改用我們架構裡的 **Trimmed Mean（每維砍掉最大、最小各 1 個再平均）**，成功把準確率救回 **78.00%**。
> 2. **但以下三件事，我們必須坦誠明講「現行輕量架構做不到」**：
>    - **第一，區塊鏈本身完全不能驗梯度真假**：智能合約只能驗「是合法白名單醫院簽的名」以及「`.pt` 檔雜湊沒被竄改」，如果白名單醫院的伺服器被駭客入侵，它送出的毒化梯度在鏈上仍是 100% 合法的交易。
>    - **第二，輪值 Merge Leader 自身作惡（圖中黃色虛線）**：在 Swarm Learning 裡每家醫院都會輪流當 Leader。當遭駭的 Hospital-D 每 4 輪輪到一次 Leader 時，合約無法在鏈上驗證它到底有沒有照實跑 Trimmed Mean，它可以直接覆寫毒化全域模型，讓準確率驟降到 **18.83%**。
>    - **第三，小規模 non-IID 與隱蔽微擾（ALIE）**：只有 4 家醫院時，如果某種罕見病只有 1–2 家醫院有資料，盲目截尾反而會誤刪合法特徵；貼合誠實標準差邊界的微幅投毒也很難靠單純截尾濾掉。

---

### 04:30 – 05:00｜總結與未來解方方向（30 秒）
> 總結來說，這套開源 Besu 許可制架構在工程上已經實證能**移除 HPE 商業授權綁定、以 QBFT 去中心化互驗確保帳本與狀態機容錯、並用 Trimmed Mean 擋下明顯數值型投毒**；至於更深層的 **Leader 作惡與隱蔽語意投毒**，實務上需靠「各院以本地驗證集事後抽檢＋鏈上申訴回滾」或未來效能成熟的「零知識機器學習（ZKML）」來補齊，這也是我們明確界定的研究邊界。
> 以上是我們的 5 分鐘 Demo，謝謝老師！

---

## 老師可能追問之 10 秒速答卡
- **Q：如果只要擋 Leader 作惡，最務實的做法是什麼？**
  - A：下一輪訓練前，各醫院先拿**自家本地驗證集**跑一次剛下載的新全域模型；若多數醫院回報準確率異常暴跌（超過門檻），就在合約觸發多數投票回滾（Rollback）至上一輪 `globalModelHash` 並將該 Leader 移出白名單。
- **Q：Besu 零 Gas 會不會被惡意節點發大量垃圾交易塞爆（DDoS）？**
  - A：因為我們啟用了 `permissions_config.toml` 的實名白名單，外部匿名節點根本連不進來；若內部白名單醫院異常發送大量交易，可透過 Besu 交易池限流與聯盟治理投票（`qbft_proposeValidatorVote`）直接踢除該節點。
