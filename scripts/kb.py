#!/usr/bin/env python3
"""ResQ Hub 知識庫維護腳本（零外部相依）。

用法：
    python3 scripts/kb.py index    重新生成 INDEX.md 等檔的 AUTO 區塊（含 DECISIONS.md 開頭的一覽）
    python3 scripts/kb.py check    一致性檢查（有問題回傳非 0）
    python3 scripts/kb.py all      先 index 再 check
    python3 scripts/kb.py spot [基準]  抽查：從這一批改到的研究筆記隨機抽一列證據（基準預設 origin/main）
    python3 scripts/kb.py flags    待修訂的旗子照決定歸堆
    python3 scripts/kb.py stale    哪些手冊與知識庫的頁「證據變了，待改寫」
    python3 scripts/kb.py status   開工時的三行（start-work 的 status.sh 用）

設計原則：所有索引資料的唯一真相是各文件的 frontmatter 與 `## 關聯` 區塊。
INDEX.md 的表格是生成物，不要手改（改了會被覆蓋）。
DECISIONS.md 開頭的一覽也是生成物：唯一真相是每一條的標題與它的「狀態」欄。
knowledge/研究方向.md 論點看板的證據帳本也是生成物：唯一真相是各篇筆記的「## 證據列」表。
"""
from __future__ import annotations

import hashlib
import os
import random
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

import ds  # 同目錄：設計系統的 sync／check

ROOT = Path(__file__).resolve().parent.parent

# 掃描範圍：知識文件與對外輸出
SCAN_DIRS = ["knowledge", "output"]
# 這些檔在 repo 根目錄，也要檢查連結但不進文件索引表
ROOT_DOCS = ["INDEX.md", "MAP.md", "ARCHITECTURE.md", "README.md", "CLAUDE.md", "DECISIONS.md"]

# frontmatter priority 允許值 → INDEX 分組標題
PRIORITY_GROUPS = [
    ("high", "⭐ 高度相關（v1 必讀）"),
    ("normal", "中度相關"),
    ("archive", "歸檔（已被涵蓋或直接用途低）"),
    ("parked", "⏸ 平行主題／暫緩"),
]
VALID_PRIORITY = {p for p, _ in PRIORITY_GROUPS}

# `## 關聯` 區塊允許的關係動詞
VALID_RELATIONS = {
    "支撐": "證據支持對方的論點",
    "依據": "本文件的推論建立在對方之上（支撐／錨定的反向）",
    "反駁": "與對方的結論直接衝突（對稱）",
    "修訂": "對方需因本文件修改",
    "待修訂": "本文件需因對方修改（修訂的反向）",
    "延伸": "接續對方往下談",
    "前身": "對方接續本文件（延伸的反向）",
    "取代": "已涵蓋對方，對方僅存查",
    "已被取代": "本文件已被對方涵蓋（取代的反向）",
    "對照": "同主題的不同視角（對稱）",
    "錨定": "第一手田野證據錨定對方的推論",
}

GITIGNORED_PREFIXES = ("raw/", "archive/", "../raw/", "../archive/")
# 給人看的研究成果三層：每一頁都要用 `sources` 指回研究筆記（見 cmd_check 4b）
HUMAN_LAYER_PREFIXES = ("output/handbook/", "output/knowledge/", "output/tool-research/")
# 放上網站的頁（scripts/site.py）：每一頁要有 `slug`，是它在網站上的網址（D-21）
SITE_PAGE_PREFIXES = ("output/handbook/", "output/knowledge/")
SITE_ROOT_PAGES = ("output/出處與著作權.md",)
SLUG_RE = re.compile(r"^[a-z0-9]+(-[a-z0-9]+)*$")
# 安裝下來的套件（例如 mockup 產生器的 node_modules）不是知識文件
SKIP_PARTS = {"node_modules"}

FM_RE = re.compile(r"\A---\r?\n(.*?)\r?\n---\r?\n", re.S)
LINK_RE = re.compile(r"\[([^\]]*)\]\(([^)\s]+?)(?:\s+\"[^\"]*\")?\)")
# mermaid 圖裡的 `click NODE "path" "tooltip"`——不是 markdown 連結，會靜靜爛掉
CLICK_RE = re.compile(r'^\s*click\s+\S+\s+"([^"]+)"', re.M)
REL_RE = re.compile(
    r"^-\s*\*\*(?P<rel>[^*]+?)\*\*\s*\[(?P<title>[^\]]*)\]\((?P<path>[^)#\s]+)[^)]*\)\s*(?:[—–-]\s*(?P<note>.*))?$"
)


# --------------------------------------------------------------------------
# 極簡 frontmatter parser：只支援本知識庫實際用到的三種形態
#   key: value
#   key: [a, b, c]
#   key:
#     - item
# --------------------------------------------------------------------------
def parse_frontmatter(text: str) -> dict:
    m = FM_RE.match(text)
    if not m:
        return {}
    data: dict = {}
    key = None
    for raw in m.group(1).splitlines():
        if not raw.strip() or raw.lstrip().startswith("#"):
            continue
        if raw.startswith((" ", "\t")) and raw.lstrip().startswith("- "):
            if key:
                data.setdefault(key, [])
                if isinstance(data[key], list):
                    data[key].append(raw.lstrip()[2:].strip())
            continue
        if ":" not in raw:
            continue
        key, _, val = raw.partition(":")
        key, val = key.strip(), val.strip()
        if val.startswith("[") and val.endswith("]"):
            data[key] = [v.strip() for v in val[1:-1].split(",") if v.strip()]
        elif val == "":
            data[key] = []
        else:
            data[key] = val
    return data


def body_after_frontmatter(text: str) -> str:
    m = FM_RE.match(text)
    return text[m.end():] if m else text


def parse_relations(text: str) -> list[dict]:
    """抓 `## 關聯` 區塊裡的關係列。"""
    body = body_after_frontmatter(text)
    m = re.search(r"^##\s*關聯\s*$", body, re.M)
    if not m:
        return []
    rest = body[m.end():]
    nxt = re.search(r"^##\s", rest, re.M)
    block = rest[: nxt.start()] if nxt else rest
    out = []
    for line in block.splitlines():
        line = line.strip()
        if not line.startswith("-"):
            continue
        rm = REL_RE.match(line)
        if rm:
            out.append(
                {
                    "rel": rm.group("rel").strip(),
                    "path": rm.group("path").strip(),
                    "note": (rm.group("note") or "").strip(),
                    "raw": line,
                    "parsed": True,
                }
            )
        else:
            out.append({"raw": line, "parsed": False})
    return out


class Doc:
    def __init__(self, path: Path):
        self.path = path
        self.rel = path.relative_to(ROOT).as_posix()
        self.text = path.read_text(encoding="utf-8")
        self.fm = parse_frontmatter(self.text)
        self.relations = parse_relations(self.text)

    @property
    def title(self) -> str:
        return self.path.stem

    @property
    def tags(self) -> list[str]:
        t = self.fm.get("tags", [])
        return t if isinstance(t, list) else [t]

    @property
    def summary(self) -> str:
        return str(self.fm.get("summary", "")).strip()

    @property
    def priority(self) -> str:
        return str(self.fm.get("priority", "normal")).strip() or "normal"

    def resolve(self, link: str) -> Path:
        return (self.path.parent / link).resolve()


def collect_docs() -> list[Doc]:
    """知識文件。目錄型 README.md 是導覽不是知識，排除在索引與 frontmatter 檢查之外。"""
    docs = []
    for d in SCAN_DIRS:
        for p in sorted((ROOT / d).rglob("*.md")):
            if p.name == "README.md" or SKIP_PARTS & set(p.parts):
                continue
            docs.append(Doc(p))
    return docs


def collect_all_md() -> list[Doc]:
    """所有 markdown——連結檢查用，README 與 root 文件都要檢查。"""
    docs = collect_docs()
    for d in SCAN_DIRS:
        for p in sorted((ROOT / d).rglob("README.md")):
            if not SKIP_PARTS & set(p.parts):
                docs.append(Doc(p))
    for name in ROOT_DOCS:
        p = ROOT / name
        if p.exists():
            docs.append(Doc(p))
    return docs


# --------------------------------------------------------------------------
# index
# --------------------------------------------------------------------------
def render_doc_index(docs: list[Doc]) -> str:
    lines: list[str] = []
    by_dir: dict[str, list[Doc]] = {}
    for d in docs:
        by_dir.setdefault(d.path.parent.relative_to(ROOT).as_posix(), []).append(d)

    order = ["output", "knowledge/fieldwork", "knowledge/framework",
             "knowledge/synthesis", "knowledge/context"]
    dirs = [x for x in order if x in by_dir] + [x for x in sorted(by_dir) if x not in order]

    for dirname in dirs:
        group = by_dir[dirname]
        lines.append(f"### `{dirname}/`\n")
        buckets: dict[str, list[Doc]] = {}
        for d in group:
            buckets.setdefault(d.priority, []).append(d)
        multi = len([b for b in buckets if b != "normal"]) > 0 and len(buckets) > 1
        for pkey, plabel in PRIORITY_GROUPS:
            if pkey not in buckets:
                continue
            if multi:
                lines.append(f"**{plabel}**\n")
            lines.append("| 文件 | 摘要 | Tags |")
            lines.append("|---|---|---|")
            for d in sorted(buckets[pkey], key=lambda x: x.title):
                tags = " ".join(f"`#{t}`" for t in d.tags)
                summ = d.summary.replace("|", "\\|") or "—"
                lines.append(f"| [{d.title}]({d.rel}) | {summ} | {tags} |")
            lines.append("")
    return "\n".join(lines).rstrip()


def render_tag_index(docs: list[Doc]) -> str:
    tagmap: dict[str, list[Doc]] = {}
    for d in docs:
        for t in d.tags:
            tagmap.setdefault(t, []).append(d)
    lines = []
    for tag in sorted(tagmap, key=lambda t: (-len(tagmap[t]), t)):
        items = " · ".join(
            f"[{d.title}]({d.rel})" for d in sorted(tagmap[tag], key=lambda x: x.title)
        )
        lines.append(f"- **#{tag}**（{len(tagmap[tag])}）— {items}")
    return "\n".join(lines)


def render_relation_map(docs: list[Doc]) -> str:
    rows = []
    for d in sorted(docs, key=lambda x: x.rel):
        for r in d.relations:
            if not r.get("parsed"):
                continue
            tgt = d.resolve(r["path"])
            try:
                tgt_rel = tgt.relative_to(ROOT).as_posix()
            except ValueError:
                tgt_rel = r["path"]
            rows.append(f"| [{d.title}]({d.rel}) | **{r['rel']}** | [{Path(tgt_rel).stem}]({tgt_rel}) | {r['note']} |")
    if not rows:
        return "_（尚無關聯資料）_"
    head = ["| 來源 | 關係 | 對象 | 說明 |", "|---|---|---|---|"]
    return "\n".join(head + rows)


def render_kb_map(docs: list[Doc]) -> str:
    """生成 ARCHITECTURE 圖 2（知識庫地圖）的 mermaid。

    節點清單自動產生（會隨文件增減），邊只畫「粗結構流」——關聯的細節在 MAP.md，
    畫進圖裡會變毛球。
    """
    ids = {d.rel: f"N{i}" for i, d in enumerate(sorted(docs, key=lambda x: x.rel), 1)}

    def label(d: Doc) -> str:
        mark = " ⚠️" if d.fm.get("revision_pending") else ""
        return f'{ids[d.rel]}["{d.title}{mark}"]'

    def bucket(dirname: str, prio: str | None = None) -> list[Doc]:
        out = [d for d in docs if d.path.parent.relative_to(ROOT).as_posix() == dirname]
        return sorted([d for d in out if prio is None or d.priority == prio], key=lambda x: x.title)

    L = ["flowchart TB", '    subgraph RAW["📥 raw/（不進 git）"]',
         '        RP["PDF 與筆記原始檔"]', "    end", ""]

    ctx_groups = [("HIGH", "⭐ 高度相關（v1 必讀）", "high"),
                  ("MID", "中度相關", "normal"),
                  ("LOW", "歸檔", "archive"),
                  ("PARK", "⏸ 平行主題", "parked")]
    ctx_total = len(bucket("knowledge/context"))
    L.append(f'    subgraph CTX["📚 knowledge/context/ — {ctx_total} 份文獻"]')
    L.append("        direction TB")
    present = []
    for gid, gtitle, prio in ctx_groups:
        items = bucket("knowledge/context", prio)
        if not items:
            continue
        present.append((gid, prio))
        L.append(f'        subgraph {gid}["{gtitle}"]')
        for d in items:
            L.append(f"            {label(d)}")
        L.append("        end")
    L += ["    end", ""]

    for dirname, sid, title in [("knowledge/framework", "FW", "🧭 knowledge/framework/"),
                                ("knowledge/fieldwork", "FLD", "🥾 knowledge/fieldwork/"),
                                ("knowledge/synthesis", "SYN", "🔬 knowledge/synthesis/")]:
        items = bucket(dirname)
        if not items:
            continue
        n = f" — {len(items)} 份" if len(items) > 1 else ""
        L.append(f'    subgraph {sid}["{title}{n}"]')
        for d in items:
            L.append(f"        {label(d)}")
        L += ["    end", ""]

    L.append('    subgraph OUT["📦 output/ + 決策"]')
    for d in bucket("output"):
        L.append(f"        {label(d)}")
    L += ['        PRD["prototype/ + spec/"]', '        DEC["DECISIONS.md"]', "    end", ""]

    L.append("    RAW ==>|處理| CTX")
    for gid, prio in present:
        L.append(f"    {gid} {'-->' if prio == 'high' else '-.補充.->'} FW")
    if bucket("knowledge/synthesis"):
        L.append("    HIGH --> SYN" if any(g == "HIGH" for g, _ in present) else "")
        L.append("    SYN --> OUT")
    L += ["    FLD ==>|錨點| FW", "    FLD ==>|錨點| OUT",
          "    FW --> OUT", "    OUT --> DEC", "    DEC --> PRD", ""]

    styles = {"high": "high", "normal": "mid", "archive": "low", "parked": "low"}
    L += ["    classDef high fill:#fef3c7,stroke:#d97706",
          "    classDef mid fill:#dbeafe,stroke:#2563eb,color:#1e3a8a",
          "    classDef low fill:#f3f4f6,stroke:#6b7280",
          "    classDef fw fill:#dcfce7,stroke:#16a34a",
          "    classDef fld fill:#fce7f3,stroke:#db2777",
          "    classDef syn fill:#ede9fe,stroke:#7c3aed",
          "    classDef out fill:#e0e7ff,stroke:#6366f1"]
    for cls, dirname in [("fw", "knowledge/framework"), ("fld", "knowledge/fieldwork"),
                         ("syn", "knowledge/synthesis"), ("out", "output")]:
        got = [ids[d.rel] for d in bucket(dirname)]
        if got:
            L.append(f"    class {','.join(got)} {cls}")
    L.append("    class PRD,DEC out")
    for prio, cls in styles.items():
        got = [ids[d.rel] for d in bucket("knowledge/context", prio)]
        if got:
            L.append(f"    class {','.join(got)} {cls}")
    L.append("")
    for d in sorted(docs, key=lambda x: x.rel):
        L.append(f'    click {ids[d.rel]} "{d.rel}" "開啟原檔"')
    L.append('    click DEC "DECISIONS.md" "開啟原檔"')
    return "```mermaid\n" + "\n".join(x for x in L if x is not None) + "\n```"


def write_auto_block(text: str, name: str, content: str) -> tuple[str, bool]:
    start, end = f"<!-- AUTO:{name}:start -->", f"<!-- AUTO:{name}:end -->"
    pat = re.compile(re.escape(start) + r".*?" + re.escape(end), re.S)
    if not pat.search(text):
        return text, False
    return pat.sub(lambda _: f"{start}\n{content}\n{end}", text), True


# --------------------------------------------------------------------------
# DECISIONS.md 開頭的一覽
#   整份約 6 萬字，想知道現況的人不該被迫整份讀完：一覽每條一行，附行號，
#   讀的人先看一覽，再只讀需要的那幾條。
#   唯一真相是條文自己：`### D-XX · 標題`、`### U-XX · 標題 —— 狀態`，
#   以及已決定條文標題下一行的 `**狀態**：…`。一覽不另外維護任何內容。
# --------------------------------------------------------------------------
DECISIONS_FILE = "DECISIONS.md"
DECISIONS_BLOCK = "decision-overview"
ENTRY_RE = re.compile(r"^###\s+(?P<fire>🔥\s*)?(?P<id>[DU]-\d+)\s*·\s*(?P<title>.+?)\s*$")
SECTION_RE = re.compile(r"^##\s+(?P<title>.+?)\s*$")
STATUS_RE = re.compile(r"\*\*狀態\*\*：(?P<status>.+)$")
PAREN_RE = re.compile(r"（[^（）]*）")


def _short_status(raw: str) -> str:
    """狀態欄只留狀態本身：拿掉連結、括號裡的說明，以及「同日修訂：…」這類附註。"""
    s = LINK_RE.sub(lambda m: m.group(1), raw)
    while PAREN_RE.search(s):
        s = PAREN_RE.sub("", s)
    parts = [x.strip() for x in s.split("｜")]
    # 第一段就是狀態，照留（例如「傾向：…」）；後面帶冒號的是附註（例如「同日修訂：…」），不列
    return "｜".join(x for i, x in enumerate(parts) if x and (i == 0 or "：" not in x))


def parse_decisions(text: str) -> tuple[list[dict], list[dict]]:
    """回傳（條文, 段落）。行號從 1 起算；end 是該條最後一行有內容的行。"""
    lines = text.splitlines()
    heads: list[tuple[int, str, re.Match]] = []
    in_auto = False
    for i, line in enumerate(lines, 1):
        if line.startswith("<!-- AUTO:"):
            in_auto = line.rstrip().endswith(":start -->")
            continue
        if in_auto:
            continue
        m = ENTRY_RE.match(line)
        if m:
            heads.append((i, "entry", m))
            continue
        m = SECTION_RE.match(line)
        if m:
            heads.append((i, "section", m))

    def last_content_line(start: int, nxt: int) -> int:
        end = nxt - 1
        while end > start and lines[end - 1].strip() in ("", "---"):
            end -= 1
        return end

    entries: list[dict] = []
    sections: list[dict] = []
    for n, (i, kind, m) in enumerate(heads):
        nxt = heads[n + 1][0] if n + 1 < len(heads) else len(lines) + 1
        if kind == "section":
            # 段落的範圍到下一個「段落」為止，不是到它的第一條
            nxt_sec = next((h[0] for h in heads[n + 1:] if h[1] == "section"), len(lines) + 1)
            sections.append({"title": m.group("title"), "start": i,
                             "end": last_content_line(i, nxt_sec)})
            continue
        title, tail = (re.split(r"\s*——\s*", m.group("title"), maxsplit=1) + [""])[:2]
        eid = m.group("id")
        status = ""
        if tail:  # 未決條文把狀態寫在標題後半
            status = _short_status(tail)
            if status.endswith("劃出"):  # 「研究清單 R-20 劃出」是這一題從哪來，不是狀態
                status = ""
        else:
            for look in lines[i:i + 3]:
                sm = STATUS_RE.search(look)
                if sm:
                    status = _short_status(sm.group("status"))
                    break
        if not status:
            # 能明確判斷的才標：未決條文沒寫就是未決；已決定條文沒寫狀態就留空
            status = "未決" if eid.startswith("U") else "—"
        entries.append({"id": eid, "fire": bool(m.group("fire")), "title": title.strip(),
                        "status": status, "start": i, "end": last_content_line(i, nxt)})
    return entries, sections


def render_decision_overview(text: str) -> str:
    entries, sections = parse_decisions(text)

    def table(rows: list[dict]) -> list[str]:
        out = ["| 編號 | 結論（條文的標題） | 狀態 | 行 |", "|---|---|---|---|"]
        for e in rows:
            eid = ("🔥 " if e["fire"] else "") + e["id"]
            cell = lambda x: x.replace("|", "\\|")
            out.append(f"| {eid} | {cell(e['title'])} | {cell(e['status'])} | {e['start']}–{e['end']} |")
        return out

    decided = [e for e in entries if e["id"].startswith("D")]
    open_ = [e for e in entries if e["id"].startswith("U")]
    closed = sum(1 for e in open_ if "✅" in e["status"])
    L = [f"**已決定**（{len(decided)} 條）", ""] + table(decided) + [""]
    note = "照檔案裡的順序，也就是阻塞程度；🔥＝最卡"
    if closed:
        note += f"；其中 {closed} 條已有結論，留著是為了保存過程"
    L += [f"**未決**（{len(open_)} 條，{note}）", ""] + table(open_) + [""]
    rest = [s for s in sections if not any(s["start"] < e["start"] <= s["end"] for e in entries)
            and "一覽" not in s["title"]]
    if rest:
        L.append("**其他段落**：" + " · ".join(f"{s['title']}（{s['start']}–{s['end']} 行）" for s in rest))
    return "\n".join(L).rstrip()


def sync_decisions() -> str:
    """重寫 DECISIONS.md 的一覽。一覽自己佔的行數會把後面的行號往下推，所以算到不再變為止。"""
    f = ROOT / DECISIONS_FILE
    if not f.exists():
        return f"⚠️  找不到 {DECISIONS_FILE}，一覽未生成"
    text = orig = f.read_text(encoding="utf-8")
    for _ in range(4):
        new, ok = write_auto_block(text, DECISIONS_BLOCK, render_decision_overview(text))
        if not ok:
            return f"⚠️  {DECISIONS_FILE} 沒有 AUTO:{DECISIONS_BLOCK} 標記，一覽未生成"
        if new == text:
            break
        text = new
    if text != orig:
        f.write_text(text, encoding="utf-8")
    return f"✅ {DECISIONS_FILE} ← AUTO:{DECISIONS_BLOCK}"


# --------------------------------------------------------------------------
# 證據帳本（D-20 的 2026-12-05 補）
#   研究累積的單位是「一條一條的證據」，不是一題一篇筆記。每一列寫在它出自的
#   那篇筆記裡（`## 證據列` 一節、固定欄位的表），筆記改了證據列就在旁邊，
#   不會各改各的。這裡負責收集，產生研究方向.md 論點看板上每條論點的
#   兩個 AUTO 區塊：`thesis-N-summary`（一行：幾列、支持幾列、挑戰幾列、最強哪一種）
#   與 `thesis-N-evidence`（證據清單）。三段加一行是人寫的，不在 AUTO 區塊裡。
# --------------------------------------------------------------------------
THESES_FILE = "knowledge/研究方向.md"
EVID_HEADING = "證據列"
EVID_COLUMNS = ["編號", "論點", "方向", "類型", "讀到", "說了什麼", "哪裡的誰", "原句與出處"]
EVID_DIRECTIONS = ["支持", "挑戰", "只能借機制"]
# 由強到弱（研究方向.md 第三節「證據的強度」）
EVID_TYPES = ["統計", "研究", "檢討", "官方", "報導", "自述", "推論"]
EVID_READ = ["全文", "相關段落", "摘要", "二手", "親身", "不適用"]
EVID_ID_RE = re.compile(r"^[^\s\-]+-\d+$")
THESIS_HEAD_RE = re.compile(r"^### 論點 (\d+)：", re.M)
# 每條論點上面的三段加一行（D-20 的 2026-12-06 補（續），取代 12-05 的四句）：
#   `- **別的地方發生過類似的事嗎**：……〔列：分布-1、戶級-1〕`
#   研究是要知道世界上有沒有類似的事或研究，可以支持、反駁，或給別的角度——不是證明論點成立了沒。
#   三段每一段都要〔列：…〕連得回證據列；「還沒找過的地方」只寫還能往哪裡找，列可有可無。
#   前兩段不能連「只能借機制」的列（對象不像的放「別的角度」並寫明哪裡不像）；
#   一列都沒有時，那一段以「還沒」開頭（例：「還沒找到」「還沒有一列碰到」），可以不連列。
STATUS_PARTS = ["別的地方發生過類似的事嗎", "支持還是反駁", "別的角度"]
STATUS_NEXT = "還沒找過的地方"
STATUS_LINES = STATUS_PARTS + [STATUS_NEXT]
STATUS_NO_BORROW = STATUS_PARTS[:2]
ROWREF_RE = re.compile(r"〔列：([^〕]+)〕")


def _split_cells(line: str) -> list[str]:
    return [c.strip() for c in line.strip().strip("|").split("|")]


def parse_evidence(docs: list[Doc]) -> tuple[list[dict], list[str]]:
    """收集所有 knowledge/ 筆記的證據列。回傳 (rows, errors)。"""
    rows: list[dict] = []
    errors: list[str] = []
    sec_re = re.compile(rf"^##\s*{EVID_HEADING}\s*$([\s\S]*?)(?=^##\s|\Z)", re.M)
    for d in docs:
        if not d.rel.startswith("knowledge/"):
            continue
        m = sec_re.search(d.text)
        if not m:
            continue
        lines = [l for l in m.group(1).splitlines() if l.strip().startswith("|")]
        if not lines:
            errors.append(f"{d.rel}：有「## {EVID_HEADING}」但沒有表格")
            continue
        header = _split_cells(lines[0])
        if header != EVID_COLUMNS:
            errors.append(f"{d.rel}：證據列的表頭要是 {' | '.join(EVID_COLUMNS)}")
            continue
        for i, line in enumerate(lines[2:], start=1):
            cells = _split_cells(line)
            where = f"{d.rel} 證據列第 {i} 列"
            if len(cells) != len(EVID_COLUMNS):
                errors.append(f"{where}：欄位數 {len(cells)}，要 {len(EVID_COLUMNS)} 欄（內容裡不能有 |）")
                continue
            r = dict(zip(EVID_COLUMNS, cells))
            r["doc"] = d.rel
            for col in EVID_COLUMNS:
                if not r[col] or r[col] in ("—", "-"):
                    errors.append(f"{where}：缺「{col}」")
            if r["編號"] and not EVID_ID_RE.match(r["編號"]):
                errors.append(f"{where}：編號 `{r['編號']}` 要寫成「簡稱-數字」，例如 擠爆-1")
            theses = [t.strip() for t in re.split(r"[、,，]", r["論點"]) if t.strip()]
            if any(not t.isdigit() for t in theses):
                errors.append(f"{where}：「論點」只能寫論點的號碼（多條用、隔開）→ `{r['論點']}`")
                theses = [t for t in theses if t.isdigit()]
            r["theses"] = [int(t) for t in theses]
            if r["方向"] and r["方向"] not in EVID_DIRECTIONS:
                errors.append(f"{where}：方向 `{r['方向']}` 不合法（可用 {'／'.join(EVID_DIRECTIONS)}）")
            types = [t.strip() for t in r["類型"].split("、") if t.strip()]
            bad = [t for t in types if t not in EVID_TYPES]
            if bad:
                errors.append(f"{where}：類型 `{'、'.join(bad)}` 不合法（可用 {'／'.join(EVID_TYPES)}）")
            r["types"] = [t for t in types if t in EVID_TYPES]
            if r["讀到"] and r["讀到"] not in EVID_READ:
                errors.append(f"{where}：讀到 `{r['讀到']}` 不合法（可用 {'／'.join(EVID_READ)}）")
            rows.append(r)
    seen: dict[str, str] = {}
    for r in rows:
        if r["編號"] in seen:
            errors.append(f"證據列編號 `{r['編號']}` 重複（{seen[r['編號']]} 與 {r['doc']}）")
        seen[r["編號"]] = r["doc"]
    return rows, errors


def thesis_numbers() -> set[int]:
    f = ROOT / THESES_FILE
    if not f.exists():
        return set()
    return {int(n) for n in THESIS_HEAD_RE.findall(f.read_text(encoding="utf-8"))}


def _strongest(rows: list[dict]) -> str:
    idx = [EVID_TYPES.index(t) for r in rows for t in r["types"]]
    return f"〔{EVID_TYPES[min(idx)]}〕" if idx else "—"


def render_thesis_summary(n: int, rows: list[dict]) -> str:
    mine = [r for r in rows if n in r["theses"]]
    if not mine:
        return "**帳本**：還沒有證據列。"
    parts = []
    for direction in EVID_DIRECTIONS:
        sub = [r for r in mine if r["方向"] == direction]
        if sub:
            parts.append(f"{direction} {len(sub)}（最強{_strongest(sub)}）")
    return f"**帳本**：{len(mine)} 列——" + "、".join(parts) + "。（程式從證據列算的，不要手改）"


def render_thesis_evidence(n: int, rows: list[dict]) -> str:
    mine = [r for r in rows if n in r["theses"]]
    if not mine:
        return "（還沒有證據列。）"
    def key(r: dict) -> tuple:
        strength = min((EVID_TYPES.index(t) for t in r["types"]), default=len(EVID_TYPES))
        return (EVID_DIRECTIONS.index(r["方向"]) if r["方向"] in EVID_DIRECTIONS else 9, strength, r["編號"])
    out = []
    for r in sorted(mine, key=key):
        link = Path(r["doc"]).relative_to("knowledge").as_posix()
        types = "".join(f"〔{t}〕" for t in r["types"])
        out.append(
            f"- **{r['方向']}**{types} {r['說了什麼']} —— {r['哪裡的誰']}"
            f"（[{r['編號']}]({link}#{EVID_HEADING})）"
        )
    return "\n".join(out)


def sync_theses(rows: list[dict]) -> list[str]:
    """把每條論點的兩個 AUTO 區塊寫進研究方向.md；標記在哪條論點下，就生成到哪。"""
    f = ROOT / THESES_FILE
    if not f.exists():
        return [f"⚠️  找不到 {THESES_FILE}，論點看板未生成"]
    text = orig = f.read_text(encoding="utf-8")
    msgs = []
    for n in sorted(thesis_numbers()):
        ok1 = ok2 = False
        text, ok1 = write_auto_block(text, f"thesis-{n}-summary", render_thesis_summary(n, rows))
        text, ok2 = write_auto_block(text, f"thesis-{n}-evidence", render_thesis_evidence(n, rows))
        if ok1 or ok2:
            msgs.append(f"✅ {THESES_FILE} ← 論點 {n} 的證據帳本")
    if text != orig:
        f.write_text(text, encoding="utf-8")
    return msgs


def check_evidence(docs: list[Doc]) -> tuple[list[str], list[str]]:
    admitted, rows, errors = admitted_evidence(docs)
    admitted_ids = {r["編號"] for r in admitted}
    warns: list[str] = []
    known = thesis_numbers()
    f = ROOT / THESES_FILE
    text = f.read_text(encoding="utf-8") if f.exists() else ""
    by_id = {r["編號"]: r for r in rows}
    for r in rows:
        for n in r["theses"]:
            if n not in known:
                errors.append(f"{r['doc']}：證據列 `{r['編號']}` 指到不存在的論點 {n}")
    for n in sorted(known):
        has_block = f"<!-- AUTO:thesis-{n}-evidence:start -->" in text
        cnt = sum(1 for r in rows if n in r["theses"])
        if not has_block:
            if cnt:
                warns.append(f"{THESES_FILE}：論點 {n} 有 {cnt} 列證據，但看板上還沒轉成新格式（沒有 AUTO:thesis-{n}-evidence），這幾列不會顯示")
            continue
        if f"<!-- AUTO:thesis-{n}-summary:start -->" not in text:
            errors.append(f"{THESES_FILE}：論點 {n} 有證據清單、沒有帳本那一行（AUTO:thesis-{n}-summary）")
        # 三段加一行：人寫的，但每一段都要連得回這條論點底下的證據列
        m = re.search(rf"^### 論點 {n}：[^\n]*\n([\s\S]*?)(?=^### |^## |\Z)", text, re.M)
        body = m.group(1) if m else ""
        for old in ("成立的時候", "不成立的時候", "多有把握", "最便宜的下一步"):
            if re.search(rf"^- \*\*{old}\*\*：", body, re.M):
                errors.append(f"{THESES_FILE}：論點 {n} 還有舊的四句「{old}」——2026-12-06 起改成三段加一行（{'、'.join(STATUS_LINES)}）")
        for label in STATUS_LINES:
            lm = re.search(rf"^- \*\*{label}\*\*：(.+)$", body, re.M)
            if not lm:
                errors.append(f"{THESES_FILE}：論點 {n} 轉成新格式了，但缺「{label}」那一段")
                continue
            refs = ROWREF_RE.findall(lm.group(1))
            if not refs and label in STATUS_PARTS and not (label in STATUS_NO_BORROW and lm.group(1).startswith("還沒")):
                errors.append(f"{THESES_FILE}：論點 {n} 的「{label}」沒有〔列：…〕——每一段都要連得回證據列")
            for ref in refs:
                for rid in (x.strip() for x in re.split(r"[、,，]", ref) if x.strip()):
                    if label in STATUS_NO_BORROW and rid in by_id and by_id[rid]["方向"] == "只能借機制":
                        errors.append(f"{THESES_FILE}：論點 {n} 的「{label}」連到 `{rid}`，但那一列是「只能借機制」——對象不像的放「別的角度」，並寫明哪裡不像")
                    if rid not in by_id:
                        errors.append(f"{THESES_FILE}：論點 {n} 的「{label}」連到不存在的證據列 `{rid}`")
                    elif n not in by_id[rid]["theses"]:
                        errors.append(f"{THESES_FILE}：論點 {n} 的「{label}」連到 `{rid}`，但那一列沒有標論點 {n}")
                    elif rid not in admitted_ids:
                        errors.append(f"{THESES_FILE}：論點 {n} 的「{label}」連到 `{rid}`，但那篇研究卡關了（研究清單「卡在哪一關」），不能當證據")
    return errors, warns


# --------------------------------------------------------------------------
# 一份研究怎樣算合格：四關，收穫另外記（D-20 的 2026-12-06 補）
#   記在研究筆記的 frontmatter：
#     四關: [題目對準：過, 找得夠：沒過——次數到了, 引得對：過, 沒說大：過]
#     收穫: 動了論點 4 的「支持還是反駁」；手冊沒動
#   放 frontmatter 不放正文：程式本來就讀 frontmatter，打開筆記第一眼就看得到，
#   也不會跟正文的「怎麼找的」混在一起（那裡留細節，這裡只留結果）。
#   每一關只有三種值：過／沒過（破折號後面寫卡在哪）／待核（還在核）。
#   沒過或待核的筆記，證據列不收進論點看板（也不上網站的論點頁），列進研究清單的
#   「卡在哪一關」。12/6 以前寫的筆記沒有逐關紀錄，標「舊制」照舊收，不回頭判。
# --------------------------------------------------------------------------
GATES = ["題目對準", "找得夠", "引得對", "沒說大"]
GATE_KEY = "四關"
HARVEST_KEY = "收穫"
GATE_SINCE = "2026-12-06"  # 這天以後的研究筆記一定要記四關
GATE_VALUES = ("過", "沒過", "待核")
RESEARCH_LIST_FILE = "knowledge/研究清單.md"
STUCK_BLOCK = "stuck-research"
PILES_BLOCK = "revision-piles"


def research_gate(d: Doc) -> dict:
    """回傳 {mode, failed, errors, harvest}。

    mode：不適用（不是研究筆記，例如 Basil 的田野觀察）／舊制／合格／卡關。
    failed：[(關名, 卡在哪)]，卡關時才有。
    """
    out = {"mode": "不適用", "failed": [], "errors": [], "harvest": str(d.fm.get(HARVEST_KEY, "")).strip()}
    if not d.rel.startswith("knowledge/context/"):
        return out
    raw = d.fm.get(GATE_KEY)
    if not raw:
        if str(d.fm.get("date", "")) >= GATE_SINCE and EVID_HEADING in d.text:
            out["mode"] = "卡關"
            out["failed"] = [("沒有紀錄", f"{GATE_SINCE} 以後的研究筆記要在 frontmatter 記 `{GATE_KEY}`")]
            out["errors"].append(f"{d.rel}：{GATE_SINCE} 以後的研究筆記缺 `{GATE_KEY}`（四關各過了沒）")
        else:
            out["mode"] = "舊制"
        return out
    items = raw if isinstance(raw, list) else [raw]
    seen: dict[str, tuple[str, str]] = {}
    for it in items:
        name, _, rest = str(it).partition("：")
        name = name.strip()
        val, _, why = rest.strip().partition("——")
        val = val.strip()
        if name not in GATES:
            out["errors"].append(f"{d.rel}：`{GATE_KEY}` 裡的 `{name}` 不是四關之一（{'／'.join(GATES)}）")
            continue
        if val not in GATE_VALUES:
            out["errors"].append(f"{d.rel}：`{GATE_KEY}` 的「{name}」只能寫 {'／'.join(GATE_VALUES)} → `{rest.strip()}`")
            continue
        if val == "沒過" and not why.strip():
            out["errors"].append(f"{d.rel}：「{name}：沒過」要用破折號寫卡在哪，例如 `找得夠：沒過——次數到了`")
        seen[name] = (val, why.strip())
    for g in GATES:
        if g not in seen:
            out["errors"].append(f"{d.rel}：`{GATE_KEY}` 缺「{g}」")
            seen[g] = ("待核", "沒有紀錄")
    if not out["harvest"]:
        out["errors"].append(f"{d.rel}：有 `{GATE_KEY}` 就要有 `{HARVEST_KEY}`（動了哪條論點、哪一頁，或寫「沒有」）")
    out["failed"] = [(g, (v if v == "待核" else "") + (("——" if v == "待核" and w else "") + w if w else ""))
                     for g, (v, w) in seen.items() if v != "過"]
    out["mode"] = "卡關" if out["failed"] else "合格"
    return out


def admitted_evidence(docs: list[Doc]) -> tuple[list[dict], list[dict], list[str]]:
    """回傳 (收進看板的列, 全部的列, 錯誤)。卡關筆記的列不收。"""
    rows, errors = parse_evidence(docs)
    stuck = {d.rel for d in docs if research_gate(d)["mode"] == "卡關"}
    return [r for r in rows if r["doc"] not in stuck], rows, errors


def render_stuck(docs: list[Doc]) -> str:
    gates = [(d, research_gate(d)) for d in docs]
    stuck = [(d, g) for d, g in gates if g["mode"] == "卡關"]
    ok = [d for d, g in gates if g["mode"] == "合格"]
    old = [d for d, g in gates if g["mode"] == "舊制"]
    harvest = [d for d, g in gates if g["mode"] == "合格" and g["harvest"] and g["harvest"] != "沒有"]
    L = [f"四關全過 {len(ok)} 份（其中有收穫 {len(harvest)} 份）；卡在某一關 {len(stuck)} 份；"
         f"舊制 {len(old)} 份（{GATE_SINCE} 以前寫的，沒有逐關紀錄，照舊收）。（程式從各篇筆記的 frontmatter 算的，不要手改）", ""]
    if not stuck:
        L.append("（沒有卡關的研究。）")
        return "\n".join(L)
    L += ["| 研究筆記 | 卡在哪一關 | 收穫 |", "|---|---|---|"]
    for d, g in stuck:
        link = Path(d.rel).relative_to("knowledge").as_posix()
        why = "；".join(f"{n}{('：' + w) if w else ''}" for n, w in g["failed"]).replace("|", "\\|")
        L.append(f"| [{d.title}]({link}) | {why} | {(g['harvest'] or '—').replace('|', chr(92) + '|')} |")
    return "\n".join(L)


# --------------------------------------------------------------------------
# 證據變了，待改寫（D-20 的 2026-12-06 補第 6、7 點）
#   手冊與知識庫每一頁用 `sources` 列根據的研究筆記、用 `date` 記上次改寫的日子。
#   拿那篇筆記「在那一天的版本」跟現在比：證據列被拿掉或改了、或正文有句子被改掉或刪掉，
#   就是證據變了。只多出新的列或新的句子不算——決定寫的是「被改掉或改小」。
#   比的時候不看 frontmatter 與「## 關聯」（那是記帳，不是證據）。
#   草稿頁只是提醒；`status` 是「對外發布」的頁是錯誤，CI 會擋。
#   需要 git 歷史（CI 的 checkout 要 fetch-depth: 0）；沒有歷史就跳過並提醒。
# --------------------------------------------------------------------------
GIT_REF = os.environ.get("KB_GIT_REF", "HEAD")
_GIT_CACHE: dict[tuple, str | None] = {}


def _git(*args: str) -> str | None:
    key = tuple(args)
    if key not in _GIT_CACHE:
        try:
            p = subprocess.run(["git", "-c", "core.quotepath=false", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8")
            _GIT_CACHE[key] = p.stdout if p.returncode == 0 else None
        except OSError:
            _GIT_CACHE[key] = None
    return _GIT_CACHE[key]


def _evidence_rows_of(rel: str, text: str) -> dict[str, str]:
    """{編號: 整列文字}——比對用，不檢查格式。"""
    m = re.search(rf"^##\s*{EVID_HEADING}\s*$([\s\S]*?)(?=^##\s|\Z)", text, re.M)
    if not m:
        return {}
    out = {}
    for line in m.group(1).splitlines():
        if not line.strip().startswith("|"):
            continue
        cells = _split_cells(line)
        if cells and EVID_ID_RE.match(cells[0]):
            out[cells[0]] = " | ".join(cells)
    return out


def _claim_lines(text: str) -> list[str]:
    body = body_after_frontmatter(text)
    body = re.sub(rf"^##\s*({EVID_HEADING}|關聯)\s*$[\s\S]*?(?=^##\s|\Z)", "", body, flags=re.M)
    # 只剩分隔線、表格框線這種沒有字的行不算（例：證據列那一節前面的「---」）
    return [re.sub(r"\s+", " ", l).strip() for l in body.splitlines() if re.search(r"\w", l)]


def evidence_changes(docs: list[Doc]) -> tuple[list[dict], str | None]:
    """回傳 ([{page, status, published, reasons}], 跳過的原因)。"""
    if _git("rev-parse", "--is-inside-work-tree") is None:
        return [], "不是 git 工作區"
    if (_git("rev-parse", "--is-shallow-repository") or "").strip() == "true":
        return [], "git 歷史是淺的（CI 的 checkout 要 fetch-depth: 0）"
    out = []
    for d in docs:
        if not d.rel.startswith(SITE_PAGE_PREFIXES):
            continue
        date = str(d.fm.get("date", "")).strip()
        if not re.match(r"^\d{4}-\d{2}-\d{2}$", date):
            continue
        srcs = d.fm.get("sources") or []
        srcs = [srcs] if isinstance(srcs, str) else srcs
        reasons = []
        for s in srcs:
            if not s.startswith("knowledge/") or not (ROOT / s).exists():
                continue
            sha = (_git("rev-list", "-1", f"--before={date} 23:59:59 +0800", GIT_REF, "--", s) or "").strip()
            if not sha:
                continue  # 那天這篇還不存在：頁面晚於筆記才可能引用，跳過
            old = _git("show", f"{sha}:{s}")
            if old is None:
                continue
            now = (ROOT / s).read_text(encoding="utf-8")
            o_rows, n_rows = _evidence_rows_of(s, old), _evidence_rows_of(s, now)
            gone = [i for i in o_rows if i not in n_rows]
            changed = [i for i in o_rows if i in n_rows and o_rows[i] != n_rows[i]]
            lost = Counter(_claim_lines(old)) - Counter(_claim_lines(now))
            parts = []
            if gone:
                parts.append(f"證據列拿掉 {'、'.join(gone)}")
            if changed:
                parts.append(f"證據列改了 {'、'.join(changed)}")
            if lost:
                parts.append(f"正文有 {sum(lost.values())} 行被改掉或刪掉")
            if parts:
                reasons.append((s, "；".join(parts)))
        if reasons:
            status = str(d.fm.get("status", "")).strip()
            out.append({"page": d.rel, "status": status, "published": "對外發布" in status, "reasons": reasons})
    return out, None


# --------------------------------------------------------------------------
# 待修訂的旗子照決定歸堆（D-20 的 2026-12-06 補第 8 點）
#   每一面旗（frontmatter `revision_pending` 的一項）照它提到的決定（D-XX、U-XX）歸堆；
#   一面旗提到兩個決定，兩堆都列。歸不到的另列一堆。只歸堆：不關旗、不改旗子的文字。
#   這張清單在 Basil 要動那一塊功能、或某條論點的三段有一段變了方向時，拿來準備一頁的討論單。
# --------------------------------------------------------------------------
DEC_REF_RE = re.compile(r"(?<![A-Za-z0-9-])([DU]-\d+)")


def revision_flags(docs: list[Doc]) -> list[dict]:
    out = []
    for d in docs:
        rp = d.fm.get("revision_pending")
        if not rp:
            continue
        for item in (rp if isinstance(rp, list) else [rp]):
            out.append({"doc": d.rel, "text": str(item), "refs": sorted(set(DEC_REF_RE.findall(str(item))),
                                                                       key=lambda x: (x[0], int(x[2:])))})
    return out


def revision_piles(docs: list[Doc]) -> list[tuple[str, list[dict]]]:
    """[(決定編號或「歸不到」, [旗])]，大的在前；「歸不到」放最後。"""
    piles: dict[str, list[dict]] = {}
    for f in revision_flags(docs):
        for ref in f["refs"] or ["歸不到"]:
            piles.setdefault(ref, []).append(f)
    named = sorted((k for k in piles if k != "歸不到"), key=lambda k: (-len(piles[k]), k[0], int(k[2:])))
    return [(k, piles[k]) for k in named] + ([("歸不到", piles["歸不到"])] if "歸不到" in piles else [])


def _decision_titles() -> dict[str, str]:
    f = ROOT / DECISIONS_FILE
    if not f.exists():
        return {}
    return {e["id"]: e["title"] for e in parse_decisions(f.read_text(encoding="utf-8"))[0]}


def render_piles(docs: list[Doc]) -> str:
    flags = revision_flags(docs)
    piles = revision_piles(docs)
    if not flags:
        return "（沒有待修訂的旗子。）"
    titles = _decision_titles()
    n_docs = len({f["doc"] for f in flags})
    L = [f"{len(flags)} 面旗、插在 {n_docs} 份文件上，照提到的決定分成 {len(piles)} 堆"
         f"（一面旗提到兩個決定就兩堆都列）。只歸堆：旗子的文字與關不關，等 Basil 要動那一塊功能、"
         f"或某條論點的三段有一段變了方向時用一頁討論單談。（程式從各文件 frontmatter 的 `revision_pending` 產生，不要手改）", ""]
    for key, fl in piles:
        head = f"**{key}**　{titles.get(key, '（DECISIONS 裡找不到這個編號）')}" if key != "歸不到" \
            else "**歸不到任何決定**（旗子裡沒寫 D-XX 或 U-XX）"
        L.append(f"- {head}——{len(fl)} 面")
        for f in fl:
            link = Path(f["doc"]).relative_to("knowledge").as_posix() if f["doc"].startswith("knowledge/") \
                else "../" + f["doc"]
            snippet = re.sub(r"\s+", " ", f["text"])[:70].replace("[", "［").replace("]", "］")
            L.append(f"  - [{Path(f['doc']).stem}]({link})：{snippet}…")
    return "\n".join(L)


def sync_research_list(docs: list[Doc]) -> list[str]:
    f = ROOT / RESEARCH_LIST_FILE
    if not f.exists():
        return [f"⚠️  找不到 {RESEARCH_LIST_FILE}，卡關清單與旗子清單未生成"]
    text = orig = f.read_text(encoding="utf-8")
    msgs = []
    for name, content in ((STUCK_BLOCK, render_stuck(docs)), (PILES_BLOCK, render_piles(docs))):
        text, ok = write_auto_block(text, name, content)
        msgs.append(f"✅ {RESEARCH_LIST_FILE} ← AUTO:{name}" if ok
                    else f"⚠️  {RESEARCH_LIST_FILE} 沒有 AUTO:{name} 標記，未生成")
    if text != orig:
        f.write_text(text, encoding="utf-8")
    return msgs


# --------------------------------------------------------------------------
# 抽查（D-20 的 2026-12-06 補第 4 點）：每批一句，由程式抽，不由 Claude 挑。
#   這一批＝跟 base（預設 origin/main）比，改到或新增的研究筆記；先從這批新寫或改過的列裡抽，
#   沒有才從這些筆記的全部列裡抽。種子是候選列的內容：同一批再跑一次抽到的是同一列，
#   所以不能「抽到不喜歡的就重抽」；Basil 自己跑也會得到同一列。
# --------------------------------------------------------------------------
def cmd_spot(base: str = "origin/main") -> int:
    changed = set()
    for args in (("diff", "--name-only", f"{base}...HEAD", "--", "knowledge/"),
                 ("diff", "--name-only", "HEAD", "--", "knowledge/"),
                 ("ls-files", "--others", "--exclude-standard", "--", "knowledge/")):
        out = _git(*args)
        if out is None and args[0] == "diff" and "..." in args[2]:
            print(f"❌ 找不到 {base}（先 git fetch，或指定別的基準：python3 scripts/kb.py spot <分支或 commit>）")
            return 1
        changed |= {l.strip() for l in (out or "").splitlines() if l.strip().endswith(".md")}
    docs = [d for d in collect_docs() if d.rel in changed]
    admitted, _, _ = admitted_evidence(collect_docs())
    adm_ids = {r["編號"] for r in admitted}
    rows = [r for r in parse_evidence(docs)[0] if r["編號"] in adm_ids or research_gate(
        next(d for d in docs if d.rel == r["doc"]))["mode"] != "卡關"]
    if not rows:
        print(f"這一批（跟 {base} 比）沒有改到任何帶證據列的研究筆記，沒得抽。")
        return 0
    fresh = []
    for r in rows:
        old = _git("show", f"{base}:{r['doc']}")
        before = _evidence_rows_of(r["doc"], old) if old else {}
        if before.get(r["編號"]) != " | ".join(r[c] for c in EVID_COLUMNS):
            fresh.append(r)
    pool = fresh or rows
    seed = hashlib.sha256("\n".join(sorted(f"{r['編號']}|{r['說了什麼']}|{r['原句與出處']}" for r in pool))
                          .encode("utf-8")).hexdigest()
    pick = random.Random(seed).choice(sorted(pool, key=lambda r: r["編號"]))
    print(f"抽查：從這一批 {len(docs)} 份筆記、{len(pool)} 列{'新寫或改過的' if fresh else ''}證據裡抽一列"
          f"（種子 {seed[:8]}，同一批再跑也是這一列）\n")
    print(f"編號：{pick['編號']}（{pick['doc']}）")
    print(f"我們寫的：{pick['說了什麼']}")
    print(f"哪裡的誰：{pick['哪裡的誰']}")
    print(f"原句與出處：{pick['原句與出處']}")
    return 0


def cmd_flags() -> int:
    print(render_piles(collect_docs()))
    return 0


def cmd_stale() -> int:
    ch, skip = evidence_changes(collect_docs())
    if skip:
        print(f"⚠️  跳過：{skip}")
        return 0
    if not ch:
        print("沒有頁面的證據變了。")
    for c in ch:
        mark = "❌ 對外發布" if c["published"] else f"草稿（{c['status'] or '沒有 status'}）"
        print(f"{c['page']}｜{mark}｜證據變了，待改寫")
        for s, why in c["reasons"]:
            print(f"   {s}：{why}")
    return 0


def cmd_status() -> int:
    """開工時的三行（.claude/skills/start-work/status.sh 呼叫）。"""
    docs = collect_docs()
    gates = [research_gate(d) for d in docs]
    stuck = sum(1 for g in gates if g["mode"] == "卡關")
    ok = sum(1 for g in gates if g["mode"] == "合格")
    print(f"研究卡在某一關：{stuck} 份（四關全過 {ok} 份；12/6 以前的舊制不算）"
          + ("，清單在研究清單「卡在哪一關」" if stuck else ""))
    ch, skip = evidence_changes(docs)
    if skip:
        print(f"證據變了、待改寫的頁：沒算（{skip}）")
    else:
        pub = sum(1 for c in ch if c["published"])
        print(f"證據變了、待改寫的頁：{len(ch)} 頁" + (f"（其中對外發布 {pub} 頁，要當批改）" if pub else "")
              + ("：" + "、".join(Path(c["page"]).stem for c in ch[:4]) if ch else ""))
    flags = revision_flags(docs)
    piles = revision_piles(docs)
    top = [f"{k} {len(v)} 面" for k, v in piles if k != "歸不到"][:3]
    rest = next((len(v) for k, v in piles if k == "歸不到"), 0)
    print(f"待修訂的旗子：{len(flags)} 面、{len(piles)} 堆；最大的是 {'、'.join(top) or '—'}"
          + (f"；歸不到決定的 {rest} 面" if rest else ""))
    return 0


def cmd_index() -> int:
    """把 AUTO 區塊寫進「含有該標記的」root 文件——標記在哪，內容就生成到哪。"""
    docs = collect_docs()
    blocks = {
        "doc-index": render_doc_index(docs),
        "tag-index": render_tag_index(docs),
        "relation-map": render_relation_map(docs),
        "kb-map": render_kb_map(docs),
    }
    written: dict[str, str] = {}
    for name in ROOT_DOCS:
        f = ROOT / name
        if not f.exists():
            continue
        text = orig = f.read_text(encoding="utf-8")
        for bname, content in blocks.items():
            text, ok = write_auto_block(text, bname, content)
            if ok:
                written[bname] = name
        if text != orig:
            f.write_text(text, encoding="utf-8")
    for bname, target in sorted(written.items()):
        print(f"✅ {target} ← AUTO:{bname}")
    for bname in blocks:
        if bname not in written:
            print(f"⚠️  沒有任何 root 文件含有 AUTO:{bname} 標記，該區塊未生成")
    print(sync_decisions())  # DECISIONS.md 開頭的一覽（行號取決於檔案本身，另外處理）
    for line in sync_theses(admitted_evidence(docs)[0]):  # 論點看板的證據帳本（卡關研究的列不收）
        print(line)
    for line in sync_research_list(docs):  # 研究清單：卡在哪一關、待修訂的旗子歸堆
        print(line)
    for line in ds.sync():  # 設計系統 bundle.css 的 AUTO 區塊
        print(line)
    print(f"— 掃描 {len(docs)} 份文件 —")
    return 0


# --------------------------------------------------------------------------
# check
# --------------------------------------------------------------------------
def cmd_check() -> int:
    docs = collect_docs()
    all_docs = collect_all_md()
    by_rel = {d.rel: d for d in docs}
    errors: list[str] = []
    warns: list[str] = []

    # 1. frontmatter 必填
    for d in docs:
        for field in ("tags", "summary", "date"):
            if not d.fm.get(field):
                errors.append(f"{d.rel}：frontmatter 缺 `{field}`")
        if d.rel.startswith("knowledge/context/") and not d.fm.get("citation"):
            errors.append(f"{d.rel}：frontmatter 缺 `citation`（別人 clone 下來要核得到引用）")
        if d.priority not in VALID_PRIORITY:
            errors.append(
                f"{d.rel}：priority `{d.priority}` 不合法（可用 {'/'.join(sorted(VALID_PRIORITY))}）"
            )

    # 2. 連結有效性（含 root 檔）
    for d in all_docs:
        for _, link in LINK_RE.findall(d.text):
            if link.startswith(("http://", "https://", "mailto:", "#")):
                continue
            clean = link.split("#")[0]
            if not clean:
                continue
            if clean.startswith(GITIGNORED_PREFIXES):
                warns.append(f"{d.rel}：連結指向未進 git 的目錄 → `{link}`（GitHub 上是死連結）")
                continue
            if not d.resolve(clean).exists():
                errors.append(f"{d.rel}：壞連結 → `{link}`")

    # 2b. mermaid click 目標
    for d in all_docs:
        for target in CLICK_RE.findall(d.text):
            if target.startswith(("http://", "https://")):
                continue
            if not (ROOT / target).exists() and not d.resolve(target).exists():
                errors.append(f"{d.rel}：mermaid click 目標不存在 → `{target}`")

    # 3. 關聯區塊
    for d in docs:
        if d.rel.startswith("output/"):
            continue
        parsed = [r for r in d.relations if r.get("parsed")]
        bad = [r for r in d.relations if not r.get("parsed")]
        for r in bad:
            warns.append(f"{d.rel}：關聯格式無法解析 → {r['raw'][:60]}")
        if not d.relations:
            warns.append(f"{d.rel}：沒有 `## 關聯` 區塊（孤兒文件）")
        for r in parsed:
            if r["rel"] not in VALID_RELATIONS:
                warns.append(
                    f"{d.rel}：關係動詞 `{r['rel']}` 不在字彙表（{'/'.join(VALID_RELATIONS)}）"
                )
            tgt = d.resolve(r["path"])
            try:
                tgt_rel = tgt.relative_to(ROOT).as_posix()
            except ValueError:
                continue
            other = by_rel.get(tgt_rel)
            if other is None:
                continue
            back = any(
                o.get("parsed") and other.resolve(o["path"]) == d.path.resolve()
                for o in other.relations
            )
            if not back:
                warns.append(f"單向關聯：{d.rel} —{r['rel']}→ {tgt_rel}，但對方沒回指")

    # 4. 未處理的 revision_pending：照決定歸堆，清單在研究清單（D-20 的 2026-12-06 補第 8 點）。
    #    不在每批問 Basil，所以這裡只提醒一行總數，不逐份列。
    flags = revision_flags(docs)
    if flags:
        warns.append(f"待修訂的旗子 {len(flags)} 面、{len(revision_piles(docs))} 堆（清單在 {RESEARCH_LIST_FILE}「待修訂的旗子」，"
                     f"`python3 scripts/kb.py flags` 也看得到）")

    # 4b. 給人看的研究成果（手冊、知識庫、面向工具的研究）：從研究筆記改寫，不另外維護。
    #     每一頁要用 frontmatter 的 `sources` 列出根據的研究筆記（repo 根目錄起算），
    #     而且要有「這一頁怎麼做出來的」——repo 是公開的，讀者要知道內容從哪來（D-20 的 2026-11-13 補）。
    for d in docs:
        if not d.rel.startswith(HUMAN_LAYER_PREFIXES):
            continue
        srcs = d.fm.get("sources") or []
        if isinstance(srcs, str):
            srcs = [srcs]
        if not srcs:
            errors.append(f"{d.rel}：給人看的頁面缺 `sources`（要列出根據的研究筆記）")
        for s in srcs:
            if not (ROOT / s).exists():
                errors.append(f"{d.rel}：`sources` 指向不存在的檔案 → `{s}`")
        if not re.search(r"^##\s*這一頁怎麼做出來的\s*$", d.text, re.M):
            warns.append(f"{d.rel}：沒有「## 這一頁怎麼做出來的」（讀者要知道內容從哪來、誰看過）")

    # 4c. 網站的網址：放上網站的頁都要有 slug，而且不重複（scripts/site.py 用它當網址）
    seen_slugs: dict[str, str] = {}
    for d in docs:
        if not (d.rel.startswith(SITE_PAGE_PREFIXES) or d.rel in SITE_ROOT_PAGES):
            continue
        slug = d.fm.get("slug")
        if not slug:
            errors.append(f"{d.rel}：放上網站的頁缺 `slug`（網址，英文小寫與連字號，例如 where-no-one-goes）")
            continue
        if not SLUG_RE.match(str(slug)):
            errors.append(f"{d.rel}：`slug` 只能用英文小寫、數字與連字號 → `{slug}`")
        key = d.rel.split("/")[1] + "/" + str(slug) if d.rel.startswith(SITE_PAGE_PREFIXES) else str(slug)
        if key in seen_slugs:
            errors.append(f"{d.rel}：`slug` 跟 {seen_slugs[key]} 重複 → `{slug}`")
        seen_slugs[key] = d.rel

    # 4d. DECISIONS.md：一覽從標題產生，所以編號不能重複、標記不能不見
    dec = ROOT / DECISIONS_FILE
    if dec.exists():
        dec_text = dec.read_text(encoding="utf-8")
        entries, _ = parse_decisions(dec_text)
        seen_ids: dict[str, int] = {}
        for e in entries:
            if e["id"] in seen_ids:
                errors.append(f"{DECISIONS_FILE}：編號 {e['id']} 重複（第 {seen_ids[e['id']]} 行與第 {e['start']} 行）")
            seen_ids[e["id"]] = e["start"]
            if e["id"].startswith("D") and e["status"] == "—":
                warns.append(f"{DECISIONS_FILE}：{e['id']} 標題下一行沒有 `**狀態**：`，一覽標不出狀態")
        if f"<!-- AUTO:{DECISIONS_BLOCK}:start -->" not in dec_text:
            errors.append(f"{DECISIONS_FILE}：開頭的一覽標記（AUTO:{DECISIONS_BLOCK}）不見了")

    # 4e. 證據帳本：證據列的欄位、指到的論點、三段連得回證據列
    ev_errors, ev_warns = check_evidence(docs)
    errors += ev_errors
    warns += ev_warns

    # 4f. 四關：研究筆記的紀錄寫得對不對；卡關的列出來（不算錯誤——卡關是研究的結果，不是格式錯）
    for d in docs:
        g = research_gate(d)
        if g["mode"] == "卡關" and not g["errors"]:
            warns.append(f"{d.rel}：卡關（{'；'.join(n for n, _ in g['failed'])}），證據列不收進論點看板")
        errors += g["errors"]

    # 4g. 證據變了，待改寫：對外發布的頁是錯誤，草稿是提醒
    changes, skip = evidence_changes(docs)
    if skip:
        warns.append(f"沒檢查「證據變了，待改寫」：{skip}")
    for c in changes:
        why = "；".join(f"{Path(s).stem}：{w}" for s, w in c["reasons"])
        msg = f"{c['page']}：證據變了，待改寫——{why}"
        if c["published"]:
            errors.append(msg + "（這一頁對外發布中，要當批改寫）")
        else:
            warns.append(msg)

    # 5. 設計系統（output/design-system/）：token、預設值、元件說明與預覽
    ds_errors, ds_warns = ds.check()
    errors += [f"設計系統：{e}" for e in ds_errors]
    warns += [f"設計系統：{w}" for w in ds_warns]

    for e in errors:
        print(f"❌ {e}")
    for w in warns:
        print(f"⚠️  {w}")
    print(f"\n— {len(docs)} 份文件；{len(errors)} 個錯誤、{len(warns)} 個提醒 —")
    return 1 if errors else 0


def main() -> int:
    cmd = sys.argv[1] if len(sys.argv) > 1 else "all"
    if cmd == "index":
        return cmd_index()
    if cmd == "check":
        return cmd_check()
    if cmd == "spot":
        return cmd_spot(*sys.argv[2:3])
    if cmd == "flags":
        return cmd_flags()
    if cmd == "stale":
        return cmd_stale()
    if cmd == "status":
        return cmd_status()
    if cmd == "all":
        rc = cmd_index()
        print()
        return cmd_check() or rc
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
