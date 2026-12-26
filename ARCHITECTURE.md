---
tags: [架構, 視覺化, 索引]
date: 2026-05-24
summary: ResQ Hub 整個專案的視覺化架構——四張 mermaid 圖涵蓋邏輯架構、知識庫地圖、問題因果鏈、與既有方案的定位
---

# ResQ Hub 專案視覺化架構

> 目的：一份「看完就能掌握專案脈絡」的視覺地圖。
> 配套：[INDEX.md](INDEX.md)（導覽）｜[DECISIONS.md](DECISIONS.md)（決策與未決）｜[MAP.md](MAP.md)（tag 與關聯查表）
> 渲染：VS Code 需安裝「Markdown Preview Mermaid Support」擴充；GitHub 與 Obsidian 原生渲染
> 圖中部分節點可點擊跳到原檔（VS Code preview 內 cmd+click，或在 GitHub/Obsidian 上直接點）
> 維護：收工流程（`.claude/skills/wrap-up/`）會檢查本檔是否需要同步

---

## 0. 一頁總覽 — 整個專案在幹嘛

```mermaid
flowchart TB
    subgraph EXP["經驗層 (現場 anchor)"]
        F1["Basil 三次花蓮光復<br/>2025 馬太鞍溪堰塞湖溢流"]
        F2["45 萬人次志工馳援<br/>（季連成 2025/11/05 確認）"]
    end

    subgraph MOD["模式層 (research + framework)"]
        R["16+ 份研究文獻<br/>921 / 莫拉克 / 屏東八八 / 花蓮光復<br/>+ 國際比較"]
        FW["8 份 framework 文件<br/>使用者地圖｜問題地圖｜既有方案地圖｜設計原則<br/>戰略定位｜散兵辯論｜系統設計命題｜介入窗口"]
        SY["跨文件洞察<br/>A/B/C/D 四組結論"]
    end

    subgraph TOOL["工具層 (待建)"]
        V["Vision<br/>（定位已對齊，North Star 待寫）"]
        PRD["v1 PRD (未開始)"]
        APP["數位工具 (未開始)"]
    end

    subgraph PROP["Basil 4 個設計命題 ⚡"]
        P1["1. v1 不採用『媒合』框架"]
        P2["2. 目標是 SaaS（永遠在線）"]
        P3["3. 橫向溝通不是 v1 命題"]
        P4["4. 先想清楚問題 > 趕快做"]
    end

    EXP --> MOD
    R --> SY
    MOD --> TOOL
    PROP -.約束.-> TOOL
    EXP -.產生.-> PROP

    classDef exp fill:#fef3c7,stroke:#d97706,color:#92400e
    classDef mod fill:#dbeafe,stroke:#2563eb,color:#1e3a8a
    classDef tool fill:#dcfce7,stroke:#16a34a,color:#14532d
    classDef prop fill:#fce7f3,stroke:#db2777,color:#831843
    class F1,F2 exp
    class R,FW,SY mod
    class V,PRD,APP tool
    class P1,P2,P3,P4 prop
```

**讀法**：經驗層是錨點，模式層把它抽象化，工具層是輸出，而 Basil 的 4 個命題像橫梁——直接限制工具層的設計決策。

---

## 1. 專案邏輯架構 — 從現場到工具的推導鏈

```mermaid
flowchart LR
    A["🎯 核心問題<br/>『我現在過去<br/>是否真的還幫得上忙？』"]

    A --> B["經驗層<br/>現場觀察"]
    B --> B1["馬太鞍溪 3 次<br/>fieldwork"]
    B --> B2["4 個核心研究問題<br/>Q1 公民意願 / Q2 誰參與<br/>Q3 是否需治理 / Q4 如何切入"]

    B1 & B2 --> C["模式層<br/>知識綜合"]
    C --> C1["context<br/>16+ 篇文獻"]
    C --> C2["framework<br/>5 份策略文件"]
    C1 -.支撐.-> C2

    C2 --> D["v1 決策"]
    D --> D1["⏳ v1 場景 未定<br/>颱風 or 地震<br/>（U-07）"]
    D --> D2["✅ 設計中心<br/>不以組織歸屬當入場門檻<br/>（D-01/D-02）"]
    D --> D3["✅ 範圍策略<br/>現場資訊最大公約數<br/>橫向溝通排後（D-07）"]
    D --> D5["⛔ 射程外<br/>物資/收容/醫療 中高耦合<br/>（U-06）"]

    D --> D4["✅ 介入窗口<br/>T+72h ~ T+3w<br/>（D-05，2026-09-01）"]

    D1 & D2 & D3 & D4 & D5 --> E["⚡ Basil 4 命題<br/>約束/反向修剪"]

    E --> F["工具層<br/>output/"]
    F --> F1["vision.md<br/>（Positioning 已對齊）"]
    F --> F2["prototype/ + spec/<br/>（01 單機兵推可玩；02 多人版規劃中）"]

    classDef anchor fill:#fef3c7,stroke:#d97706
    classDef layer fill:#dbeafe,stroke:#2563eb
    classDef decision fill:#dcfce7,stroke:#16a34a
    classDef constraint fill:#fce7f3,stroke:#db2777
    classDef output fill:#e0e7ff,stroke:#6366f1
    class A anchor
    class B,C layer
    class D,D1,D2,D3,D4,D5 decision
    class E constraint
    class F,F1,F2 output

    click B1 "knowledge/fieldwork/馬太鞍溪觀察_basil_2026.md" "開啟馬太鞍溪觀察"
    click B2 "knowledge/fieldwork/馬太鞍溪觀察_basil_2026.md" "開啟馬太鞍溪觀察（含 4 個研究問題）"
    click C2 "knowledge/framework/戰略定位.md" "開啟戰略定位（5 framework 文件的綜合）"
    click D1 "DECISIONS.md" "U-07 v1 場景未定"
    click D2 "knowledge/framework/散兵與組織的門檻辯論.md" "v1 用戶選擇的收斂辯論"
    click D4 "knowledge/framework/介入窗口_時間軸.md" "介入窗口的定義"
    click D3 "DECISIONS.md" "D-07 範圍策略"
    click D5 "DECISIONS.md" "U-06 中高耦合子系統"
    click E "knowledge/fieldwork/馬太鞍溪觀察_basil_2026.md" "Basil 4 命題在馬太鞍溪觀察第五段"
    click F1 "output/vision.md" "開啟 vision.md"
```

**讀法**：左→右是時間/邏輯先後。核心問題（左）是 vision 的真正錨點；Basil 4 命題（中右）會對 v1 決策做最後一次修剪，再進工具層。

---

## 2. 知識庫文件地圖（自動生成）

<!-- AUTO:kb-map:start -->
```mermaid
flowchart TB
    subgraph RAW["📥 raw/（不進 git）"]
        RP["PDF 與筆記原始檔"]
    end

    subgraph CTX["📚 knowledge/context/ — 43 份文獻"]
        direction TB
        subgraph HIGH["⭐ 高度相關（v1 必讀）"]
            N2["什麼身體狀況不要去清淤_2026"]
            N4["光復家戶清淤官方進度_2025"]
            N5["公開家戶名單的代價_2026"]
            N6["公開擁擠資訊後人往哪去_2026"]
            N7["公開需求與擠爆_2026"]
            N8["到了按一下的轉換率_2026"]
            N9["呂朝賢集集地震志工_2008"]
            N10["國外志工協作平台與實務_2026 ⚠️"]
            N13["屋主不在時怎麼取得同意_2026"]
            N14["屏東八八社工_2012"]
            N15["平時誰顧災害協作系統_2026"]
            N17["志工何時決定與資訊前置時間_2026"]
            N18["志工分布不均_文獻與案例_2026"]
            N19["志工的健康安全與保險_2026"]
            N20["志工願不願意用協調工具_2026"]
            N22["戶級需求資料從哪來_2026"]
            N23["指揮控制與自組織_正反文獻_2026"]
            N24["捐血公開缺血與已足夠_2026"]
            N25["數位化平台論文_2019"]
            N28["林萬億_想想花蓮_2025"]
            N29["楊永年八八水災體系_2009"]
            N30["災區勞動防中暑與喝水_2026"]
            N31["災區物資過剩與分配做法_2026"]
            N34["破傷風疫苗出發前多久打_2026"]
            N35["稀缺時公開與閘門_2026"]
            N36["能登自粛與事前登錄_2026"]
            N37["自發性志工研究全貌_2026"]
            N40["鄭宇君社群媒體公民參與_2014"]
            N42["馬太鞍溪實際使用工具盤點_2025"]
        end
        subgraph MID["中度相關"]
            N1["NCDR脈絡與後續行動_2026"]
            N3["光復交通中斷與管制_2025"]
            N12["大洋流車掃地圖_2026"]
            N16["強韌台灣計畫_2022"]
            N21["慈濟莫拉克教育援助志工_2013"]
            N26["未滿18歲去災區當志工_2026"]
            N38["衛福部志工人力整合平台_2026"]
            N41["鄭阡妤緊急應變制度_2014"]
            N43["黃盈豪跨文化社工_2010"]
        end
        subgraph LOW["歸檔"]
            N11["夏傳位空間正義_2022"]
            N27["李臨鳳社政體系災害救助_2003"]
            N33["王銘福派遣軍隊救援_2008"]
            N39["謝志強災害防救法_2014"]
        end
        subgraph PARK["⏸ 平行主題"]
            N32["災害風險治理_平行主題stub"]
        end
    end

    subgraph FW["🧭 knowledge/framework/ — 8 份"]
        N47["介入窗口_時間軸"]
        N48["使用者地圖 ⚠️"]
        N49["問題地圖 ⚠️"]
        N50["戰略定位 ⚠️"]
        N51["散兵與組織的門檻辯論 ⚠️"]
        N52["既有方案地圖"]
        N53["設計原則 ⚠️"]
        N54["資訊協作層_系統設計命題 ⚠️"]
    end

    subgraph FLD["🥾 knowledge/fieldwork/ — 3 份"]
        N44["馬太鞍溪觀察_basil_2026 ⚠️"]
        N45["馬太鞍溪訪談題綱_情報志工_2026"]
        N46["馬太鞍溪訪談題綱_物資_2026"]
    end

    subgraph SYN["🔬 knowledge/synthesis/"]
        N55["跨文件洞察"]
    end

    subgraph OUT["📦 output/ + 決策"]
        N74["vision ⚠️"]
        N75["出處與著作權"]
        PRD["prototype/ + spec/"]
        DEC["DECISIONS.md"]
    end

    RAW ==>|處理| CTX
    HIGH --> FW
    MID -.補充.-> FW
    LOW -.補充.-> FW
    PARK -.補充.-> FW
    HIGH --> SYN
    SYN --> OUT
    FLD ==>|錨點| FW
    FLD ==>|錨點| OUT
    FW --> OUT
    OUT --> DEC
    DEC --> PRD

    classDef high fill:#fef3c7,stroke:#d97706
    classDef mid fill:#dbeafe,stroke:#2563eb,color:#1e3a8a
    classDef low fill:#f3f4f6,stroke:#6b7280
    classDef fw fill:#dcfce7,stroke:#16a34a
    classDef fld fill:#fce7f3,stroke:#db2777
    classDef syn fill:#ede9fe,stroke:#7c3aed
    classDef out fill:#e0e7ff,stroke:#6366f1
    class N47,N48,N49,N50,N51,N52,N53,N54 fw
    class N44,N45,N46 fld
    class N55 syn
    class N74,N75 out
    class PRD,DEC out
    class N2,N4,N5,N6,N7,N8,N9,N10,N13,N14,N15,N17,N18,N19,N20,N22,N23,N24,N25,N28,N29,N30,N31,N34,N35,N36,N37,N40,N42 high
    class N1,N3,N12,N16,N21,N26,N38,N41,N43 mid
    class N11,N27,N33,N39 low
    class N32 low

    click N1 "knowledge/context/NCDR脈絡與後續行動_2026.md" "開啟原檔"
    click N2 "knowledge/context/什麼身體狀況不要去清淤_2026.md" "開啟原檔"
    click N3 "knowledge/context/光復交通中斷與管制_2025.md" "開啟原檔"
    click N4 "knowledge/context/光復家戶清淤官方進度_2025.md" "開啟原檔"
    click N5 "knowledge/context/公開家戶名單的代價_2026.md" "開啟原檔"
    click N6 "knowledge/context/公開擁擠資訊後人往哪去_2026.md" "開啟原檔"
    click N7 "knowledge/context/公開需求與擠爆_2026.md" "開啟原檔"
    click N8 "knowledge/context/到了按一下的轉換率_2026.md" "開啟原檔"
    click N9 "knowledge/context/呂朝賢集集地震志工_2008.md" "開啟原檔"
    click N10 "knowledge/context/國外志工協作平台與實務_2026.md" "開啟原檔"
    click N11 "knowledge/context/夏傳位空間正義_2022.md" "開啟原檔"
    click N12 "knowledge/context/大洋流車掃地圖_2026.md" "開啟原檔"
    click N13 "knowledge/context/屋主不在時怎麼取得同意_2026.md" "開啟原檔"
    click N14 "knowledge/context/屏東八八社工_2012.md" "開啟原檔"
    click N15 "knowledge/context/平時誰顧災害協作系統_2026.md" "開啟原檔"
    click N16 "knowledge/context/強韌台灣計畫_2022.md" "開啟原檔"
    click N17 "knowledge/context/志工何時決定與資訊前置時間_2026.md" "開啟原檔"
    click N18 "knowledge/context/志工分布不均_文獻與案例_2026.md" "開啟原檔"
    click N19 "knowledge/context/志工的健康安全與保險_2026.md" "開啟原檔"
    click N20 "knowledge/context/志工願不願意用協調工具_2026.md" "開啟原檔"
    click N21 "knowledge/context/慈濟莫拉克教育援助志工_2013.md" "開啟原檔"
    click N22 "knowledge/context/戶級需求資料從哪來_2026.md" "開啟原檔"
    click N23 "knowledge/context/指揮控制與自組織_正反文獻_2026.md" "開啟原檔"
    click N24 "knowledge/context/捐血公開缺血與已足夠_2026.md" "開啟原檔"
    click N25 "knowledge/context/數位化平台論文_2019.md" "開啟原檔"
    click N26 "knowledge/context/未滿18歲去災區當志工_2026.md" "開啟原檔"
    click N27 "knowledge/context/李臨鳳社政體系災害救助_2003.md" "開啟原檔"
    click N28 "knowledge/context/林萬億_想想花蓮_2025.md" "開啟原檔"
    click N29 "knowledge/context/楊永年八八水災體系_2009.md" "開啟原檔"
    click N30 "knowledge/context/災區勞動防中暑與喝水_2026.md" "開啟原檔"
    click N31 "knowledge/context/災區物資過剩與分配做法_2026.md" "開啟原檔"
    click N32 "knowledge/context/災害風險治理_平行主題stub.md" "開啟原檔"
    click N33 "knowledge/context/王銘福派遣軍隊救援_2008.md" "開啟原檔"
    click N34 "knowledge/context/破傷風疫苗出發前多久打_2026.md" "開啟原檔"
    click N35 "knowledge/context/稀缺時公開與閘門_2026.md" "開啟原檔"
    click N36 "knowledge/context/能登自粛與事前登錄_2026.md" "開啟原檔"
    click N37 "knowledge/context/自發性志工研究全貌_2026.md" "開啟原檔"
    click N38 "knowledge/context/衛福部志工人力整合平台_2026.md" "開啟原檔"
    click N39 "knowledge/context/謝志強災害防救法_2014.md" "開啟原檔"
    click N40 "knowledge/context/鄭宇君社群媒體公民參與_2014.md" "開啟原檔"
    click N41 "knowledge/context/鄭阡妤緊急應變制度_2014.md" "開啟原檔"
    click N42 "knowledge/context/馬太鞍溪實際使用工具盤點_2025.md" "開啟原檔"
    click N43 "knowledge/context/黃盈豪跨文化社工_2010.md" "開啟原檔"
    click N44 "knowledge/fieldwork/馬太鞍溪觀察_basil_2026.md" "開啟原檔"
    click N45 "knowledge/fieldwork/馬太鞍溪訪談題綱_情報志工_2026.md" "開啟原檔"
    click N46 "knowledge/fieldwork/馬太鞍溪訪談題綱_物資_2026.md" "開啟原檔"
    click N47 "knowledge/framework/介入窗口_時間軸.md" "開啟原檔"
    click N48 "knowledge/framework/使用者地圖.md" "開啟原檔"
    click N49 "knowledge/framework/問題地圖.md" "開啟原檔"
    click N50 "knowledge/framework/戰略定位.md" "開啟原檔"
    click N51 "knowledge/framework/散兵與組織的門檻辯論.md" "開啟原檔"
    click N52 "knowledge/framework/既有方案地圖.md" "開啟原檔"
    click N53 "knowledge/framework/設計原則.md" "開啟原檔"
    click N54 "knowledge/framework/資訊協作層_系統設計命題.md" "開啟原檔"
    click N55 "knowledge/synthesis/跨文件洞察.md" "開啟原檔"
    click N56 "knowledge/文獻處理進度.md" "開啟原檔"
    click N57 "knowledge/案例比較表.md" "開啟原檔"
    click N58 "knowledge/研究方向.md" "開啟原檔"
    click N59 "knowledge/研究清單.md" "開啟原檔"
    click N60 "knowledge/研究要幫忙的決定.md" "開啟原檔"
    click N61 "output/handbook/出發前.md" "開啟原檔"
    click N62 "output/knowledge/公開名單有什麼代價.md" "開啟原檔"
    click N63 "output/knowledge/哪裡會沒人去.md" "開啟原檔"
    click N64 "output/knowledge/大量志工湧入時會發生什麼.md" "開啟原檔"
    click N65 "output/knowledge/志工的保險與安全.md" "開啟原檔"
    click N66 "output/knowledge/我們的論點現在站在哪.md" "開啟原檔"
    click N67 "output/knowledge/政府怎麼面對自發來的志工.md" "開啟原檔"
    click N68 "output/knowledge/派工有沒有用.md" "開啟原檔"
    click N69 "output/knowledge/研究怎麼做.md" "開啟原檔"
    click N70 "output/spec/角色輪廓.md" "開啟原檔"
    click N71 "output/spec/設計系統.md" "開啟原檔"
    click N72 "output/spec/資料模型與狀態機.md" "開啟原檔"
    click N73 "output/tool-research/可能可以怎麼做.md" "開啟原檔"
    click N74 "output/vision.md" "開啟原檔"
    click N75 "output/出處與著作權.md" "開啟原檔"
    click DEC "DECISIONS.md" "開啟原檔"
```
<!-- AUTO:kb-map:end -->

**讀法**：raw 進來 → context 抽取 → 高度相關文獻同時餵養 framework 與 synthesis → framework + fieldwork 產出 vision，決策沉澱進 DECISIONS.md 後才進 PRD。**fieldwork 是 vision 的真正錨點**，不是 framework。

framework 內部有一條主脊：**散兵辯論（為什麼）→ 系統設計命題（怎麼運作）→ 介入窗口（何時運作）**。

**互動**：每個文件節點都可點擊跳到原檔（VS Code preview 內 cmd/ctrl+click；GitHub/Obsidian 直接點）。

**這張圖是生成物**——節點清單由 `scripts/kb.py` 從各文件的 `priority` 自動產生，新增文件不用手改圖。
邊只畫粗結構流；⚠️ 標記代表該檔有未處理的 `revision_pending`。**逐條關聯在 [MAP.md](MAP.md)**，畫進圖裡會變毛球。

---

## 3. 從問題到解方的因果鏈 — 為什麼 ResQ Hub 是這個方向

```mermaid
flowchart TB
    subgraph PROBS["10 個結構性問題（多數 14-26 年沒解）"]
        direction LR
        PP1["P1 物資統合失靈<br/>26 年"]
        PP2["P2 災情回報過載<br/>16 年"]
        PP3["P3 LINE 群組混亂<br/>11 年"]
        PP4["P4 組織間互踢"]
        PP5["P5 公所量能不足"]
        PP6["P6 災變教育空白"]
        PP7["P7 NGO 募款競爭"]
        PP8["P8 媒體填補真空"]
        PP9["P9 公務員流動率"]
        PP10["P10 中央不能接管<br/>(法理)"]
    end

    subgraph WHY["為何沒解（5 個結構原因）"]
        W1["體制慣性<br/>沉沒成本"]
        W2["政治化<br/>中央地方角力"]
        W3["NGO 競爭<br/>揭露 vs 募款"]
        W4["無人有權強制"]
        W5["教育成本長期投入"]
    end

    PROBS --> WHY

    WHY --> SPACE["⭐ 民間替代方案的空間真實存在<br/>政府/大型 NGO 不能/不會碰<br/>= ResQ Hub 法理 + 結構切入點"]

    SPACE --> STRAT["4 個切入策略"]
    STRAT --> S1["① 不再加系統<br/>補 LINE 的盲點"]
    STRAT --> S2["② 物資需求即時可見<br/>不要 NGO 揭露庫存"]
    STRAT --> S3["③ 災後協作期專屬<br/>不跟災時方案撞"]
    STRAT --> S4["④ 零門檻入口<br/>繞過訓練要求"]

    S1 & S2 & S3 & S4 --> V1["📦 v1 對焦<br/>P1 + P2 + P3<br/>= 物資 + 災情回報 + LINE 盲點"]

    V1 --> CAUTION["⚠️ Basil 4 命題二次修剪<br/>① 不做媒合<br/>② 必須 SaaS<br/>③ 暫不做橫向溝通<br/>④ 先想清楚問題"]

    CAUTION --> FINAL["🎯 v1 PRD 雛形<br/>（待 vision 重寫後展開）"]

    classDef prob fill:#fee2e2,stroke:#dc2626
    classDef why fill:#fef3c7,stroke:#d97706
    classDef space fill:#dcfce7,stroke:#16a34a,color:#14532d
    classDef strat fill:#dbeafe,stroke:#2563eb
    classDef caution fill:#fce7f3,stroke:#db2777
    classDef final fill:#e0e7ff,stroke:#6366f1
    class PP1,PP2,PP3,PP4,PP5,PP6,PP7,PP8,PP9,PP10 prob
    class W1,W2,W3,W4,W5 why
    class SPACE space
    class S1,S2,S3,S4 strat
    class CAUTION caution
    class FINAL,V1 final

    click PP1 "knowledge/framework/問題地圖.md" "P1 物資統合失靈"
    click PP2 "knowledge/framework/問題地圖.md" "P2 災情回報過載"
    click PP3 "knowledge/framework/問題地圖.md" "P3 LINE 群組混亂"
    click PP4 "knowledge/framework/問題地圖.md" "P4 組織間互踢"
    click PP5 "knowledge/framework/問題地圖.md" "P5 公所量能不足"
    click PP6 "knowledge/framework/問題地圖.md" "P6 災變教育空白"
    click PP7 "knowledge/framework/問題地圖.md" "P7 NGO 募款競爭"
    click PP8 "knowledge/framework/問題地圖.md" "P8 媒體填補真空"
    click PP9 "knowledge/framework/問題地圖.md" "P9 公務員流動率"
    click PP10 "knowledge/framework/問題地圖.md" "P10 中央不能接管"
    click SPACE "knowledge/framework/既有方案地圖.md" "民間切入空間在既有方案地圖"
    click S1 "knowledge/framework/戰略定位.md" "補 LINE 盲點"
    click S2 "knowledge/framework/戰略定位.md" "物資需求即時可見化"
    click S3 "knowledge/framework/戰略定位.md" "災後協作期專屬"
    click S4 "knowledge/framework/戰略定位.md" "零門檻入口"
    click V1 "knowledge/framework/戰略定位.md" "v1 對焦在戰略定位"
    click CAUTION "knowledge/fieldwork/馬太鞍溪觀察_basil_2026.md" "Basil 4 命題在馬太鞍溪觀察"
    click FINAL "output/vision.md" "vision 重寫後展開 v1 PRD"
```

**讀法**：上→下是推導順序。10 個問題的「為何沒解」反過來定義了民間能切入的空間；4 個切入策略再交叉產生 v1 焦點，最後被 Basil 4 命題二次修剪。

---

## 4. ResQ Hub 與既有方案 — 空白疊圖

```mermaid
flowchart TB
    subgraph MATRIX["既有方案 × 階段矩陣"]
        direction TB

        subgraph G["🏛 政府/學研"]
            G1["NCDR 情資整合<br/>2015-"]:::gov
            G2["強韌台灣計畫<br/>2022-2026"]:::gov
            G3["防災士制度"]:::gov
            G4["災防法框架"]:::gov
        end

        subgraph NGO["🤝 大型 NGO"]
            NGO1["慈濟模型<br/>(組織內)"]:::ngo
            NGO2["紅十字會等<br/>(各自為政)"]:::ngo
        end

        subgraph CIV["📡 民間平台"]
            CIV1["莫拉克災情支援網<br/>2009<br/>(一次性)"]:::civ
            CIV2["莫拉克災情地圖<br/>2009"]:::civ
            CIV3["數位文化協會<br/>2009"]:::civ
            CIV4["光復超人 2025<br/>v3.0 post-recovery<br/>（使用數字未公開，見 R-04）"]:::civ
            CIV5["慈濟災害圖資平台<br/>2025"]:::civ
            CIV6["Crisis Cleanup 🇺🇸<br/>(工單模式)"]:::civ
        end

        subgraph GAP["🎯 散兵 + 小 NGO + 受災民眾"]
            GAP1["❌ 災前：無方案"]:::gap
            GAP2["❌ 災時橫向協作：缺"]:::gap
            GAP3["❌ 災後協作期：幾乎沒有"]:::gap
            HUB["🟢 ResQ Hub 切入"]:::hub
        end
    end

    G -.覆蓋.-> ST1["災前 + 災時<br/>政府視角"]
    NGO -.覆蓋.-> ST2["全階段<br/>但僅組織內"]
    CIV -.覆蓋.-> ST3["災時<br/>不持續 / 或競合"]
    HUB -.補位.-> ST4["災後協作期<br/>民間生態橫向協作"]

    HUB --> Q["🔥 策略問題<br/>ResQ Hub vs 光復超人<br/>是什麼關係？"]

    classDef gov fill:#dbeafe,stroke:#2563eb,color:#1e3a8a
    classDef ngo fill:#fef3c7,stroke:#d97706,color:#92400e
    classDef civ fill:#dcfce7,stroke:#16a34a,color:#14532d
    classDef gap fill:#fee2e2,stroke:#dc2626,color:#7f1d1d
    classDef hub fill:#fce7f3,stroke:#db2777,color:#831843,stroke-width:3px
    classDef stage fill:#f3f4f6,stroke:#6b7280
    class ST1,ST2,ST3,ST4 stage
    class Q hub

    click G1 "knowledge/context/數位化平台論文_2019.md" "NCDR 計畫詳細分析"
    click G2 "knowledge/context/強韌台灣計畫_2022.md" "強韌台灣計畫整理"
    click G3 "knowledge/context/強韌台灣計畫_2022.md" "防災士制度（屬強韌台灣子計畫）"
    click G4 "knowledge/context/謝志強災害防救法_2014.md" "災防法的法理分析"
    click NGO1 "knowledge/context/慈濟莫拉克教育援助志工_2013.md" "慈濟動員模型"
    click CIV1 "knowledge/context/鄭宇君社群媒體公民參與_2014.md" "莫拉克災情支援網案例"
    click CIV2 "knowledge/context/鄭宇君社群媒體公民參與_2014.md" "莫拉克災情地圖案例"
    click CIV3 "knowledge/context/鄭宇君社群媒體公民參與_2014.md" "數位文化協會案例"
    click CIV4 "knowledge/context/馬太鞍溪實際使用工具盤點_2025.md" "光復超人現況"
    click CIV5 "knowledge/context/馬太鞍溪實際使用工具盤點_2025.md" "慈濟災害圖資平台"
    click CIV6 "knowledge/context/國外志工協作平台與實務_2026.md" "Crisis Cleanup 工單模式"
    click HUB "knowledge/framework/戰略定位.md" "ResQ Hub 切入點定位"
    click Q "knowledge/context/馬太鞍溪實際使用工具盤點_2025.md" "ResQ Hub vs 光復超人策略問題"
```

### 學界共識方向：command-control → cooperate-coordinate

```mermaid
flowchart LR
    A1["Dismissing<br/>漠視"]:::bad
    A2["Directing<br/>指派"]:::bad
    A3["Cooperating<br/>合作"]:::mid
    A4["Coordinating<br/>協調"]:::good
    A5["Collaborating<br/>協力"]:::best

    A1 --> A2 --> A3 --> A4 --> A5

    OLD["⬇ 失敗的舊典範"] -.-> A1
    OLD -.-> A2
    NEW["⬆ 學界共識方向<br/>需『信任的中介組織』做基礎設施"] -.-> A4
    NEW -.-> A5
    NEW2["💡 台灣缺中介組織<br/>= ResQ Hub 可能位置"] -.-> A5

    classDef bad fill:#fee2e2,stroke:#dc2626
    classDef mid fill:#fef3c7,stroke:#d97706
    classDef good fill:#dcfce7,stroke:#16a34a
    classDef best fill:#fce7f3,stroke:#db2777,stroke-width:3px

    click A1 "knowledge/context/國外志工協作平台與實務_2026.md" "5 級光譜詳述"
    click A2 "knowledge/context/國外志工協作平台與實務_2026.md" "5 級光譜詳述"
    click A3 "knowledge/context/國外志工協作平台與實務_2026.md" "5 級光譜詳述"
    click A4 "knowledge/context/國外志工協作平台與實務_2026.md" "5 級光譜詳述"
    click A5 "knowledge/context/國外志工協作平台與實務_2026.md" "5 級光譜詳述"
    click NEW "knowledge/context/國外志工協作平台與實務_2026.md" "中介組織討論"
    click NEW2 "knowledge/framework/戰略定位.md" "ResQ Hub 在戰略上的位置"
```

**讀法**：第一張圖橫向疊四類方案、縱向是階段；唯一沒被任何方案覆蓋的格子是「散兵+小NGO+受災民眾 × 災後協作期」——就是 ResQ Hub 的位置。第二張圖是學界對「應該怎麼對待自發志工」的共識光譜——ResQ Hub 對應的位置是「協調/協力」端。

**互動**：圖 1、3、4 與光譜圖中的關鍵節點都可點擊跳到對應 framework 或 context 文件。

---

## 7. 現在在哪 — 三層與進度（2026-10-01）

> 迷路時看這張。上層工具裡的階段由左到右；「志工頁互動版」是現在的位置。

```mermaid
flowchart TB
    subgraph TOOL["上層 · 工具（現在在這一層）"]
        direction LR
        R["問題與角色<br/>D-15 問題＝沒有人知道<br/>D-16 家戶同意"] --> S["規格<br/>隨討論修"] --> M["志工頁互動版<br/>可以點、規則有測試（D-18）<br/>長相有基準圖（D-19）"] --> P1["單機兵推 v0<br/>可玩；尚未加同意層"] --> P2["多人兵推<br/>只有規劃；Firebase 已選未執行"] --> W["工作坊<br/>還沒"]
    end
    HB["中層 · 手冊<br/>已決定（D-14），未開始；材料在底層"]
    KB["底層 · 知識庫<br/>22 份文獻＋口述（單一觀察者，待驗證）"]
    DEC["DECISIONS<br/>D-01～D-19 · U-01～U-19"]
    TOOL --- HB --- KB
    DEC -.- TOOL
    DEC -.- KB
    click R "output/spec/角色輪廓.md" "開啟原檔"
    click M "output/prototype/03-志工頁/README.md" "開啟原檔"
    click S "output/spec/資料模型與狀態機.md" "開啟原檔"
    click P1 "output/prototype/01-兵推/README.md" "開啟原檔"
    click P2 "output/prototype/02-兵推多人/README.md" "開啟原檔"
    click DEC "DECISIONS.md" "開啟原檔"
```

---

## 8. 多人兵推的架構（規劃中，D-10／D-11）

> 只有最下面那一格會換：兵推模式接模擬器，災時模式接真後端；畫面與規則不動。

```mermaid
flowchart TB
    H["Firebase Hosting<br/>只發檔案，五個頁面"]
    H --> V["志工頁<br/>手機"]
    H --> M["中繼站頁<br/>筆電（備案管道）"]
    H --> RM["遠端頁<br/>桌機（第二場）"]
    H --> HO["主持台<br/>大螢幕；模擬器只在這裡跑"]
    V --> SH
    M --> SH
    RM --> SH
    HO --> SH
    SH["共用程式 shared.js（留）<br/>資料模型・狀態規則・資料層接縫"]
    SH <--> DB["Realtime Database（丟）<br/>每場一個房間：reports 只增不改、人人可寫<br/>clock／meta／events 只有主持台能寫"]
```

---

## 待解問題與維護

**待解問題不列在這裡**——單一真相在 [DECISIONS.md](DECISIONS.md)（第二節「未決」按阻塞程度排序）。這裡重複一份只會漂移。

**本檔何時要更新**：新文件進 `knowledge/` → 圖 2；決策變動 → 圖 1、圖 3；發現新的既有方案 → 圖 4；fieldwork 新觀察 → 圖 2。
收工流程（`.claude/skills/wrap-up/`）的「矛盾偵測」步驟會檢查這件事。

**設計約束**：本檔的價值在「一張圖看完整個專案」。
- **圖 0／1／3／4 是概念圖，超過 20 個節點就拆**——它們要能被一眼看懂。
- **圖 2 是知識庫地圖，會隨文獻數線性成長**（目前約 30 個節點），不受此限；但若超過 40 個節點，應把 `archive` 優先度的文獻收成單一節點。
