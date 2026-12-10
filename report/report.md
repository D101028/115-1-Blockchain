# 去商業綁定之許可制區塊鏈群聯學習研究：文獻綜述、架構細節檢視與輕量實作驗證

> **Open-Source Permissioned Swarm Learning for Cross-Institutional Collaborative AI: A Literature Review, Hyperledger Besu / QBFT Deep-Dive, and Lightweight Implementation Verification**
> （115-1 區塊鏈課程期末完整書面報告・含 Demo 實測結果與課堂提問釐清）

---

## 摘要

在醫療影像診斷與工業智慧製造等高度受法規監管之領域，各機構雖累積大量高價值資料，卻因隱私法規（如個資法、GDPR）與商業機密考量而形成嚴重的「資料孤島」，導致單一機構難以訓練具備泛化能力之深度學習模型。傳統聯邦學習（Centralized Federated Learning, CFL）雖實現「原始資料不出本地」，卻仍仰賴單一中央參數伺服器進行模型聚合，不僅存在單點故障（SPOF）風險，在跨競爭機構聯盟中更面臨「誰有權掌控中央伺服器」的治理僵局。

針對此問題，群聯學習（Swarm Learning, SL）結合邊緣計算與許可制區塊鏈，以智能合約管理成員准入並於每輪動態輪換聚合節點（Merge Leader），在 2021 至 2026 年間已於多中心臨床與工業場域獲得實證。然而，本研究透過系統性文獻回顧亦發現，商業版 HPE Swarm Learning 內建封閉之授權伺服器（License Server）造成供應商綁定，且既有架構普遍缺乏原生的抗投毒與梯度反演防禦。

為此，本研究首先依據 Peck (2017) 決策模型嚴格界定聯盟鏈之適用邊界，並對比傳統聯邦學習與無鏈 Gossip Learning 等替代方案；其次，設計一套完全開源、零手續費之「許可制 EVM（Hyperledger Besu / QBFT）＋私有加密權重存儲＋動態超時重選」三層解耦架構，並針對課堂審查提出之三大關鍵技術議題——**(1) Hyperledger Besu 底層權限與零 Gas 組態細節**、**(2) QBFT 共識與交易之雙層去中心化驗簽機制**、以及 **(3) 梯度投毒防禦之有效範圍與技術極限**——進行深入剖析；最後，完成包含 Besu 組態範本、`SwarmCoordinator.sol` 容錯合約與 Python 實測腳本之輕量概念驗證（Demo），以實測數據驗證 QBFT 互驗安全性、第 5 輪 Leader 當機自動重選，以及 Trimmed Mean 面對明顯投毒與輪值 Leader 作惡之真實表現。

**關鍵詞**：群聯學習（Swarm Learning）、許可制區塊鏈（Permissioned Blockchain）、Hyperledger Besu、QBFT 簽章驗證、梯度投毒防禦、智能合約容錯重選

---

## 第一章、研究背景與問題意識

### 1.1 從分散式算力到跨機構 AI 協作的資料孤島

當前深度學習與人工智慧模型之效能高度依賴算力與訓練資料的規模及多樣性。早期分散式計算專案（如 BOINC、distributed.net）已證明聚合全球閒置算力的潛力；近年興起的去中心化實體基礎設施網路（DePIN）亦試圖以公鏈媒合閒置 GPU。然而，區塊鏈本身運算緩慢且儲存空間昂貴，在所有成熟的分散式算力系統中，區塊鏈扮演的皆非「直接計算 AI 的引擎」，而是「去中心化的帳本、協調者與公證人」——繁重運算於鏈下執行，區塊鏈僅負責記帳、身分驗證與規則仲裁。此外，公鏈散戶顯卡租賃市場普遍面臨獲利微薄、高度依賴代幣補貼之經濟瓶頸。

因此，本研究將焦點鎖定在分散式算力領域中最不需要炒幣、且合作剛需最明確的分支——**跨機構醫療與工業協作之群聯學習（Swarm Learning）**。在臨床醫療（如罕見疾病、癌症病理切片、急診骨折影像）與精密工業製造領域，各獨立機構各自掌握高價值資料，但單一醫院病例數有限；受限於個人資料保護法、歐盟 GDPR 與同業競爭考量，將原始病歷集中上傳至雲端資料池（Centralized Data Lake）在法律與實務上往往不可行（Frontiers in Medicine, 2025）。

Google 研究團隊於 2017 年提出之聯邦學習（Federated Learning, FL）透過「資料不動、模型動」的聯邦平均（FedAvg）突破資料孤島（McMahan et al., 2017）。但在跨獨立組織（Cross-Silo）實務落地時，傳統聯邦學習（CFL）仍存在兩項根本矛盾：
1. **工程可靠性風險**：中央參數伺服器構成單點故障（Single Point of Failure, SPOF）與通訊瓶頸。
2. **組織治理僵局**：4 至 20 家平起平坐且彼此競爭的獨立醫院，沒有任何一方願意將全域模型主導權、版本控管與成員審核權無條件交給單一競爭對手或商業雲端巨頭。

### 1.2 為何需要區塊鏈？以 Peck (2017) 決策模型界定適用邊界

為避免「為了用區塊鏈而硬套區塊鏈」，本研究直接套用 Morgen E. Peck 發表於 *IEEE Spectrum*（2017）之「怎麼用區塊鏈？」決策流程圖，逐關檢驗跨院 AI 協作情境：

1. **能否直接用傳統資料庫？（No）**：若場景為單一醫院或單一企業內部且存在單一最高長官（如院長或 CTO），直接採用中心化資料庫與排程器即可，完全不需要區塊鏈。但在 4–20 家獨立醫院組成的跨院聯盟中，不存在共同的單一權威，無法由單一方掌控中心資料庫。
2. **多人可修改資料嗎？（Yes）**：每家醫院於每一輪訓練結束後，皆須提交自身的本地模型更新雜湊與驗證紀錄。
3. **大家完全相信彼此嗎？（No）**：各院負有獨立法律責任，並存在商業競爭與利益衝突。
4. **有可信賴的第三方嗎？（No）**：醫院不願將模型主導權託管給單一科技巨頭；跨國醫療合作時亦無單一政府可跨國託管。
5. **資料需要隱私嗎？（Yes）**：醫療訓練紀錄、參與成員名單與模型權重高度敏感，嚴禁暴露於公開無許可網路。

循此嚴謹推導，跨機構 AI 協作精準落於決策樹之**「可以用私有鏈（許可制聯盟鏈）」**終點——採用**實名制聯盟成員**、**無須挖礦亦無須發行代幣**，其核心價值直接體現於「以平等協作換取單靠自家小樣本永遠訓練不出的高精度 AI 模型」。

---

## 第二章、文獻回顧與現有架構批判

### 2.1 Swarm Learning 之臨床與工業實證演進（2021–2026）

群聯學習由 Warnat-Herresthal 等人與 Hewlett Packard Enterprise（HPE）提出並發表於 *Nature*（2021），以許可制區塊鏈與智能合約取代固定中央參數伺服器，每輪動態輪換一名成員擔任合併領導者（Merge Leader）。根據 2025 年涵蓋六大資料庫之系統性綜述（arXiv:2405.00556v2），經過嚴格篩選之 SL 核心文獻由 2020 年的 4 篇成長至 2023 年的 29 篇與 2024 年的 28 篇（共 84 篇），實證成果整理如表 1。

| 文獻出處與年份 | 實證領域與資料規模 | 系統底層與模型架構 | 主要實證結論 |
| :--- | :--- | :--- | :--- |
| **Warnat-Herresthal et al.**<br>*Nature*, 2021 (PMC8189907) | 白血病、COVID-19 血液轉錄體與肺結核胸腔 X 光（跨多院逾 5,000 例） | HPE Swarm Learning（許可制以太坊私鏈＋動態合併節點） | `[文獻實證]` 在高度異質與樣本不平衡情境下，SL 診斷準確度顯著超越單院本地訓練，並逼近集中式資料池上限。 |
| **Saldanha et al.**<br>*Nature Medicine*, 2022 (PMC9205774) | 大腸直腸癌組織病理切片（跨 3 組獨立伺服器預測 BRAF 突變與 MSI） | Swarm Learning＋ResNet-18（對照 Local / Swarm / Centralized） | `[文獻實證]` 證實 SL 在高解析度病理影像上可達與集中式訓練相當之臨床效能，大幅優於單院模型。 |
| **多中心急診骨科 SL 研究**<br>*Frontiers in Medicine*, 2025 | 膝關節脛骨平台骨折影像辨識（4 家獨立醫院 2013–2023 年資料） | 區塊鏈驅動 SL＋YOLOv8n-cls（提供開源實作） | `[文獻實證]` 於前瞻性臨床測試達成 **86.8%** 診斷準確率，兼顧跨院隱私法規與即時急診輔助價值。 |
| **IFBDAchain 工業群聯**<br>*ResearchGate*, 2026 (RG:383539423) | 多廠區工業大數據故障分類與 KPI 預測（IID、non-IID 與不平衡資料） | **Hyperledger Fabric** 聯盟鏈＋防不誠實成員驗證機制 | `[文獻實證]` 較單廠訓練在 non-IID 下分類準確率提升 **+69.4%**（IID +27.6%），KPI 預測誤差降低 33.3%–49%。 |

### 2.2 分散式機器學習範式之橫向比較

為論證 Swarm Learning 之獨特定位，表 2 將其與集中式雲端訓練、傳統聯邦學習（CFL）及無鏈 Gossip Learning 並置比較（PMC11408144, 2024；arXiv:2306.01603v2）。

| 比較構面 | 集中式雲端訓練 | 傳統聯邦學習 (CFL) | Gossip 學習（無鏈 P2P） | Swarm Learning（聯盟鏈） |
| :--- | :--- | :--- | :--- | :--- |
| **網路拓撲** | 單一資料中心 | 星狀拓撲（中央參數伺服器） | 部分網格隨機漫步 | 全網格 P2P＋許可制聯盟鏈 |
| **原始資料隱私** | 低（資料集中上傳） | 中（原始資料留在本地） | 中（原始資料留在本地） | 中～高（本地保存＋鏈上授權管控） |
| **單點故障與治理** | 高度集中、具 SPOF | 聚合權集中於中央伺服器 | 完全去中心化、無 SPOF | 無 SPOF；每輪合約動態輪換 Leader |
| **收斂效率與稽核** | 收斂最快；單方日誌 | 收斂快；仰賴中央紀錄 | 收斂慢（常需數百～上千輪）；缺全域稽核 | 收斂快；具備不可竄改之跨機構稽核軌跡 |
| **最適應用情境** | 單一企業／實驗室內部 | 具公信力單一主導者（如國家機關） | 海量異質手機／IoT 裝置（Cross-Device） | **跨競爭機構聯盟（Cross-Silo，4–20 單位）** |

### 2.3 官方 HPE 商業架構解剖與三大研究缺口

根據文獻剖析（arXiv:2405.00556v2），HPE 官方 Swarm Learning 商業框架包含七種節點元件：
1. **SL（Swarm Learning）節點**：各院本地執行 PyTorch / TensorFlow 模型訓練。
2. **SN（Swarm Network）節點**：運行許可制以太坊私鏈與智能合約，負責白名單管理、輪次狀態紀錄與動態選舉 Merge Leader。
3. **SWOP** 容器任務調度器，以及 **SWCI / SLM-UI** 指令與視覺化管理介面。
4. **SPIFFE / SPIRE 伺服器**：核發短期憑證，建立節點間 **mTLS** 雙向加密通訊。
5. **License Server（LS）商業授權伺服器**：所有節點啟動訓練前皆須連線驗證付費商業授權。

透過批判性檢視，本研究歸納出現行實踐之三大核心缺口：
- **缺口一｜商業授權綁定造成「去中心化悖論」**：HPE 雖在訓練層移除中央參數伺服器，卻在軟體授權層塞入封閉的 License Server，使跨院聯盟重新受制於單一商業供應商，阻礙學術單位與區域醫院自由部署或二次開發。
- **缺口二｜缺乏原生密碼學隱私與抗投毒防禦**：最新跨院隱私研究（PMC12864762, 2026）指出，Swarm Learning 僅將「控制權」去中心化，本身**並未內建差分隱私（DP）或同態加密（HE）的數學保護**；若聯盟內有節點遭駭或存在好奇的內部成員，取得明文梯度後仍可能發動梯度反演攻擊（IEEE Access, 2023）或注入惡意投毒更新。
- **缺口三｜跨院資料標準化瓶頸（區塊鏈外部邊界）**：2024 年法國衛生部調查顯示，高達 **68% 的臨床 AI 試點停擺**源於各醫院電子病歷（EHR）格式各自為政、缺乏統一結構化標準（Galeon, 2026）。區塊鏈協調層必須與前置資料標準化工程配合，而非被神化為萬能解方。

---

## 第三章、去商業綁定之開源架構設計與核心技術釐清

針對前述「缺口一」與「缺口二」，並回應課堂報告後老師提出之三大技術追問（Hyperledger Besu 細節、QBFT 驗簽主體、梯度投毒防禦邊界），本章詳述本研究提出之開源架構與底層機制。

### 3.1 底層區塊鏈選型與效能 SLA 評估

表 3 比較許可制 EVM（Hyperledger Besu / QBFT）、Hyperledger Fabric（Raft）與公鏈 Layer-2 三種協調層方案。綜合開發門檻、法規合規與維運成本，本研究選定 **Hyperledger Besu（QBFT 共識）**。

| 底層區塊鏈方案 | 共識與成員身分 | 確認延遲與費用 | 數據來源等級 | 本研究選型評估 |
| :--- | :--- | :--- | :--- | :--- |
| **方案 A：許可制 EVM 聯盟鏈**<br>（Hyperledger Besu / QBFT） | QBFT 拜占庭容錯；實名白名單節點 | 1–2 秒不可逆最終確認<br>Gas 設為 **$0** | `[官方規格/文獻]` 相容標準 EVM 與 Solidity | **本研究採用（原型與跨院首選）**：Apache 2.0 開源免授權費、零 Gas 波動、工具鏈最成熟。 |
| **方案 B：Hyperledger Fabric**<br>（如 IFBDAchain, 2026 / MDPI, 2023） | Raft 排序；X.509 MSP 企業憑證與私有通道 | 亞秒～2 秒<br>零交易手續費 | `[文獻實證]` 多篇工業與醫療 SL 採用 | 企業成熟度極高，但 Peer/Orderer/CA 維運架構相對繁重。 |
| **方案 C：公鏈 Layer-2**<br>（Arbitrum / Base） | Optimistic Rollup；半匿名錢包 | 0.25–2 秒軟確認<br>&lt;$0.01 / 筆 | `[實測基準]` Spark, 2026 | 適合無事前簽約之開放網路，但鏈上紀錄公開可視，較難通過醫療個資稽核。 |

在效能容忍度（SLA）方面，`[本文假設估算]` 若 10 家醫院聯盟每輪本地 GPU 訓練耗時 5 分鐘（300 秒），各院於輪末提交 1 筆權重雜湊，全網所需吞吐量僅約 `10 / 300 ≈ 0.033 TPS`；相較於 300 秒的本地計算時間，1–2 秒的鏈上確認延遲佔比低於 **0.7%**，區塊鏈顯然非效能瓶頸。

### 3.2 Hyperledger Besu 底層細節檢視（回應課堂提問一）

Hyperledger Besu 是 Linux Foundation Decentralized Trust 旗下以 Java 實作、採 **Apache 2.0 授權**之企業級開源以太坊客戶端。本研究之所以能以 Besu 徹底移除 HPE 的封閉 License Server，關鍵在於以下四項底層機制（完整設定檔見 `demo/besu/`）：

1. **零手續費（Zero-Gas）網路組態**：
   - 在創世區塊檔 `genesis.json` 的 `config` 區塊中啟用 EIP-1559 並明確設定 **`"zeroBaseFee": true`**，強制每個區塊的 `baseFeePerGas` 永遠鎖定為 `0`，避免動態費率調整導致免費交易被拒。
   - 在各醫院節點啟動參數加上 **`--min-gas-price=0`**，使本機交易池（Mempool）接受 `gasPrice = 0` 的合法合約呼叫；同時保留 `gasLimit` 上限以防止無窮迴圈智能合約癱瘓節點。
2. **雙層原生權限控管（Local / On-Chain Permissioning）**：
   - **節點層白名單（Node Permissioning）**：透過 `--permissions-nodes-config-file-enabled=true` 與 `permissions_config.toml` 中的 `nodes-allowlist`，以各醫院節點的 `enode://` 公鑰與 IP 嚴格限制 P2P 連線，外部未授權節點無法接入網路。
   - **帳戶層白名單（Account Permissioning）**：透過 `accounts-allowlist`（或鏈上權限合約）限制唯有實名審核通過的醫院以太坊地址能送出交易。
3. **QBFT 共識參數與 `extraData` 編碼**：
   - 於 `genesis.json` 設定 `qbft.blockperiodseconds: 2`（2 秒出塊）、`requesttimeoutseconds: 4` 與 `epochlength: 30000`。
   - 區塊頭的 `extraData` 採用 RLP 編碼儲存 5 個欄位：
     $$\text{extraData} = \text{RLP}\left([\text{Vanity},\ \text{Validators},\ \text{Vote},\ \text{Round},\ \text{CommitSeals}]\right)$$
   - 聯盟成員無須中心授權伺服器，僅透過聯盟多數投票（`qbft_proposeValidatorVote`）即可動態增減 Validator。

### 3.3 QBFT 簽章驗證機制：到底是「誰來驗簽章」？（回應課堂提問二）

針對「去中心化聯盟裡沒有中央伺服器，到底由誰來驗簽章？」之疑問，必須釐清：**QBFT 並不存在單一「驗簽伺服器」；聯盟中的每一個 Validator 節點（以及所有同步區塊的觀察節點）都會各自獨立以 ECDSA（secp256k1）互相驗簽**。整個驗簽分為兩個層級：

1. **層級一｜交易層簽章驗證（Transaction Signature Verification）**：
   - 當某醫院呼叫 `SwarmCoordinator.sol` 的 `submitLocalUpdate(bytes32)` 時，須以該院私鑰簽署交易。
   - 每個收到交易的 Besu 節點皆會透過 `ecrecover` 還原發送者地址 `msg.sender`，並先後核對 Besu 的 `accounts-allowlist` 與合約內的 `isWhitelisted[msg.sender]`。
2. **層級二｜共識層 QBFT 三階段互驗（Consensus & `CommitSeals` Verification）**：
   - 設聯盟共有 $N$ 個醫院 Validator（本架構 $N \ge 4$），最多可容忍 $f = \lfloor (N - 1)/3 \rfloor$ 個拜占庭作惡或當機節點，法定人數門檻為：
     $$\text{Quorum} = \left\lfloor \frac{2N}{3} \right\rfloor + 1$$
     （以 4 家醫院為例，$f = 1$，$\text{Quorum} = 3$）。
   - **PRE-PREPARE 階段**：本輪確定性輪換出的 Proposer 打包區塊並簽署提案；**其餘所有 Validator 各自驗證 Proposer 簽章與區塊交易合法性**。
   - **PREPARE 階段**：驗證通過的 Validator 廣播各自的 `PREPARE` 簽章；**每個 Validator 皆須自行收齊並驗過 $\ge \text{Quorum}$ 份來自不同合法 Validator 的簽章**。
   - **COMMIT 階段**：收齊 `PREPARE` 後，各 Validator 對「去除 `CommitSeals` 後之區塊頭雜湊（HeaderHash）」簽署 65-byte 的 **CommitSeal**（`[R, S, V]`）並廣播。收齊 $\ge \text{Quorum}$ 份 `CommitSeals` 後打包寫入區塊頭的 `extraData`，區塊即達成**不可逆最終確認（Instant Finality）**。
   - **自我可驗證性（Self-Verifiability）**：任何節點（包含新加入或重新同步的醫院節點）收到區塊時，不須信任傳送該區塊的鄰居，只需 RLP 解碼 `extraData`，對每份 `CommitSeal` 執行 `ecrecover`，確認簽章者皆屬於該高度的活躍 `Validators` 名單、無重複簽署、且有效數 $\ge \lfloor 2N/3 \rfloor + 1$。只要區塊頭被竄改哪怕 1 bit，或混入非白名單偽造簽章，所有誠實節點皆會立刻拒絕該區塊。

```mermaid
sequenceDiagram
    participant P as Proposer (Hospital-A)
    participant V as 其他 Validators (Hospital-B, C, D)
    participant C as 本地區塊驗證引擎 (每節點皆執行)

    P->>V: 1. PRE-PREPARE (提案區塊 + Proposer 簽章)
    Note over V: 各 Validator 獨立驗簽 Proposer 身分與交易
    V->>P: 2. PREPARE (各院廣播 ECDSA 簽章)
    V->>V: 互相收齊 >= floor(2N/3)+1 份合法 PREPARE
    P->>V: 3. COMMIT (簽署 65-byte CommitSeal)
    V->>P: 3. COMMIT (各院互傳 CommitSeal)
    Note over P,V: 打包 >= 3 份 CommitSeals 寫入 block.extraData
    V->>C: 4. 收到區塊後 RLP 解碼 extraData 並逐筆 ecrecover
    C-->>V: 確認無重複、皆屬白名單且達 Quorum -> 不可逆最終確認
```

### 3.4 三層解耦架構與容錯有限狀態機（FSM）

為避免將數 MB 至數十 MB 的模型權重直接寫入區塊鏈造成帳本膨脹（依 EIP-1087，EVM 寫入單一 32-byte 槽位即耗費 20,000 Gas），本研究採三層解耦設計：
- **第一層｜Besu 智能合約層（大腦與公證人）**：僅儲存實名白名單、輪次狀態機與 32-byte 權重檔雜湊（`bytes32` SHA-256 / CID digest）。
- **第二層｜私有鏈下存儲層（私有物流通道）**：以配置共享金鑰（Swarm Key）隔離公網的 Private IPFS 或節點間 mTLS 傳輸實體 `.pt` 權重檔；任何 1-bit 竄改皆會立刻導致雜湊與鏈上存證不符。
- **第三層｜本地 PyTorch 執行層（端點算力）**：各院本地訓練，監聽合約事件自動切換 Worker 與 Merge Leader。

為解決「當選之 Merge Leader 半路當機導致全網卡死」的風險，`SwarmCoordinator.sol` 內建有限狀態機（如下圖）：若超過截止區塊高度 `deadlineBlock` 原 Leader 仍未呼叫 `commitGlobalModel(bytes32)`，聯盟內**任何誠實成員**皆可呼叫 `triggerReelection()` 進入 `RE_ELECTING`，合約自動指派下一順位備援 Leader 接手，無須人工干預即可維持系統活性（Liveness）。

```mermaid
stateDiagram-v2
    [*] --> ROUND_OPEN: 啟動輪次 & 確定性指派 Leader
    ROUND_OPEN --> AGGREGATING: 各院繳交 localModelHash 完成
    AGGREGATING --> COMMITTED: Leader 準時呼叫 commitGlobalModel(bytes32)
    COMMITTED --> ROUND_OPEN: 自動輪換下一順位 Leader 進入次輪
    AGGREGATING --> RE_ELECTING: block.number > deadlineBlock\n(任一誠實節點呼叫 triggerReelection)
    RE_ELECTING --> AGGREGATING: 記錄逾時並即時指派備援 Leader
```

### 3.5 梯度投毒防禦機制與技術極限之誠實剖析（回應課堂提問三）

針對「到底怎麼防梯度投毒攻擊？」之核心疑問，本研究採取嚴謹且坦誠的工程界線分析，明確區分**「能做到什麼」**與**「現行輕量架構做不到什麼」**：

1. **先釐清區塊鏈的真實能力邊界**：
   - 區塊鏈與智能合約**無法驗證梯度本身的語意真實性**。合約只能驗證兩件事：(a) 該筆交易確由白名單醫院以私鑰簽署（身分真實性）；(b) 鏈下下載的 `.pt` 檔案雜湊與鏈上 `bytes32` 一致（傳輸完整性）。若某家白名單醫院伺服器遭駭客入侵，駭客以該院私鑰簽署並上傳毒化梯度，在區塊鏈眼中仍是一筆 100% 合法的交易。
2. **演算法層能防得住的範圍（Trimmed Mean 截尾平均＋DP-SGD）**：
   - **訓練端（防隱私反演）**：各院可啟用 DP-SGD 對單筆樣本梯度裁切並加入可控高斯雜訊，壓低梯度反演還原原始病歷的風險。
   - **聚合端（防明顯異常投毒）**：將標準 FedAvg 升級為逐維度 **Trimmed Mean（截尾平均）**——對每個參數維度排序，剔除最大的 $k$ 個與最小的 $k$ 個極端值後再平均（例如 $N=4, k=1$ 時取中間兩值平均）。面對**明顯放大、隨機雜訊或反向翻轉型投毒**，Trimmed Mean 能有效濾除極端值，防止單一遭駭節點摧毀全域模型。
3. **必須坦誠明講「做不到」的三大極限**：
   - **極限一｜輪值 Merge Leader 自身作惡（無法事前防堵）**：在 Swarm Learning 中，每家醫院都會輪流擔任 Merge Leader。當遭駭節點輪值 Leader 時，智能合約無法在鏈上驗證它是否真的老實執行了 Trimmed Mean；它可直接繞過聚合規則、回寫毒化後的全域模型雜湊。
   - **極限二｜小規模 non-IID 情境下的截尾兩難**：在僅有 4 家醫院且資料高度異質（non-IID）的醫療聯盟中，若某種罕見疾病僅由 1–2 家醫院持有，盲目截去極端值可能將唯一誠實醫院的合法罕見特徵誤判為異常值而刪除。
   - **極限三｜隱蔽型邊界微擾（如 ALIE 攻擊）與後門投毒**：若攻擊者將毒化梯度精準壓縮在誠實節點的統計標準差區間內（例如 $\mu \pm z\sigma$），單純依賴座標數值排序的 Trimmed Mean 難以將其識別剔除。
4. **實務緩解與未來演進方向**：
   - 在目前不具備實務效能之零知識機器學習（ZKML）成熟前，最務實的工程補強是**「事後驗證集抽檢＋鏈上投票回滾（Post-Commit Validation & Rollback）」**：每輪全域模型提交後，各院於下一輪訓練前先以自家保留的本地驗證集測試新模型準確率；若過半誠實醫院回報準確率異常暴跌，即觸發合約回滾至上一輪 `globalModelHash`，並啟動聯盟治理將該異常 Leader 移出白名單。

---

## 第四章、經濟可行性與區塊鏈理論框架檢視

### 4.1 成本結構與 B2B 互惠閉環

不同於公鏈去中心化 GPU 租賃市場高度依賴二級市場代幣補貼（Frontiers in Blockchain, 2025），跨機構許可制 Swarm Learning 具備穩健的 **B2B 互惠經濟閉環**：
- **極低邊際維運成本**：Hyperledger Besu 聯盟鏈採零 Gas（`zeroBaseFee: true`），且全網吞吐需求低於 0.1 TPS，每家醫院僅需在現有機房切出輕量容器（約 2 vCPU、4 GB RAM）即可運行聯盟鏈節點，無需支付公鏈手續費或商業授權費。
- **明確的共享模型誘因**：各院投入微薄容器維運費的動機並非「出租顯卡賺取微額租金」，而是「在原始病歷完全不外流的前提下，換取單靠自家小樣本永遠訓練不出的高精度臨床 AI 模型」，徹底免除代幣崩盤的系統性風險。

### 4.2 對應「道・法・術・器」與區塊鏈經濟七大原則

- **道・法・術・器**：
  - **道（信任本源）**：實名 ECDSA 簽章、QBFT 拜占庭容錯互驗與內容定址雜湊之密碼學確定性。
  - **法（方向價值）**：打破跨院資料孤島、實現無單一霸權之平等治理並兼顧隱私法規。
  - **術（實作作用）**：三層職責解耦、合約狀態機超時重選與強健聚合防禦。
  - **器（工具堆疊）**：Hyperledger Besu、Solidity、Private IPFS / mTLS 與 Python/PyTorch。
- **區塊鏈經濟七大設計原則檢核**：
  - **四大強項**：以聯盟鏈不可竄改日誌落實**網路可靠度（Network Integrity）**與貢獻**權益保障（Rights Preserved）**；以輪換 Merge Leader 與超時重選落實**分散式權力（Distributed Power）**；以白名單、mTLS 與 Trimmed Mean 強化**網路安全（Security）**。
  - **三大權衡**：在**個人隱私（Privacy）**上須權衡 DP-SGD 雜訊與模型精度折損；在**誘因機制（Value as Incentive）**上須以聯盟契約或鏈上貢獻量化防範「只下載不訓練」的搭便車（Free-rider）機構；而去商業授權之開源設計正是為了壓低中小醫院門檻、落實**普惠（Inclusion）**。

---

## 第五章、輕量概念驗證實作與實驗結果分析

為實際驗證前述設計與三項課堂提問，本研究於 `demo/` 目錄完成一套單機免 GPU 即可於 1 秒內完整重現之輕量概念驗證系統。

### 5.1 實作產出物一覽

| 檔案路徑 | 實作內容與驗證目的 |
| :--- | :--- |
| `demo/besu/genesis.json` | Hyperledger Besu QBFT 創世區塊組態，包含 `zeroBaseFee: true`、2 秒出塊週期與 RLP 編碼之 4 院初始 Validator 清單。 |
| `demo/besu/permissions_config.toml` | Besu 原生節點白名單（`nodes-allowlist`）與帳戶白名單（`accounts-allowlist`），取代 HPE 封閉 License Server。 |
| `demo/besu/docker-compose.yml` | 4 家醫院獨立 Validator 容器部署範本（啟用 `--min-gas-price=0` 與雙層權限旗標）。 |
| `demo/contracts/SwarmCoordinator.sol` | Solidity `^0.8.20` 協調合約，實作白名單驗證、4 狀態有限狀態機、`bytes32` 雜湊存證與 `triggerReelection()` 超時自動重選。 |
| `demo/run_demo.py` | 單機可執行驗證程式（Python 3 + `numpy` + `cryptography` 真實 secp256k1 簽章），同步輸出終端日誌、`demo/results.json` 與互動視覺儀表板 `demo/demo_dashboard.html`。 |

### 5.2 實驗一：QBFT 雙層簽章互驗與防竄改實測

於 `demo/run_demo.py` 建立 4 個獨立醫院 Validator 節點（`Hospital-A` 至 `Hospital-D`），各自生成真實 `SECP256K1` 金鑰對（$N=4, f=1, \text{Quorum}=3$），實測結果如下：
- **正常交易與共識流程**：Hospital-A 以零 Gas 送出 `submitLocalUpdate` 交易，全體 **4/4** 節點獨立驗簽通過；Block #101 經 `PRE-PREPARE -> PREPARE -> COMMIT` 收集 4 份 `CommitSeals` 寫入 `extraData`，**4 家醫院各自獨立驗簽皆 100% 通過（4/4 ≥ 門檻 3）**。
- **安全反例 A（未授權外部節點偽造簽章）**：將外部攻擊者節點之簽章混入 `CommitSeals` 後，Hospital-B 驗簽引擎立刻攔截並拒絕（`不在活躍 Validator 白名單內`）。
- **安全反例 B（區塊頭遭竄改 1 bit）**：僅更動已封裝區塊頭之 `txRoot` 欄位，Hospital-C 執行 ECDSA `CommitSeal` 驗簽立刻失敗並拒絕該區塊。

### 5.3 實驗二：`SwarmCoordinator` 輪換與第 5 輪 Leader 當機超時重選

連續模擬 8 輪跨院協作訓練（`timeout_blocks = 5`）：
- **Round 1–4、6–8**：4 家醫院依確定性順序自動輪替擔任 Merge Leader，每輪順利完成 `ROUND_OPEN -> AGGREGATING -> COMMITTED` 狀態轉移並寫入新版 `bytes32` 全域模型雜湊。
- **Round 5（故障注入）**：刻意模擬當選之 `Hospital-A` 伺服器於 `AGGREGATING` 階段當機無回應；待區塊高度超過 `deadlineBlock`（`block.number = 130`）後，誠實節點 `Hospital-B` 自動呼叫 `triggerReelection()`，狀態即時轉移為 `RE_ELECTING -> AGGREGATING`，由備援 Leader `Hospital-B` 接手並完成 `commitGlobalModel`，全程**零人工干預恢復系統活性**。

### 5.4 實驗三：4 院 non-IID 醫療分類之梯度投毒攻防與極限實測

建立 4 類別、20 維臨床特徵之醫療診斷任務（測試集 600 筆平衡樣本），並採真實臨床 **non-IID** 切分給 4 家醫院（每院 300 筆，偏重 2 種主科病症、1 種次科病症，且完全缺乏 1 種罕見病症），於 20 輪協作中對照 5 種情境，實測測試集準確率彙整如表 4（5 組完整實驗總計耗時 0.174 秒）：

| 實驗情境（4 家醫院 non-IID，20 輪） | 第 1 輪 | 第 10 輪 | 第 20 輪（最終） | 實驗結論與技術意義 |
| :--- | :---: | :---: | :---: | :--- |
| **1. 單院本地訓練（Hospital-A，無協作）** | 65.67% | 67.00% | **66.00%** | 受限資料孤島（缺乏罕見病症），單院準確率觸頂。 |
| **2. 正常 Swarm Learning（4 院誠實 FedAvg）** | 76.83% | 82.67% | **82.00%** | 跨院協作帶來 **+16.00%** 顯著增益，證明合作剛需。 |
| **3. 明顯反向放大投毒（-12x）＋標準 FedAvg** | 8.17% | 6.50% | **6.00%** | 單一遭駭節點即可徹底摧毀未設防的標準 FedAvg。 |
| **4. 明顯反向放大投毒（-12x）＋Trimmed Mean** | 68.50% | 77.33% | **78.00%** | 截尾平均成功濾除極端值，將準確率救回 **+72.00%**。 |
| **5. 輪值 Merge Leader 自身作惡（繞過 Trimmed Mean）** | 68.50% | 29.00% | **18.83%** | **誠實揭露架構極限**：合約無法驗聚合過程，Leader 作惡將直接毒化全域模型。 |

本組實測數據清楚驗證了第三章的論點：Trimmed Mean 確實能有效抵禦明顯數值型梯度投毒（由 6.00% 救回至 78.00%），但面對輪值 Merge Leader 自身作惡時（驟降至 18.83%），僅靠區塊鏈身分驗證與截尾平均仍無法於事前根除，必須結合事後驗證集抽檢回滾機制或未來之 ZKML。

---

## 第六章、結論、研究限制與未來展望

本研究從批判性檢視「分散式算力是否真的需要區塊鏈」出發，透過 Peck (2017) 決策模型精準鎖定**跨機構高隱私 AI 協作（Swarm Learning）**，並針對官方 HPE 商業框架之「授權綁定悖論」與「原生隱私／抗投毒缺口」，設計並實作驗證了一套以 **Hyperledger Besu（QBFT、零 Gas、雙層白名單）** 為核心之開源三層解耦架構。

透過本次 Demo 的技術深入檢視與實測，本研究確立了三項關鍵工程結論：
1. **去商業綁定完全可行**：以 Apache 2.0 開源 Hyperledger Besu 搭配 `zeroBaseFee: true` 與 `permissions_config.toml` 白名單，即可在零手續費且無須發幣的前提下取代 HPE License Server。
2. **QBFT 去中心化驗簽具自證安全性**：聯盟內無單一驗簽中心，所有醫院 Validator 皆對交易層與 `extraData` 中的 `CommitSeals` 獨立執行 ECDSA 互驗，可 100% 攔截未授權偽造與 1-bit 竄改；配合合約有限狀態機亦能於 Leader 當機時零人工干預自動重選。
3. **誠實界定梯度投毒防禦之邊界**：Trimmed Mean 可防禦明顯放大／雜訊型梯度投毒（實測救回 72 個百分點），但區塊鏈本身無法於鏈上驗證梯度語意真假，面對輪值 Merge Leader 作惡、小規模高度 non-IID 截尾誤傷與隱蔽微擾（ALIE）攻擊仍存在根本極限。

未來工作將聚焦於兩大方向：(1) 在 `SwarmCoordinator.sol` 補齊「各院事後驗證集抽檢＋多數投票回滾（Rollback）」與違規節點自動剔除機制；(2) 持續追蹤跨院電子病歷標準化（如 FHIR / OMOP）與輕量級可驗證聚合（ZKML / TEE）之工程落地進展。

---

## 參考文獻

1. Warnat-Herresthal, S., Schultze, H., Shastry, K. L., et al. (2021). Swarm Learning for decentralized and confidential clinical machine learning. *Nature*, 594(7862), 265–270. https://pmc.ncbi.nlm.nih.gov/articles/PMC8189907/
2. Saldanha, O. L., Quirke, P., West, N. P., et al. (2022). Swarm learning for decentralized artificial intelligence in cancer histopathology. *Nature Medicine*, 28(6), 1232–1239. https://pmc.ncbi.nlm.nih.gov/articles/PMC9205774/
3. McMahan, B., Moore, E., Ramage, D., Hampson, S., & y Arcas, B. A. (2017). Communication-Efficient Learning of Deep Networks from Decentralized Data (FedAvg). *AISTATS 2017*. https://arxiv.org/abs/1602.05629
4. Swarm Learning: A Survey of Concepts, Applications, and Trends. (2025). *arXiv:2405.00556v2*. https://arxiv.org/html/2405.00556v2
5. Swarm learning network for privacy-preserving and collaborative orthopedic fracture diagnosis across 4 independent hospitals. (2025). *Frontiers in Medicine*, 12, 1534117. https://www.frontiersin.org/journals/medicine/articles/10.3389/fmed.2025.1534117/full
6. Privacy-preserving decentralized learning methods for biomedical applications. (2024). *PMC11408144*. https://pmc.ncbi.nlm.nih.gov/articles/PMC11408144/
7. Swarm Learning for Secure and Effective Industrial Federated Big Data Analytics (IFBDAchain). (2026). *ResearchGate*. https://www.researchgate.net/publication/383539423_Swarm_Learning_for_Secure_and_Effective_Industrial_Federated_Big_Data_Analytics
8. Blockchain-Based Continuous Knowledge Transfer in Decentralized Edge Computing. (2023). *MDPI Electronics*, 12(5), 1154. https://www.mdpi.com/2079-9292/12/5/1154
9. Decentralized Federated Learning: A Survey and Perspective. (2024). *arXiv:2306.01603v2*. https://arxiv.org/html/2306.01603v2
10. Privacy-preserving federated credit risk models (DP, HE, and Swarm Learning privacy analysis). (2026). *PMC12864762*. https://pmc.ncbi.nlm.nih.gov/articles/PMC12864762/
11. Blockchain-Based Swarm Learning for the Mitigation of Gradient Leakage in Federated Learning. (2023). *IEEE Access*, 11, 16549–16556. https://www.researchgate.net/publication/368579194_Blockchain-based_Swarm_Learning_for_the_mitigation_of_Gradient_Leakage_in_Federated_Learning
12. Galeon Clinical AI Briefing. (2026). *Structured Health Data: The Prerequisite for Clinical AI* (citing 2024 French Ministry of Health EHR survey). https://www.galeon.care/blog/structured-health-data-clinical-ai-2026
13. Frontiers in Blockchain. (2025). *Decentralized Physical Infrastructure Networks (DePIN) Tokenomics*. https://www.frontiersin.org/journals/blockchain/articles/10.3389/fbloc.2025.1644115/full
14. Ethereum Improvement Proposals & Technical Benchmarks: EIP-1087 (SSTORE Gas, https://eips.ethereum.org/EIPS/eip-1087); IPFS Forums CIDv1 Storage (2025, https://discuss.ipfs.tech/t/best-practices-for-storing-cidv1s-in-evm-smart-contracts/19399); Spark L2 Finality (2026, https://www.spark.money/tools/solana-vs-ethereum-for-stablecoins).
15. Peck, M. E. (2017). Do You Need a Blockchain? *IEEE Spectrum*, Oct 2017, p. 35.
16. Hyperledger Besu Official Documentation — QBFT Consensus, Zero-Gas Free Networks (`zeroBaseFee`), and Node/Account Permissioning. Linux Foundation Decentralized Trust. https://besu.hyperledger.org/
