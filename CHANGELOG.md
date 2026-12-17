# 版本說明

格式：版本號、日期、變更類型。版本號採 主版本.次版本.修正版本。

- 主版本：產出的 PDF 結構或 `spec.json` 格式不相容。
- 次版本：新增功能或版面變更，舊的 `spec.json` 仍可使用。
- 修正版本：只修正錯誤或文件。

## 2.0.0（2026-12-17）

### 破壞性變更
- 改以 Claude Code plugin 發佈。`SKILL.md` 與 `scripts/` 移到 `skills/tender-compliance-pdf/`。
- 舊的 `git clone` 到 `~/.claude/skills/` 的安裝方式不再適用。請改用 plugin 安裝。
- 指令改為 `/tender-compliance-pdf:tender-compliance-pdf`。直接說明需求仍會自動載入。

### 新增
- `.claude-plugin/plugin.json` 與 `.claude-plugin/marketplace.json`。
- 安裝與更新說明。第三方 marketplace 預設不自動更新，README 說明如何開啟。

### 變更
- `SKILL.md` 內的腳本路徑改用 `${CLAUDE_SKILL_DIR}`，不再寫死 `~/.claude/skills/...`。
- `SKILL.md` 的維護段落改為 plugin 發佈流程：修改後遞增 `version`。
- README 的「用個人 agent 使用」縮短為「用其他 agent 使用」。

### 相容性
- `spec.json` 格式不變。舊專案的 `原廠文件/spec.json` 可直接使用。

## 1.2.0（2026-12-17）

### 變更
- 重寫 `README.md`：新增安裝、Claude Code 使用步驟、個人 agent 使用步驟、疑難排解。
- 新增本檔 `CHANGELOG.md`。

### 不變
- `scripts/` 與 `SKILL.md` 沒有改動。舊的 `spec.json` 可直接使用。

## 1.1.0（2026-12-17）

### 變更
- 對照表移除「原廠佐證」欄。
- 佐證頁碼改寫在「結果 / 說明」欄的最後一行，格式為「文件 原文 p.N → 本檔第M頁」。
- 每頁右下角新增「Page N / 總頁數」。
- 封面頁的說明文字改為「佐證頁格式」。

### 相容性
- `spec.json` 格式不變。

## 1.0.0（2026-12-17）

### 新增
- 首次發佈。
- `SKILL.md`：從讀規範、下載原廠文件、逐項查證，到產生 PDF 的完整流程。
- `scripts/build.py`：由 `spec.json` 產生達標佐證 PDF（對照表、原文標注、書籤）。
- `scripts/grep_pdf.py`：在 PDF 中找關鍵字，並印出頁碼或整頁文字。
