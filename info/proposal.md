---
title: 基於區塊鏈之分散式算力系統

---

# 基於區塊鏈之分散式算力系統

> 聲明：本主題為學生由以下動機發想後，再結合課程大綱內容與 AI 討論得出。

## 一、 研究動機與背景

1. **算力壟斷與高昂的集中式成本**
當前深度學習與大模型發展迅速，高階 GPU 算力高度集中於少數雲端巨頭（如 AWS、GCP、Azure），中小企業、研究機構與個人開發者面臨顯卡價格昂貴與租賃成本居高不下的門檻。
2. **分散式計算歷史啟發（From DES-cracking to AI）**
早期的分散式計算專案（如 1997 年 distributed.net 透過廣大網友空閒算力暴力破解 DES-56 密碼）證明了邊緣閒置算力聚合的巨大潛力。若能將全世界廣大終端設備（如個人工作站、家用電競主機）的閒置 GPU 算力有效整合，形成去中心化實體基礎設施網路（DePIN），能以顯著低於大廠行情的成本提供算力服務，實現「提供方賺取微額收益、使用方降低成本」的雙贏模型。
3. **傳統聯邦學習（FL）的中心化瓶頸與隱私疑慮**
雖然傳統聯邦學習允許「數據不出本地，僅共享模型梯度」，但其架構依賴單一中心化參數伺服器（Parameter Server）。這存在兩大問題：
* **單點故障（Single Point of Failure, SPOF）**：中央伺服器若當機或遭受 DDoS 攻擊，整個訓練網路隨即停擺。
* **中心化信任風險**：中央節點有篡改聚合權重、或透過梯度重構攻擊（Gradient Inversion Attack）逆向推導用戶隱私數據的風險。


4. **結合區塊鏈與 Swarm Learning 的契機**
Swarm Learning（群聯學習）利用點對點（P2P）網路與分散式狀態機取代中央伺服器。若引入區塊鏈技術作為去中心化協調層（Decentralized Coordination Layer），透過智能合約管理節點生命週期、利用鏈上可驗證隨機性（VRF）動態選舉聚合節點（Aggregator），並藉由經濟激勵機制結算報酬，將能打造出無單點故障、高度透明且具容錯能力的 DePIN 協同訓練網路。


## 二、 專案目標

本專題著重於「現有技術的架構整合與工程驗證」，旨在設計並實作一套輕量級的去中心化 Swarm Learning 協同架構，並透過 Docker 容器化環境模擬不同網路與節點故障情境，評估其可行性與強健性。具體目標如下：

1. **設計去中心化協調系統架構**
* **合約層**：基於 EVM 智能合約實作節點註冊/質押、訓練輪次（Epoch）推進、動態聚合者選舉（基於偽隨機數或 VRF 機制），以及模型更新指標記錄。
* **存儲層**：採用鏈下存儲（如 IPFS / Local Mock IPFS），鏈上僅記錄權重檔案的 Content Identifier（CID）與 Hash，大幅降低 Gas 消耗。
* **訓練層**：各節點使用 PyTorch 執行本地訓練與梯度更新，支援動態角色切換（Worker ↔ Aggregator）。


2. **建立標準化 Docker 容器化模擬環境（Optional，取決於進度）**
* 使用 Docker Compose 快速佈署多個節點（1 個本地私有測試鏈節點 + 1 個 IPFS 服務 + 3 至 5 個 Swarm Worker 容器）。
* 透過 Linux 網路工具（如 `tc` / NetEm 或 Docker 網路配置）模擬真實 P2P 網路中的頻寬限制、封包延遲與丟包現象。


3. **情境壓力測試與指標驗證（Optional，取決於進度）**
* **節點動態掉線（Churn/Fault Tolerance）**：測試當當選的 Aggregator 節點或一定比例 Worker 節點離線/逾時時，合約超時懲罰與重選（Re-election）機制的反應時間與系統持續運作能力。
* **模型收斂性評估**：在分散式且有掉線干擾的環境下，驗證小型基準資料集（如 MNIST、CIFAR-10 或文字分類任務）的模型準確率與收斂速度是否與標準 FedAvg 相當。
* **鏈上開銷與通訊成本分析**：量化每一輪（Round）所需的 Gas Cost、P2P 傳輸量及端到端（End-to-End）訓練延遲。



## 三、 可行性分析

### 1. 技術成熟度與可行性（High）

* **區塊鏈協調層**：本地開發可直接採用成熟的 EVM 測試環境（如 Hardhat、Anvil 或 Ganache），合約使用 Solidity 撰寫。節點動態選舉邏輯簡單且合約執行確定性高，技術風險低。
* **模型與存儲**：神經網路權重檔案若直接上鏈成本天文數字，但透過「鏈表記錄 CID、鏈下 P2P 傳輸模型（IPFS / libp2p）」已是去中心化應用的成熟範式。
* **軟體架構**：各節點客戶端使用 Python（Web3\.py + PyTorch）實作，技術接口清晰，能無縫整合智慧合約監聽（Event Listener）與深度學習模型運算。

### 2. 計算與通訊瓶頸之控制（Controlled & Feasible）

* **規避大模型全量預訓練**：本專題明確專注於**邊緣設備的輕量模型協同訓練**（如小型卷積神經網路或輕量 MLP 分類器），參數量級控制在數 MB 以內。這有效避開了家用網路頻寬無法支撐大規模張量並行（Tensor Parallelism）的物理瓶頸。
* **異常設備的負載平衡**：各節點可固定局部訓練的 Epoch 數，並設定超時截斷（Cut-off Deadline），避免掉隊者（Stragglers）拖慢整輪聚合進度。

### 3. 開發資源與環境可行性（High）

* **單機可模擬**：所有測試皆可在一台配備現代 GPU/CPU 的個人電腦上透過 Docker 容器完成，不需要昂貴的多機器雲端叢集或大量實體節點。
* **開源生態豐富**：現有的開源聯邦學習框架（如 Flower、PySyft）或 Hewlett Packard 提出的 Swarm Learning 論文概念，皆有公開程式碼與標準架構可供參考與精簡改進。


## 四、 系統整體架構設計
```
                    +------------------------------------+
                    |        EVM Smart Contract          |
                    |  - Node Staking & Registry         |
                    |  - Round State Machine & VRF/Seed  |
                    |  - IPFS Hash Log & Reward Escrow   |
                    +-----------------+------------------+
                                      ^
               1. Read Next Leader    |   4. Commit Global
               & Current Global CID   |      Model CID
                                      v
+-------------------------------------------------------------------------+
| Docker Container Cluster (Simulated DePIN Nodes)                        |
|                                                                         |
|  [ Worker Node A ]           [ Worker Node B ]         [ Aggregator ]   |
|  1. Download Global          1. Download Global         (Elected Node)  |
|     Weights from IPFS           Weights from IPFS      1. Collect Local |
|  2. Local PyTorch Train      2. Local PyTorch Train       Updates       |
|  3. Upload Delta to IPFS     3. Upload Delta to IPFS   2. Run FedAvg    |
|                                                        3. Push to IPFS  |
+------------------------------------+------------------------------------+
                                     |
                                     v
                    +------------------------------------+
                    |        IPFS / P2P Storage          |
                    |  - Storage of Weights (checkpoint) |
                    |  - Content-Addressed Model Shares  |
                    +------------------------------------+

```

## 五、 預期成果
1. **Smart Contracts**：一套完整的 Solidity 智能合約，具備節點登記、輪次管理、聚合者超時回退機制。
2. **Node Client Script**：Python 撰寫的自動化 Client，負責監聽區塊鏈事件、下載/上傳模型權重、執行本地訓練與 FedAvg 權重聚合。
3. **Docker Compose 測試環境**：一鍵啟動的完整模擬環境，包含測試鏈、私有 IPFS 節點與多個 Worker 節點。
4. **實驗評估報告**：包含收斂性曲線圖、節點掉線時的重選與容錯延遲數據、每輪 Gas 消耗統計分析。

## Reference

* Warnat-Herresthal, S., Schultze, H., Shastry, K. L., et al. (2021). "Swarm Learning for decentralized and confidential clinical machine learning." Nature, 594(7862), 265–270.
* HPE Swarm Learning Library（GitHub: HewlettPackard/Swarm-Learning）
* distributed.net (1997): "DES-II-1 / DES-56 Project"
* McMahan, B., Moore, E., Ramage, D., Hampson, S., & y Arcas, B. A. (2017). "Communication-Efficient Learning of Deep Networks from Decentralized Data." AISTATS 2017.
* Flower (flwr): A Friendly Federated Learning Framework (Beutel et al., 2020)
* Micali, S., Rabin, M., & Vadhan, S. (1999). "Verifiable Random Functions." FOCS.
* Benet, J. (2014). "IPFS - Content Addressed, Versioned, P2P File System." arXiv:1407.3561.

## 授權

只要是我們獨立推導的公式或概念，或是我們寫的code，都可以供後人自由使用。