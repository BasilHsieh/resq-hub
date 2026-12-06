---
name: wrap-up
description: ResQ Hub 的 session 收尾流程——把這次對話產生的有價值結論寫進知識庫、維護文件之間的關聯、跑一致性檢查、commit 並開 PR（預設不 merge；Basil 明確說「你 merge」且檢查都過了才 merge）。當 Basil 說「收工」「可以了」「今天到這」「開 PR」「幫我 commit」，或一段實質工作告一段落時使用。
---

# 收工流程

把一次對話的成果**固化進知識庫**，然後開 PR；要不要 merge 由 Basil 決定。

**鐵則**：預設只開 PR，**不 merge**。要不要 merge 是 Basil 的決定：只有他明確說「你 merge」，而且 PR 上的檢查全部通過，Claude 才 merge（D-13 補）。檢查沒過就回報，不 merge。

---

## 步驟

### 1. 盤點這個 session 產生了什麼

先看做了什麼：

```bash
git status --short && git diff --stat
```

然後回頭掃這次對話，把產出分成三類：

| 類 | 例子 | 去哪 |
|---|---|---|
| **決策** | 選了 A 否決了 B、確認了範圍、推翻了先前結論 | `DECISIONS.md` |
| **知識** | 新文獻整理、新的跨文件結論、新框架、田野觀察 | `knowledge/` 對應子目錄 |
| **過程** | 辯論的轉折、被推翻的假設、放棄的路徑 | 寫進對應文件的「思考歷程」段 |

> **「過程」不要丟掉。** 這個 repo 最終要交給別人實作——「為什麼否決了 B」比「選了 A」更值錢。一個被推翻的假設值得寫一段。
>
> **不確定某個討論算不算有價值就問 Basil**，不要自行假設。

### 2. 寫進文件

- 新文件放進 `knowledge/{context,framework,fieldwork,synthesis}/`，frontmatter 必須有 `tags` `date` `summary` `priority`；`context/` 另外必填 `citation`（完整可查證出處——`raw/` 不進 git，只寫路徑等於沒有出處）
- `priority` 值：`high`（v1 必讀）／`normal`／`archive`（已被涵蓋）／`parked`（平行主題暫緩）
- 既有文件的重大更新：在 frontmatter 加 `revision_pending:` 條列，說明**因為什麼**要修訂什麼，並寫出它關係到哪個決定的編號（D-XX 或 U-XX）——`kb.py` 照編號把旗子歸堆（清單在研究清單「待修訂的旗子」）。**收工時不關旗、不問 Basil 要不要處理**：只在他要動那一塊功能、或某條論點的三段有一段變了方向時，用一頁討論單談（D-20 的 2026-12-06 補第 8 點）

### 3. 維護關聯（這步最容易被跳過，別跳）

每份 knowledge 文件底部都有 `## 關聯` 區塊，**這是文件關係的唯一真相**（INDEX 的關聯圖只是它的彙整）。

格式固定，腳本會解析：

```markdown
## 關聯

- **支撐** [對方檔名](相對路徑.md) — 一句話說明這個關係
```

關係字彙（定義在 `scripts/kb.py` 的 `VALID_RELATIONS`）：

| 正向 | 反向 | 意思 |
|---|---|---|
| `支撐` | `依據` | 證據支持對方的論點 |
| `錨定` | `依據` | 第一手田野錨定對方的推論 |
| `反駁` | `反駁` | 與對方的結論直接衝突（對稱） |
| `修訂` | `待修訂` | 對方需因本文件修改 |
| `延伸` | `前身` | 接續對方往下談 |
| `取代` | `已被取代` | 已涵蓋對方，對方僅存查 |
| `對照` | `對照` | 同主題的不同視角（對稱） |

**加一條關聯就是加兩條**——來源寫正向，對象寫反向。腳本會抓出只有單向的。

問自己：這份新文件**反駁了什麼、支撐了什麼、讓什麼需要修訂**？三個都答不出來，可能它還沒被真的讀進知識庫。

### 4. 跑腳本

```bash
python3 scripts/kb.py all
```

- 重新生成 `INDEX.md` 的三個 AUTO 區塊（**不要手改那些區塊**）
- 檢查壞連結、缺 frontmatter、單向關聯、研究筆記的四關紀錄；印出待修訂的旗子總數與「證據變了，待改寫」的頁（對外發布的頁證據變了是錯誤）

**❌ 錯誤必須全部修掉。⚠️ 提醒要逐條看過**——有些是真問題（單向關聯、壞連結），有些是刻意保留的狀態（待修訂的旗子是研究狀態，不是 bug；草稿頁的「證據變了，待改寫」是提醒，等 Basil 開口或要發布前才改寫，不在收工時順手改）。

同一份檢查在 CI 上會對每個 PR 再跑一次（`.github/workflows/kb-check.yml`），而且會驗證索引是最新的——**沒跑 `index` 就 commit，PR 會被擋下來**。

### 5. 矛盾偵測（腳本抓不到，只有你能做）

這是最有價值的一步。檢查這次的新結論有沒有跟既有敘述打架：

- `output/vision.md` 還在講被推翻的方向嗎？（**這是最危險的一處**——output 是唯一的對外層）
- `README.md` 的「目前狀態」還準嗎？
- **給人看的三層**（`output/handbook/`、`output/knowledge/`、`output/tool-research/`）有沒有哪一頁還在講被推翻的結論？用 `grep -rl "<這次改到的研究筆記或決策編號>" output/` 找受影響的頁；這三層會上網站，比 vision 更容易被外人看到。
- 改了會上網站的頁：`python3 scripts/site.py` 建得起來嗎？新的頁有 `slug` 嗎？
- 改了志工頁的規則或畫面：`node --test "output/prototype/03-志工頁/app/rules.test.js"` 過了嗎？畫面有變的話，基準圖照 03-志工頁 README 第 5 節處理（先給 Basil 看前後對照，他點頭才更新）。
- `INDEX.md` 手寫的「目錄結構」與「從這裡開始」還跟實際的資料夾一致嗎？（新增了資料夾、skill 或腳本就要改。）
- `knowledge/framework/` 有沒有段落跟新決策衝突？
- `ARCHITECTURE.md` 的圖需要更新嗎？（新文件進 knowledge → 圖 2；決策變動 → 圖 1、圖 3；新方案 → 圖 4）

**找到矛盾就修掉，或明確標記為「已知張力」並寫進 DECISIONS.md。** 不要放著。

### 6. 更新 DECISIONS.md

- 新決策：加一條 `D-XX`，寫清楚**決定什麼／否決了什麼／為什麼／依據哪份文件**
- 舊決策被推翻：**不刪**，標記「已推翻」並寫明推翻者
- 新的未決問題：加進第二節，按阻塞程度排序

### 7. Commit 並開 PR

commit message 用繁體中文，寫清楚這個 session 的實質產出（不是檔案清單）。Basil 不需要確認 message。

```bash
git add -A && git commit -m "$(cat <<'MSG'
<一行摘要>

<這個 session 的實質產出，2-5 條>

<署名行：照這個 session 開頭系統給的那一行 Co-Authored-By 原樣貼上，不要自己寫模型名稱>
MSG
)"
git push -u origin HEAD
gh pr create --title "<標題>" --body "<內容>"
```

PR body 要寫：**做了什麼／為什麼／有哪些需要 Basil 判斷的地方**。

最後回報 PR 連結。**預設不 merge。**

Basil 明確說「你 merge」時：

```bash
gh pr checks <PR 編號>          # 全部 pass 才往下；有失敗或還在跑，就回報，不 merge
gh pr merge <PR 編號> --merge   # 跟過去的 PR 一樣留 merge commit
```

merge 完，把主資料夾更新到最新（Basil 從主資料夾或 Obsidian 看檔案；沒有人做這一步，它就停在舊的——2026-12-04 盤點時落後 9 個 commit）：

```bash
MAIN="$(dirname "$(git rev-parse --path-format=absolute --git-common-dir)")"
git -C "$MAIN" status -sb | head -3      # 要在 main 上、沒有未存的改動才往下；不是就回報，不動它
git -C "$MAIN" fetch -q origin && git -C "$MAIN" merge --ff-only origin/main
```

最後回報三件事：merge commit、主資料夾更新了沒、**「這個 session 到這裡結束，下一件事開新的 session」**。不用自己清工作區與分支：app 設了「PR merge 後自動封存」（會清掉這個 session 的工作區），GitHub 設了「merge 後自動刪分支」（2026-12-04 Basil 同意開的）。

---

## 收工前自我檢查

- [ ] 這次對話有價值的結論都進文件了（決策、知識、過程三類）
- [ ] 新／改動的文件都有 `## 關聯`，而且是雙向的
- [ ] `python3 scripts/kb.py all` 沒有 ❌
- [ ] 所有 ⚠️ 逐條看過，該修的修了、該保留的知道為什麼保留
- [ ] `output/vision.md` 與 `README.md` 跟最新結論一致
- [ ] `DECISIONS.md` 反映最新狀態
- [ ] PR 已開；Basil 沒有明確說「你 merge」就**沒有 merge**
