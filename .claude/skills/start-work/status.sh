#!/bin/bash
# 開工：把 ResQ Hub 現況的原始資料一次印出來，給 Claude 整理成 10 行以內。
# 只讀——不改檔、不 commit、不 merge、不動主資料夾（只有 git fetch 會更新「GitHub 上現在長怎樣」的紀錄）。
#
#   bash .claude/skills/start-work/status.sh          完整
#   bash .claude/skills/start-work/status.sh short    只印「隔了多久」與「在等 Basil 的」
#
# 內容一律讀 GitHub 上的 main（origin/main），不讀這個工作區的檔案：工作區可能是舊的。
set -u
export LC_ALL=en_US.UTF-8
MODE="${1:-full}"
cd "$(git rev-parse --show-toplevel)" || exit 1
MAIN="$(dirname "$(git rev-parse --path-format=absolute --git-common-dir)")"
REF=origin/main

git fetch -q --prune origin 2>/dev/null || echo "⚠️ 連不上 GitHub：下面是上次抓到的狀態，可能是舊的"
show() { git show "$REF:$1" 2>/dev/null; }
cutline() { cut -c1-"${1:-150}"; }
OPEN_PRS="$(gh pr list --state open --limit 30 --json number,title,createdAt,headRefName,statusCheckRollup 2>/dev/null)" \
  || { OPEN_PRS='[]'; echo "⚠️ gh 讀不到 PR（沒登入或沒網路）：PR 那幾段是空的，不代表沒有"; }
OPEN_HEADS="$(echo "$OPEN_PRS" | jq -r '.[].headRefName' 2>/dev/null)"

echo "== 0. 隔了多久"
echo "今天 $(date +%F)"
echo "main 最近一次變動：$(git log -1 --format='%cs（%cr）' "$REF")"
echo "任何分支最近一次變動：$(git for-each-ref --sort=-committerdate --format='%(committerdate:short)（%(committerdate:relative)）%(refname:short)' refs/remotes/origin | grep -v '）origin$' | head -1)"

echo
echo "== 1. 在等 Basil 的"
echo "-- 1a 開著的 PR（等他說「你 merge」）"
echo "$OPEN_PRS" | jq -r '.[] | "\(.createdAt[0:10]) #\(.number) \(.title)｜檢查：\(
    [.statusCheckRollup[]? | (.conclusion // .state // "PENDING")] as $c
    | if ($c|length)==0 then "沒有"
      elif ($c|all(.=="SUCCESS" or .=="SKIPPED" or .=="NEUTRAL")) then "全過"
      elif ($c|any(.=="FAILURE" or .=="ERROR" or .=="TIMED_OUT" or .=="CANCELLED")) then "有沒過的"
      else "還在跑" end)"' 2>/dev/null
[ "$(echo "$OPEN_PRS" | jq 'length' 2>/dev/null)" = "0" ] && echo "（沒有）"

echo "-- 1b 研究：寫好三行、等他點頭的檢驗題（knowledge/研究清單.md）"
show knowledge/研究清單.md | grep '^| R-' | grep '📝 待點頭' | awk -F'|' '{print $2 "｜" $3}' | cutline 170
show knowledge/研究清單.md | grep '^| R-' | grep -q '📝 待點頭' || echo "（沒有）"
echo "-- 1c 研究：已點頭、還沒跑的檢驗題"
show knowledge/研究清單.md | grep '^| R-' | grep '✔ 已點頭' | awk -F'|' '{print $2 "｜" $3}' | cutline 110
echo "-- 1d 收件匣：他丟來、還沒處理的（表格裡沒劃掉的列；raw/收件匣/ 的檔）"
show knowledge/研究清單.md | sed -n '/^## 收件匣/,/^## 問題清單/p' | grep '^| 20' | grep -v '~~' | cutline 200
if [ -d "$MAIN/raw/收件匣" ]; then
  N="$(find "$MAIN/raw/收件匣" -type f ! -name '.*' | wc -l | tr -d ' ')"
  echo "raw/收件匣/ 裡有 $N 個檔"; find "$MAIN/raw/收件匣" -type f ! -name '.*' -exec basename {} \; | head -8
else
  echo "raw/收件匣/ 不存在（沒有檔）"
fi
echo "-- 1e DECISIONS 第三節「下一個 session 從這裡開始」還沒勾的（注意那段文字上寫的日期，可能已經過時）"
show DECISIONS.md | sed -n '/^## 三、/,/^## 四、/p' | grep -m1 '下一個 session 從這裡開始' | cutline 120
show DECISIONS.md | sed -n '/^## 三、/,/^## 四、/p' | grep -E '^[0-9]+\. \[ \]' | cutline 150
echo "-- 1f DECISIONS 一覽裡標了「待 Basil」的"
show DECISIONS.md | sed -n '/AUTO:decision-overview:start/,/AUTO:decision-overview:end/p' | grep '^|' | grep '待 Basil' | awk -F'|' '{print $2 "｜" $3 "｜" $4}'
echo "-- 1g 研究的品質與待修訂（kb.py status：卡關的研究、證據變了的頁、待修訂的旗子；D-20 的 2026-12-06 補）"
# 一樣讀 GitHub 上的 main：把那一版的檔案解到暫存資料夾，用它自己的 kb.py 算；git 歷史借這個 repo 的
KBTMP="$(mktemp -d)"
if git archive "$REF" knowledge output scripts DECISIONS.md 2>/dev/null | tar -x -C "$KBTMP" 2>/dev/null \
   && KBOUT="$(GIT_DIR="$(git rev-parse --absolute-git-dir)" GIT_WORK_TREE="$KBTMP" KB_GIT_REF="$REF" \
      python3 "$KBTMP/scripts/kb.py" status 2>/dev/null)"; then echo "$KBOUT"
else
  echo "（main 上的 kb.py 還沒有 status 指令，或算不出來）"
fi
rm -rf "$KBTMP"

[ "$MODE" = "short" ] && exit 0

echo
echo "== 2. 上次做到哪"
echo "-- 2a 最近進 main 的 5 件"
gh pr list --state merged --limit 5 --json number,title,mergedAt --jq '.[] | "\(.mergedAt[0:10]) #\(.number) \(.title)"' 2>/dev/null
echo "-- 2b 做到一半、沒收尾的（工作區有沒存的修改，或分支有 commit 卻沒開 PR）"
FOUND=0
while IFS= read -r WT; do
  [ -d "$WT" ] || continue
  BR="$(git -C "$WT" branch --show-current 2>/dev/null)"
  DIRTY="$(git -C "$WT" status --short 2>/dev/null | wc -l | tr -d ' ')"
  AHEAD="$(git -C "$WT" rev-list --count "$REF"..HEAD 2>/dev/null || echo 0)"
  HASPR=no; echo "$OPEN_HEADS" | grep -qx "$BR" && HASPR=yes
  if [ "$DIRTY" != "0" ] || { [ "$AHEAD" != "0" ] && [ "$HASPR" = "no" ]; }; then
    FOUND=1
    ME=""; [ "$WT" = "$PWD" ] && ME="〔就是現在這個 session〕"
    echo "$(basename "$WT")${ME}（分支 ${BR:-無}）：沒存的修改 $DIRTY 個檔、比 main 多 $AHEAD 個 commit、開著的 PR：$HASPR"
    [ "$AHEAD" != "0" ] && git -C "$WT" log -1 --format='   最後一個 commit：%cs %s' | cutline 120
  fi
done < <(git worktree list --porcelain | sed -n 's/^worktree //p')
while IFS= read -r RB; do
  B="${RB#origin/}"; [ "$B" = "main" ] || [ "$B" = "HEAD" ] || [ "$RB" = "origin" ] && continue
  AHEAD="$(git rev-list --count "$REF".."$RB" 2>/dev/null || echo 0)"
  if [ "$AHEAD" != "0" ] && ! echo "$OPEN_HEADS" | grep -qx "$B"; then
    FOUND=1
    echo "GitHub 上的分支 $B：比 main 多 $AHEAD 個 commit、沒有開著的 PR｜$(git log -1 --format='%cs %s' "$RB" | cutline 90)"
  fi
done < <(git for-each-ref --format='%(refname:short)' refs/remotes/origin)
[ "$FOUND" = "0" ] && echo "（沒有）"

echo
echo "== 3. 上次決定了什麼（main 上最近 5 個「決策｜」commit）"
git log "$REF" --no-merges --grep='^決策｜' --format='%cs %s' -5 | cutline 150

echo
echo "== 4. 最卡的未決（DECISIONS 一覽裡標 🔥 的；已有結論的不算）"
OV="$(show DECISIONS.md | sed -n '/AUTO:decision-overview:start/,/AUTO:decision-overview:end/p' | grep '^|' | grep '🔥' | grep -v '✅')"
if [ -n "$OV" ]; then echo "$OV" | awk -F'|' '{print $2 "｜" $3 "｜" $4}'
else show DECISIONS.md | grep '^### 🔥' | grep -v '✅' | cutline 120; fi

echo
echo "== 5. 主資料夾（Basil 從這裡或 Obsidian 看檔案）"
echo "分支：$(git -C "$MAIN" branch --show-current)｜沒存的修改：$(git -C "$MAIN" status --short | wc -l | tr -d ' ') 個檔｜落後 GitHub 的 main：$(git -C "$MAIN" rev-list --count HEAD.."$REF") 個 commit"

echo
echo "== 6. 額度與排程不在這支腳本裡：用 mcp__ccd_session_mgmt__get_usage 與 mcp__scheduled-tasks__list_scheduled_tasks 看"
