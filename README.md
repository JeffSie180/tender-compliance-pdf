# tender-compliance-pdf

這個 [Claude Code](https://claude.com/claude-code) Agent Skill 幫你做開標規範的達標佐證。

它讀開標規範，逐項找原廠文件，在原文標出對應的規範項次，最後產生一份 PDF。不限品牌，不限產品類型。

目前版本：**1.2.0**。各版本的變更見 [CHANGELOG.md](CHANGELOG.md)。

## 產出

你會得到兩樣東西：

1. `<案名>_達標佐證.pdf`
2. `原廠文件/`，內含下載的原廠 PDF 和 `spec.json`

PDF 包含：

- **規範對照表**：每項規範一列。每列有結果（符合、部分佐證、不符）、說明，以及最後一行的佐證頁碼。頁碼格式為「文件 原文 p.N → 本檔第M頁」。
- **原廠文件引用頁**：只收有引用的頁面和各文件封面。引用的原文有黃底紅框，旁邊標規範項次。
- **書籤**：可直接跳到各文件和各引用頁。
- **頁碼**：每頁右下角有「Page N / 總頁數」。

`spec.json` 記錄所有判斷。你改它之後可以重新產生 PDF，不必重做查證。

## 需求

- macOS。腳本使用 `/System/Library/Fonts/Supplemental/Arial Unicode.ttf` 字型，`SKILL.md` 使用 `textutil` 轉換 .docx 和 .doc。
- [uv](https://docs.astral.sh/uv/)。執行時自動取得 PyMuPDF。
- 可上網。Claude 需要下載原廠文件。

## 安裝

把這個 repo 複製到 Claude Code 的 skills 資料夾：

```bash
git clone https://github.com/JeffSie180/tender-compliance-pdf ~/.claude/skills/tender-compliance-pdf
```

更新：

```bash
git -C ~/.claude/skills/tender-compliance-pdf pull --ff-only
```

只想用在單一專案時，複製到該專案的 `.claude/skills/tender-compliance-pdf`。

## 用 Claude Code 使用

1. 把開標規範（.docx、.doc 或 .pdf）放進一個資料夾。
2. 在該資料夾開啟 Claude Code。
3. 輸入下面的指令。把檔名換成你的規範檔。

```
/tender-compliance-pdf 依照 @開標規範.docx 找原廠文件，做一份達標佐證 PDF
```

你也可以不用指令，直接說「幫這份開標規範做達標佐證」。Claude 會自動載入這個 skill。

接下來的流程：

1. Claude 讀規範，為每個可驗收的要求編項次。
2. 規範沒寫產品型號時，Claude 會問你。請回答型號。
3. Claude 下載原廠文件到 `原廠文件/`。官網擋自動下載時，Claude 會改用公開鏡像，或請你自行下載。
4. Claude 逐項查證，寫 `原廠文件/spec.json`，產生 PDF。
5. Claude 回報幾項符合、部分佐證、不符，並列出它代選的料件和非官網來源。

### 修改結果

- 要改某項的結果或說明，直接告訴 Claude。
- 要自己改，編輯 `原廠文件/spec.json`，再執行：

```bash
uv run -q --with pymupdf python -I ~/.claude/skills/tender-compliance-pdf/scripts/build.py 原廠文件/spec.json "案名_達標佐證.pdf"
```

`spec.json` 的欄位說明在 [SKILL.md](SKILL.md) 第 4 節。

## 用個人 agent 使用

「個人 agent」指你自己寫的、或 Claude Code 以外的 agent 程式。這個 skill 是一份指示（`SKILL.md`）加兩支腳本。符合下列條件的 agent 都能使用：

- agent 能執行 shell 指令。
- agent 能讀寫本機檔案。
- agent 能上網下載 PDF。

設定步驟：

1. 把 repo 複製到任一資料夾，例如 `~/agents/tender-compliance-pdf`。
2. 在 agent 的 system prompt 放入 `SKILL.md` 的內容。
3. 把 `SKILL.md` 內的 `~/.claude/skills/tender-compliance-pdf` 全部改成你的實際路徑。
4. 給 agent 一個工作資料夾，放開標規範。`原廠文件/` 和 PDF 都會寫在這裡。
5. 對 agent 下任務，例如「依照 開標規範.docx 做達標佐證 PDF」。

兩支腳本可以獨立執行：

| 腳本 | 用途 | 指令 |
|---|---|---|
| `scripts/grep_pdf.py` | 找關鍵字，印出頁碼 | `uv run -q --with pymupdf python -I scripts/grep_pdf.py <pdf> "關鍵字"` |
| `scripts/grep_pdf.py` | 印出整頁文字 | `uv run -q --with pymupdf python -I scripts/grep_pdf.py <pdf> --page N` |
| `scripts/build.py` | 由 `spec.json` 產生 PDF | `uv run -q --with pymupdf python -I scripts/build.py <spec.json> <輸出.pdf>` |

### 不是 macOS 時

- 在 `scripts/build.py` 第 9 行，把 `FONT` 改成你系統上的 CJK 字型路徑。
- `textutil` 只存在於 macOS。改用 `pandoc` 或 LibreOffice 把 .docx 和 .doc 轉成文字。
- 這兩項改動沒有在 macOS 以外測試。

## 疑難排解

| 狀況 | 處理 |
|---|---|
| `build.py` 回報「找不到」某個字串 | `highlight` 要和原文一字不差。用 `grep_pdf.py --page N` 印出該頁，再複製原文。 |
| `build.py` 回報頁碼超出 | `page` 是 PDF 實際頁序，不是頁尾印的頁碼。用 `grep_pdf.py` 確認。 |
| 官網下載失敗 | 請 Claude 改用公開鏡像，或你自己下載後放進 `原廠文件/`。 |
| 中文顯示成方塊 | 確認 `FONT` 路徑的字型存在。 |

## 限制

- 「符合」由 Claude 依原文判斷。腳本只確認標注的字串存在，不確認它的意思。投標前請人工核對每一項。
- 原廠官網若擋自動下載，Claude 不會偽裝或繞過。來源會列在對照表。
- 原廠文件的著作權屬於各原廠。本 repo 不含任何原廠文件。

## 授權

[MIT](LICENSE)。執行時使用的 [PyMuPDF](https://pymupdf.readthedocs.io/) 另採 AGPL-3.0／商業雙授權。
