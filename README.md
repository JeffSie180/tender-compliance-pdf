# tender-compliance-pdf

[Claude Code](https://claude.com/claude-code) Agent Skill：依開標規範逐項尋找原廠文件，在原文標注對應哪一項規範，統整成一份達標佐證 PDF。不限品牌與產品類型。

## 產出

一份 PDF，內容包含：

- **規範對照表**：每項規範的結果（符合／部分佐證／不符）、說明，以及說明欄最後一行的佐證頁碼（原文頁碼 → 本檔頁碼）
- **原廠文件引用頁**：只節錄有引用的頁面與各文件封面，原文以黃底紅框標注，並標上規範項次
- **書籤**：可直接跳到各文件與引用頁

原廠 PDF 與設定檔 `spec.json` 另存在 `原廠文件/`，修改後可重新產生。

## 需求

- macOS（使用內建的 Arial Unicode 字型與 `textutil`）
- [uv](https://docs.astral.sh/uv/)（執行時自動取得 PyMuPDF）

## 安裝

```bash
git clone https://github.com/JeffSie180/tender-compliance-pdf ~/.claude/skills/tender-compliance-pdf
```

更新：

```bash
git -C ~/.claude/skills/tender-compliance-pdf pull
```

## 使用

在放有開標規範（.docx、.doc 或 .pdf）的資料夾開啟 Claude Code，輸入：

```
/tender-compliance-pdf 依照 @範例伺服器開標規範.docx 找原廠文件，做一份達標佐證 PDF
```

也可以不打指令，直接說「幫這份開標規範做達標佐證」。流程與 `spec.json` 格式見 [SKILL.md](SKILL.md)。

## 限制

- 「符合」由 Claude 依原文判斷。腳本只確認標注的字串存在，不確認它的意思；投標前請人工核對每一項。
- 原廠官網若擋自動下載，會改用公開鏡像上的原廠原版 PDF，或請你自行下載；來源會列在對照表。
- 原廠文件的著作權屬於各原廠，本 repo 不含任何原廠文件。

## 授權

[MIT](LICENSE)。執行時使用的 [PyMuPDF](https://pymupdf.readthedocs.io/) 另採 AGPL-3.0／商業雙授權。
