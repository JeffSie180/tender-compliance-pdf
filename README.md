# tender-compliance-pdf

這個 skill 幫使用者做開標規範的達標文件。它讀開標規範。它逐項找原廠文件，在原文標出對應的規範項次。最後它產生一份 PDF。不限品牌，不限產品類型。

目前版本：**3.1.2**。變更見 [CHANGELOG.md](CHANGELOG.md)。

## 給 AI Agent：安裝步驟

這一節的讀者是 AI agent。使用者要求安裝這個 skill 時，照下列步驟做。每個步驟執行前，先告訴使用者要做什麼。

1. 執行 `uv --version`。找不到 `uv` 時，請使用者安裝（<https://docs.astral.sh/uv/>）。不要自己安裝。
2. 依 agent 的環境，選一種安裝方式。

   **Claude Code：**

   ```bash
   claude plugin marketplace add JeffSie180/tender-compliance-pdf
   claude plugin install tender-compliance-pdf@tender-compliance-pdf
   ```

   安裝後，請使用者重新啟動 Claude Code。

   **其他 agent（Codex、OpenCode、OpenBot、Antigravity CLI 等）：**

   ```bash
   git clone https://github.com/JeffSie180/tender-compliance-pdf ~/src/tender-compliance-pdf
   mkdir -p ~/.agents/skills
   ln -s ~/src/tender-compliance-pdf/skills/tender-compliance-pdf ~/.agents/skills/tender-compliance-pdf
   ```

   如果 agent 不讀 `~/.agents/skills`，改放到它自己的 skill 資料夾。Codex 讀 `~/.agents/skills`。OpenCode 另外讀 `~/.config/opencode/skills`。Antigravity CLI 讀 `~/.agents/skills`，也讀 `~/.gemini/config/skills`。符號連結無效時，改用 `cp -R` 複製整個 `skills/tender-compliance-pdf` 資料夾。

   **Windows（PowerShell）：** 用 junction 取代 `ln -s`，不需要系統管理員權限。

   ```powershell
   git clone https://github.com/JeffSie180/tender-compliance-pdf "$HOME\src\tender-compliance-pdf"
   New-Item -ItemType Directory -Force "$HOME\.agents\skills"
   New-Item -ItemType Junction -Path "$HOME\.agents\skills\tender-compliance-pdf" -Target "$HOME\src\tender-compliance-pdf\skills\tender-compliance-pdf"
   ```

3. 確認安裝成功。檢查 `~/.agents/skills/tender-compliance-pdf/SKILL.md` 存在（Windows 用 `dir`）。Claude Code 改用 `claude plugin list`。Antigravity CLI 要先輸入 `/skills reload`，不必重新啟動。
4. 使用前先讀 `SKILL.md`。第一章是隱私規則，必須遵守。
5. `SKILL.md` 裡的 `${CLAUDE_SKILL_DIR}` 是 `SKILL.md` 所在的資料夾。只有 Claude Code 會自動替換它。
6. 不要把案件資料、原廠 PDF 或規範原檔放進這個 repo。不要 force push。

## ⚠️ 隱私與去識別化

開標規範常含個人資料與機密。原則：個資不離開使用者的電腦，也不進入 PDF。

- **不外送。** 搜尋和下載時只用廠牌、型號、技術名詞、文件編號。不送機關名、案名、案號、人名、預算或規範原文。
- **不寫入。** `spec.json`、PDF、輸出檔名都不得含個資。用「〔已遮蔽〕」或通用代稱取代。
- **自動檢查。** `build.py` 產生 PDF 前會檢查。發現疑似個資就中止。用 `--deny "機關名,廠商名"` 指定一定不能出現的詞。這些詞只寫在指令裡，不存進檔案。
- **規範原檔不複製。** 不放進輸出資料夾，也不放進 repo。

限制：

- 自動檢查只做規則比對，會漏抓沒有標籤的姓名和機關名稱。**交付前，使用者要自己重讀對照表。**
- 規範內容仍會進入使用者和 agent 的對話。模型供應商會處理這些內容。機密規範請先確認使用條款與公司規定。
- 單獨檢查任何檔案：`uv run -q --with pymupdf python -I skills/tender-compliance-pdf/scripts/pii_check.py <檔案>`

## 產出

1. `<案名>_達標文件.pdf`
2. `原廠文件/`：下載的原廠 PDF 和 `spec.json`

PDF 有兩種版本：

| 版本 | 選項 | 內容 |
|---|---|---|
| 精簡版（預設） | 無 | 對照表（項次、規範內容、頁碼）、各文件封面、紅框佐證頁 |
| 對外版 | `--external` | 只有紅框佐證頁 |

PDF 不含判斷結果、說明、依據和文件版本。這些只記在 `spec.json`。agent 在對話中回報這些內容。

佐證頁的格式：

- 頂端紅框寫規範原文。
- 紅線連到原文中的黃底標注。
- 同一頁對應多項時，紅框由上往下疊。
- 頁面依項次排序。
- 每頁左下角有「Page N / 總頁數」。
- 每份 PDF 有書籤。

使用者可以編輯 `spec.json`，再請 agent 重新產生 PDF。不必重做查證。欄位說明在 [SKILL.md](skills/tender-compliance-pdf/SKILL.md) 第 4 節。

## 需求

- macOS、Windows 或 Linux。
- 支援中文的字型。macOS 與 Windows 內建（Arial Unicode、微軟正黑體）。Linux 請安裝 `fonts-noto-cjk`。要用別的字型時，把檔案路徑設進環境變數 `TENDER_FONT`。
- 規範檔用 .docx 或 .pdf。.doc 需要 macOS 的 `textutil` 或 LibreOffice，否則先用 Word 另存成 .docx。
- [uv](https://docs.astral.sh/uv/)。執行時自動取得 PyMuPDF 和 fontTools。
- 可上網。
- Claude Code 2.1.275 或更新版本（只在用 Claude Code 時需要）。

## 安裝與更新（使用者）

安裝：在 Claude Code 輸入 `/plugin install tender-compliance-pdf --marketplace JeffSie180/tender-compliance-pdf`。也可以請 agent 照「給 AI Agent」一節安裝。

更新：第三方 marketplace 預設不會自動更新。擇一：

- 輸入 `/plugin`，選 **Marketplaces**，選 `tender-compliance-pdf`，開啟 auto-update。
- 執行 `claude plugin update tender-compliance-pdf@tender-compliance-pdf`。

更新後，請重新啟動 Claude Code。用 `git clone` 安裝的，在 clone 資料夾執行 `git pull`。

## 使用

1. 把開標規範（.docx、.doc 或 .pdf）放進一個資料夾。
2. 在該資料夾開啟 agent。
3. 輸入：`/tender-compliance-pdf:tender-compliance-pdf 依照 @開標規範.docx 找原廠文件，做一份達標文件 PDF`。也可以直接說「幫這份開標規範做達標文件」。
4. agent 讀規範並編項次。
5. 規範沒寫型號時，agent 會問使用者。請回答型號。
6. agent 下載原廠文件。
7. agent 逐項查證，寫 `spec.json`。
8. agent 產生 PDF。
9. agent 回報幾項符合、部分佐證、不符。它也回報代選的料件和非官網來源。
10. 要對外版時，告訴 agent「產生對外版」。

## 疑難排解

| 狀況 | 處理 |
|---|---|
| 回報「找不到」某個字串 | `highlight` 要和原文一字不差。用 `grep_pdf.py --page N` 印出該頁，再複製原文。 |
| 回報頁碼超出 | `page` 是 PDF 實際頁序，不是頁尾印的頁碼。 |
| 官網下載失敗 | 請 agent 改用公開鏡像。或由使用者自行下載，放進 `原廠文件/`。 |
| 回報「找不到支援中文的字型」 | Linux 執行 `sudo apt install fonts-noto-cjk`。也可以把字型檔路徑設進環境變數 `TENDER_FONT`。 |
| 中文顯示成方塊 | 設定 `TENDER_FONT`，指向含繁體中文的字型檔（.ttf 或 .ttc）。 |
| 中文訊息變成亂碼（Windows） | 腳本已固定輸出 UTF-8。亂碼來自終端機，請改用 Windows Terminal。 |
| 更新後沒有變化 | 重新啟動 Claude Code，用 `/plugin` 檢查版本。 |

## 限制

- agent 依原文判斷「符合」。腳本只確認標注的字串存在。腳本不確認字串的意思。投標前，使用者要人工核對每一項。
- 官網若擋自動下載，agent 不會偽裝或繞過。文件來源與版本只記在 `spec.json`。請使用者另外保存。
- 原廠文件的著作權屬於各原廠。本 repo 不含任何原廠文件。
- 腳本與測試在 macOS 實測。Windows 與 Linux 由 GitHub Actions 的測試驗證，沒有人工在這兩個系統上完整跑過一次。
- 沒有安裝 fontTools 時，腳本改用完整字型。這時在 Linux 的 Noto CJK 字型下，從 PDF 複製或搜尋文字，部分字元可能不是原本的字元。用 `uv run --with fonttools` 執行即可避免。
- 我只在 Claude Code 測試過。Codex、OpenCode、OpenBot、Antigravity CLI 的資訊來自它們的官方文件。第一次使用，請先用假規範試跑。OpenBot 的 agent 預設以完整權限執行，且不逐步確認。請只在可信任的資料夾使用。

## 授權

[MIT](LICENSE)。執行時使用的 [PyMuPDF](https://pymupdf.readthedocs.io/) 另採 AGPL-3.0／商業雙授權。
