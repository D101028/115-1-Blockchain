# 專案進度與恢復筆記（115-1 Blockchain 學期 Demo）

## 1. 專案目標與規則摘要（參照 `rule.md`）
- **展演時長**：僅 **5 分鐘**。
- **核心重點**：以「補充先前報告內容」及「釐清老師提的疑問」為主，其次為「展現進一步的實作成果」。不需過度複雜，緊扣以下三題：
  1. **Hyperledger Besu 的細節檢視**（開源許可制 EVM、零 Gas 設定 `zeroBaseFee`、`--min-gas-price=0`、節點與帳戶白名單權限控管、移除 HPE License Server）。
  2. **QBFT 誰來驗簽章**（交易層 ECDSA 簽章 vs. 共識層 `PRE-PREPARE / PREPARE / COMMIT` 簽章與 `extraData` 中的 `CommitSeals`，由**所有 Validator 節點與同步節點互相以 `ecrecover` 獨立驗證**，無單一驗簽中心）。
  3. **到底怎麼防梯度投毒攻擊？做不出來直接明講也行**（釐清區塊鏈只能驗身分與雜湊完整性、無法驗梯度語意真實性；實測證明 Trimmed Mean 可擋住明顯放大／雜訊型投毒，但誠實指出在小規模 non-IID 聯盟、隱蔽型微幅投毒如 ALIE、以及 Merge Leader 自身作惡時無法完全防禦）。

## 2. 現有資料盤點（`info/`）
- `slide.pdf` & `script.md`：已報告之 20 分鐘投影片與講稿（參考性最高）。
- `code_artifact.html`：AI 製作之完整視覺式研究報告（含 6 章節、3 表格、2 SVG 圖與 15 篇參考文獻；第五章原為「待實作之輕量實驗規劃」）。
- `proposal.md`：最初預報內容（參考性較低，以報告版為準）。

## 3. 本機環境檢查結果
- Python 3.12.3（已安裝 `numpy`、`scipy`、`cryptography`；未安裝 `torch`、`web3`）。
- Node.js / npm 已安裝；Docker CLI 已安裝但 daemon 未在沙盒內運行。
- **Demo 實作策略**：
  - 提供真實可檢視的 **Hyperledger Besu 4 節點 QBFT 靜態組態**（`demo/besu/genesis.json`、`demo/besu/permissions_config.toml`、`demo/besu/docker-compose.yml`）與 **Solidity 智能合約**（`demo/contracts/SwarmCoordinator.sol`）。
  - 以純 Python 3（`numpy` + `cryptography` 真實 secp256k1 ECDSA 簽章）實作一鍵可跑的 **`demo/run_demo.py`**，完整驗證：
    1. QBFT 4 Validator 互驗 ECDSA 簽章與 `CommitSeals`（含正常共識與竄改拒絕測試）。
    2. `SwarmCoordinator` 狀態機輪換與第 5 輪 Leader 當機超時自動重選（`RE_ELECTING`）。
    3. 4 家醫院 non-IID 醫療分類任務之梯度投毒實測（對照 Single Hospital、Honest FedAvg、Blatant Poisoning + FedAvg、Blatant Poisoning + Trimmed Mean、Stealthy Bounded Poisoning + Trimmed Mean）。
  - 產生結果摘要 JSON 與視覺化互動網頁（`demo/demo_dashboard.html`），並撰寫 5 分鐘講稿（`demo/demo_script_5min.md`）。

## 4. 檔案進度清單
- [x] `note/note.md`：進度筆記建立與更新
- [x] `demo/besu/genesis.json`、`demo/besu/permissions_config.toml`、`demo/besu/docker-compose.yml`
- [x] `demo/contracts/SwarmCoordinator.sol`
- [x] `demo/run_demo.py`（主實驗與簽章驗證腳本，已實測通過，耗時 0.174 秒）
- [x] `demo/results.json` & `demo/demo_dashboard.html`（實測輸出與展示介面）
- [x] `demo/demo_script_5min.md`（5 分鐘 Demo 展演腳本與老師 QA 速查）
- [x] `demo/demo_slides.html`（完整 9 頁 16:9 互動式 HTML 投影片，含 Quick Review、Besu 程式碼切換頁籤、QBFT/FSM SVG 圖、互動投毒曲線圖與內建逐字稿抽屜 `S` 鍵）
- [x] `demo/demo_verbatim_script.md`（逐頁對應 9 頁投影片之 5 分鐘口語逐字稿與現場操作提示）
- [x] `report/report.md`（整合 `code_artifact.html`、投影片、講稿、三題補充釐清與實測數據之完整書面報告）

## 5. 實測關鍵數據備忘（方便快速核對）
- **QBFT 簽章互驗**：4 院 Validator（$N=4, f=1, \text{Quorum}=3$），正常區塊 4/4 全數獨立驗簽通過；偽造簽章與 1-bit 竄改 100% 攔截拒絕。
- **FSM 故障恢復**：Round 5 模擬 `Hospital-A` 當機，`Hospital-B` 呼叫 `triggerReelection()` 進入 `RE_ELECTING` 並零人工干預完成 `COMMITTED`。
- **4 院 non-IID 梯度投毒實測（20 輪，600 筆測試集）**：
  - 單院本地訓練（Hospital-A）：**66.00%**
  - 正常 Swarm Learning（4 院誠實 FedAvg）：**82.00%** (+16.00%)
  - 明顯反向放大投毒（-12x）＋ FedAvg：**6.00%**
  - 明顯反向放大投毒（-12x）＋ Trimmed Mean：**78.00%** (+72.00% 救回)
  - 輪值 Merge Leader 自身作惡（繞過 Trimmed Mean）：**18.83%**（坦誠揭露架構極限）
