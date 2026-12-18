# tender-compliance-pdf

這個 [Claude Code](https://claude.com/claude-code) plugin 幫你做開標規範的達標文件。

它讀開標規範，逐項找原廠文件，在原文標出對應的規範項次，最後產生一份 PDF。不限品牌，不限產品類型。

目前版本：**3.0.5**。各版本的變更見 [CHANGELOG.md](CHANGELOG.md)。

## ⚠️ 隱私與去識別化

**開標規範常含個人資料與機密。請在使用前閱讀這一節。**

這個 plugin 的原則：個資不離開你的電腦，也不進入產出的 PDF。

- **不外送。** Claude 搜尋和下載原廠文件時，只使用廠牌、產品型號、技術名詞、文件編號。不會把機關名、案名、案號、人名、預算或規範原文送到搜尋引擎或其他網站。
- **不寫入。** `spec.json`、PDF、輸出檔名都不得含個資。承辦人、電話、email、地址、身分證號、統一編號、機關與廠商名稱，一律改成「〔已遮蔽〕」或通用代稱。
- **自動檢查。** `build.py` 產生 PDF 前會檢查對照表文字與檔名。發現疑似個資就中止。用 `--deny "機關名,廠商名"` 指定一定不能出現的詞。這些詞只寫在指令裡，不會存進檔案。
- **規範原檔不複製。** 不放進輸出資料夾，也不放進 repo。

你要知道的限制：

- 自動檢查只是規則比對，會漏抓沒有標籤的姓名和機關名稱。**交付前請自己重讀對照表。**
- 規範內容仍會進入你和 Claude 的對話，由 Claude 讀取。若規範屬機密，請先確認你的 Claude 使用條款與公司規定允許。
- PDF 會交給審查方。請確認裡面沒有你不想公開的資訊。
- 不要把案件資料提交到本 repo。

單獨檢查任何檔案：

```bash
uv run -q --with pymupdf python -I skills/tender-compliance-pdf/scripts/pii_check.py <檔案>
```

## 產出

你會得到兩樣東西：

1. `<案名>_達標文件.pdf`
2. `原廠文件/`，內含下載的原廠 PDF 和 `spec.json`

PDF 只有兩種版本：

| 版本 | 指令選項 | 內容 | 用途 |
|---|---|---|---|
| 精簡版（預設） | 無 | 對照表只有項次、規範內容、頁碼（寫成「p.本檔頁碼」），加各文件封面與紅框佐證頁 | 平常交付與自己查頁碼 |
| 對外版 | `--external` | 只有紅框佐證頁，不附對照表與封面 | 只要原廠佐證頁時 |

兩種版本都不含結果、說明、依據、原廠文件頁碼與引用文件清單。判斷結果、備註與文件版本只記在 `spec.json`，由 Claude 在對話中回報。

紅框佐證頁的格式：

- **頂端紅框**：框內是規範原文。紅線連到原文中的黃底標注。同一頁對應多項時，紅框由上往下疊。
- **依項次排序**：佐證頁依規範項次排列。一頁被多項引用時只出現一次，排在最小項次的位置。
- **規範對照表**（精簡版）：每項規範一列，最後一欄是本檔頁碼，例如「p.6；p.7」。
- **書籤**：可直接跳到各項的佐證頁。
- **頁碼**：每頁左下角有「Page N / 總頁數」。

`spec.json` 記錄所有判斷。你改它之後可以重新產生 PDF，不必重做查證。

## 需求

- Claude Code 2.1.275 或更新版本。
- macOS。腳本使用 `/System/Library/Fonts/Supplemental/Arial Unicode.ttf` 字型，skill 使用 `textutil` 轉換 .docx 和 .doc。
- [uv](https://docs.astral.sh/uv/)。執行時自動取得 PyMuPDF。
- 可上網。Claude 需要下載原廠文件。

## 安裝

在 Claude Code 輸入：

```
/plugin install tender-compliance-pdf --marketplace JeffSie180/tender-compliance-pdf
```

或在終端機執行：

```bash
claude plugin marketplace add JeffSie180/tender-compliance-pdf
claude plugin install tender-compliance-pdf@tender-compliance-pdf
```

## 更新

第三方 marketplace 預設**不會**自動更新。請擇一：

- **開啟自動更新（建議）**：在 Claude Code 輸入 `/plugin`，選 **Marketplaces**，選 `tender-compliance-pdf`，開啟 auto-update。之後 Claude Code 啟動時會在背景更新。
- **手動更新**：輸入 `/plugin marketplace update tender-compliance-pdf`，或在終端機執行 `claude plugin update tender-compliance-pdf@tender-compliance-pdf`。

只有 `plugin.json` 的 `version` 改變時，使用者才會收到新版。更新後請重新啟動 Claude Code。

## 用 Claude Code 使用

1. 把開標規範（.docx、.doc 或 .pdf）放進一個資料夾。
2. 在該資料夾開啟 Claude Code。
3. 輸入下面的指令。把檔名換成你的規範檔。

```
/tender-compliance-pdf:tender-compliance-pdf 依照 @開標規範.docx 找原廠文件，做一份達標文件 PDF
```

你也可以不用指令，直接說「幫這份開標規範做達標文件」。Claude 會自動載入這個 skill。

接下來的流程：

1. Claude 讀規範，為每個可驗收的要求編項次。
2. 規範沒寫產品型號時，Claude 會問你。請回答型號。
3. Claude 下載原廠文件到 `原廠文件/`。官網擋自動下載時，Claude 會改用公開鏡像，或請你自行下載。
4. Claude 逐項查證，寫 `原廠文件/spec.json`，產生 PDF。
5. Claude 回報幾項符合、部分佐證、不符，並列出它代選的料件和非官網來源。
6. 要只含紅框佐證頁時，告訴 Claude「產生對外版」。Claude 會加上 `--external`，不附對照表與封面。

### 修改結果

- 要改某項的結果或說明，直接告訴 Claude。
- 要自己改，編輯 `原廠文件/spec.json`，再請 Claude 重新產生 PDF。

`spec.json` 的欄位說明在 [SKILL.md](skills/tender-compliance-pdf/SKILL.md) 第 4 節。

## 用其他 agent 使用

這個 skill 符合 [Agent Skills 規格](https://agentskills.io/specification)：一個資料夾加 `SKILL.md`。Codex、OpenCode、[OpenBot](https://github.com/openbot-hub/openbot) 和其他支援這個規格的 agent 都能讀。agent 需要能執行 shell、讀寫檔案、上網。

安裝一次，多個 agent 共用：

```bash
git clone https://github.com/JeffSie180/tender-compliance-pdf ~/src/tender-compliance-pdf
mkdir -p ~/.agents/skills
ln -s ~/src/tender-compliance-pdf/skills/tender-compliance-pdf ~/.agents/skills/tender-compliance-pdf
```

如果 agent 找不到符號連結，改用 `cp -R` 複製整個 `skills/tender-compliance-pdf` 資料夾。更新時在 `~/src/tender-compliance-pdf` 執行 `git pull`，用複製的要重新複製。

| Agent | skill 位置 | 叫用方式 |
|---|---|---|
| Codex | `~/.agents/skills`（舊的 `$CODEX_HOME/skills` 也讀）、專案的 `.agents/skills` | 輸入 `$tender-compliance-pdf`，或用 `/skills` 選 |
| OpenCode | `~/.config/opencode/skills`、`~/.agents/skills`、`~/.claude/skills`、專案的 `.opencode/skills` | 模型依 `description` 自動載入，或直接說明要用這個 skill |
| OpenBot | `~/.agents/skills`（唯讀）、專案的 `.agents/skills` 與 `.claude/skills` | 聊天輸入 `$` 選 `home:tender-compliance-pdf`，或直接用自然語言 |

OpenBot 是跑多個 agent 的桌面工作區。Codex、Grok、OpenCode、Cursor、Cline 自己讀 `~/.agents/skills`。Claude Code 由 OpenBot 以 plugin 提供。讀不了資料夾的 agent（例如自訂 ACP agent），OpenBot 會把 skill 清單放進指示，由模型決定用不用。

使用前請注意：

- **腳本路徑：** `SKILL.md` 的 `${CLAUDE_SKILL_DIR}` 只有 Claude Code 會自動替換。其他 agent 請告訴它「skill 資料夾就是 `SKILL.md` 所在的資料夾」。
- **權限：** OpenBot 的 agent 預設以完整權限且不逐步確認的方式執行。這個 skill 會下載檔案、執行腳本、寫入檔案，請只在可信任的資料夾使用並先備份。
- **隱私：** 開標規範會送到你所選 agent 的模型供應商。去識別化規則仍會生效，但不能阻止這一點。
- **環境：** 需要 `uv`。`build.py` 的字型是 macOS 路徑，其他系統要改。Codex 的沙箱預設可能限制網路，請依需要開放。

我只在 Claude Code 測試過。以上其他 agent 的資訊來自它們的官方文件與原始碼，第一次使用請先用假規範試跑。

## 疑難排解

| 狀況 | 處理 |
|---|---|
| `build.py` 回報「找不到」某個字串 | `highlight` 要和原文一字不差。跨行的句子可以整句寫，不必拆開。用 `grep_pdf.py --page N` 印出該頁，再複製原文。 |
| `build.py` 回報頁碼超出 | `page` 是 PDF 實際頁序，不是頁尾印的頁碼。用 `grep_pdf.py` 確認。 |
| 官網下載失敗 | 請 Claude 改用公開鏡像，或你自己下載後放進 `原廠文件/`。 |
| 中文顯示成方塊 | 確認 `scripts/build.py` 第 9 行 `FONT` 的字型檔存在。非 macOS 要改這個路徑。 |
| 更新後沒有變化 | 確認已重新啟動 Claude Code，並用 `/plugin` 檢查版本。 |

## 限制

- 「符合」由 Claude 依原文判斷。腳本只確認標注的字串存在，不確認它的意思。投標前請人工核對每一項。
- 原廠官網若擋自動下載，Claude 不會偽裝或繞過。文件來源與版本只記在 `spec.json`，PDF 不含，請另外保存。
- 原廠文件的著作權屬於各原廠。本 repo 不含任何原廠文件。

## 授權

[MIT](LICENSE)。執行時使用的 [PyMuPDF](https://pymupdf.readthedocs.io/) 另採 AGPL-3.0／商業雙授權。
