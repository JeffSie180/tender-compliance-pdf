---
name: tender-compliance-pdf
description: 依開標規範（.docx、.doc、.pdf）逐項尋找並下載原廠文件，在原文標注符合哪一項規範，產生含對照表的達標文件 PDF。適用於「達標」「規格佐證」「規範對照」「投標附原廠型錄」，品牌不限（HPE、NetApp、Dell、Cisco 等）。Use when the user asks to find vendor documents (datasheet, QuickSpecs, user guide) that prove a server, storage, switch or other product meets a tender spec, even if they do not say PDF. Not for drafting a new tender spec. Removes personal data (去識別化) from outputs and never sends it to external services.
---

# 開標規範達標文件

產出：`<案名>_達標文件.pdf`（對照表加佐證頁），以及 `原廠文件/`（原檔加 `spec.json`）。每張佐證頁頂端有規範原文紅框，頁內有黃底標注。

`${CLAUDE_SKILL_DIR}` 是這個 SKILL.md 所在的資料夾。只有 Claude Code 會自動替換它。其他 agent 請自行代入這個路徑。

投標審查方會使用這份 PDF。錯標「符合」比標「不符」嚴重得多。每個結論都要有原文支持。沒有原文支持時，照實標示。

## ⚠️ 隱私與去識別化（最優先，高於其他所有步驟）

**開標規範常含個人資料與機密。這個 skill 的第一原則：個資不離開本機，也不進入輸出。**

個資包含：

- 人員資料：承辦人與聯絡人姓名、電話、傳真、email、地址。
- 證號：身分證／居留證號、統一編號、銀行帳號。
- 案件資料：機關名稱、廠商名稱、案名、案號、預算金額。

1. **不外送。** WebSearch、WebFetch、下載網址、任何查詢字串，只能放廠牌、產品型號、技術名詞、文件編號。禁止放機關名、案名、案號、人名、預算，也不要貼規範原文整段。
2. **不寫入。** `spec.json`、PDF、輸出檔名、`原廠文件/`、commit、對外回報，都不得含個資。要保留位置時改寫成「〔已遮蔽〕」或通用代稱（「機關」「廠商」）。
   - 案名用通用名稱，例如「DL380 Gen12 伺服器」。
   - `basis` 寫「開標規範」，不要寫原檔名，因為檔名可能含機關名或案號。
3. **規範原檔不複製。** 不放進輸出資料夾，不放進 repo。
4. **產生前檢查。** `build.py` 會自動檢查 `title`、`basis`、各項 `text` 與 `note`、輸出檔名，發現疑似個資就中止。用 `--deny` 傳入機關名、廠商名等不得出現的詞。這些詞只寫在指令裡，不寫進任何檔案。
5. **自己再讀一次。** 檢查只是規則比對，會漏抓沒有標籤的姓名和機關名稱。交付前請逐項重讀 `title`、`text`、`note`。
6. **回報時也遵守。** 對話回報不重述個資，只用項次和通用代稱。
7. **例外只有一個。** 第 1 節「規範文字照抄」的唯一例外，就是遮蔽個資。使用者明確要求保留個資時，先確認用途，並提醒他 PDF 會交給審查方。確認沒有個資時才可加 `--allow-pii`。

## 1. 讀規範

讀規範：`uv run -q --with pymupdf python -I ${CLAUDE_SKILL_DIR}/scripts/doc2txt.py <檔案>`。支援 .docx、.pdf、.txt、.md，在 macOS、Windows、Linux 都能用。.doc 需要 macOS 的 textutil 或 LibreOffice。兩者都沒有時，請使用者用 Word 另存成 .docx。

- 每條可驗收的要求編一個項次。「儲存設備」這類標題不編。自動編號在轉文字時會消失，原文若有編號就沿用。
- 規範文字照抄，不改寫。唯一例外：遮蔽個資（見上方隱私規則）。
- 讀完先在對話中列出規範內的個資種類與位置（不要寫進檔案），之後所有輸出都要遮蔽。可用 `${CLAUDE_SKILL_DIR}/scripts/pii_check.py <規範檔>` 輔助找出疑似個資。
- 一項常含好幾個條件（「支援 SNMPv3 與 Syslog，且可同時 8 人登入」是三個），逐一拆開查證。
- 同資料夾若有過去的達標文件，先看它的寫法。

規範沒寫清楚產品型號時，先問使用者。

## 2. 找並下載原廠文件

先抓產品主規格（QuickSpecs／datasheet）。多數項目靠它證明。其他項目再補 user guide、控制卡手冊、服務說明。文件以涵蓋該世代的最新版為準。

- 先試原廠官網。
- 官網若擋自動存取，不要偽裝 header，也不要用其他方式繞過。
- 改找公開鏡像（經銷商、OEM）上的原廠原版 PDF，或請使用者自行下載。
- 經銷商自己寫的商品頁不是原廠文件，不能當佐證。
- 存到 `原廠文件/`。下載後用 `grep_pdf.py <pdf> --page 1` 確認讀得出文字，確定它是 PDF，再看首頁與頁尾，記下文件編號、版本、日期和取得來源。搜尋結果的摘要不能代替讀原文。

## 3. 逐項查證

```bash
uv run -q --with pymupdf python -I ${CLAUDE_SKILL_DIR}/scripts/grep_pdf.py <pdf> "關鍵字1" "關鍵字2"
uv run -q --with pymupdf python -I ${CLAUDE_SKILL_DIR}/scripts/grep_pdf.py <pdf> --page 11
```

找到關鍵字後，讀整頁上下文。關鍵字可能出現在相反的敘述裡。例：「Telnet console」列在 *Features removed in this release* 底下。

| 狀態 | 何時用 |
|---|---|
| 符合 | 每個條件都有適用本產品的原文 |
| 部分佐證 | 文件只證明一部分，或需要實物照片、原廠聲明等補件 |
| 不符 | 任一條件與原廠文件牴觸 |

判斷時留意：
- 選配件（CPU、控制卡、網卡）必須出現在**這台機器**的主規格裡，而且同一套配置要能同時滿足所有項目。選了哪個料件寫進 `note`。
- 「支援」與「本案須提供」不同。「本案須提供」要能對應到實際配置。
- 舊版或舊世代文件不能單獨證明新世代產品的功能。只有這種證據時，標「部分佐證」。在 `note` 寫明文件年份。
- 不符的項目也要引用牴觸的那一頁，並在 `note` 建議怎麼改規範。不要自行改寫規範或放寬解釋。

## 4. 寫 `原廠文件/spec.json`

```json
{
  "title": "Example Corp RackServer X200 開標規範達標文件",
  "basis": "開標規範",
  "docs": {
    "DS": {
      "file": "X200_Datasheet.pdf",
      "title": "Example Corp RackServer X200 Datasheet",
      "short": "X200 Datasheet",
      "version": "EX-0001, V3 (2030-01-15)",
      "source": "example.com（原廠官網）"
    }
  },
  "items": [
    {
      "no": 1,
      "text": "伺服器須提供2個(含)以上25Gb乙太網路埠。",
      "status": "符合",
      "note": "配置 EX-NIC25 雙埠網卡",
      "refs": [{"doc": "DS", "page": 1, "highlight": ["EX-NIC25 25Gb 2-port Ethernet Adapter"]}]
    }
  ]
}
```

- `page` 是 PDF 實際頁序（`grep_pdf.py` 印的頁碼），可能與頁尾印的頁碼不同。
- `highlight` 照抄原文，挑能單獨看懂的完整片語。片語可以跨行，整句照抄即可，不必拆成多段。腳本標注該頁每個相同字串。太短的字會標到不相干的地方。

## 5. 產生並檢查

```bash
uv run -q --with pymupdf --with fonttools python -I ${CLAUDE_SKILL_DIR}/scripts/build.py 原廠文件/spec.json "<通用案名>_達標文件.pdf" --deny "機關名,廠商名"
```

只有兩種版本。預設是精簡版：對照表（項次、規範內容、頁碼）、各文件封面、紅框佐證頁。加 `--external` 是對外版：只有紅框佐證頁。結果、說明、文件版本不會印進 PDF，只存在 `spec.json`，要在回報中告訴使用者。使用者沒指定時，兩種都產生。

佐證頁依項次排序，每頁頂端是規範原文紅框。多項引用同一頁時，該頁只出現一次。腳本結尾會印出佐證頁數與共用頁數。佐證頁要精簡。每項選最能證明的 1 至 2 頁，不要為了補強重複引用。

腳本會一次列出所有錯誤（字串找不到、頁碼超出、標符合卻沒佐證等）。修正 `spec.json`，不要為了通過而刪掉佐證。

接著把每一頁轉成圖片，實際看過。檢查：

- 標注的位置對不對。
- 紅框內的規範原文是否完整。
- 那段原文是否真的證明該項。
- 紅線有沒有連到正確的標注。
- 對照表有沒有漏掉規範條目。

腳本只能確認字串存在，無法確認它的意思。

## 6. 回報

先講幾項符合、部分佐證、不符，再列：
- 部分佐證與不符的項目：原因、需要補什麼或建議怎麼改
- 你代選的料件
- 非官網取得的文件

## 維護本 skill

這個 skill 以 plugin 發佈，repo 是 `JeffSie180/tender-compliance-pdf`。plugin 的安裝目錄只是快取，不要在那裡修改。

使用者要求修改時，到維護者的 repo 工作目錄操作：

1. 先 `git pull --ff-only`。
2. 修改後確認腳本可執行，並用 `uv run -q --with pymupdf --with fonttools python -I` 執行 `tests/test_find.py`、`tests/test_doc2txt.py`、`tests/test_build.py`，全部通過才繼續。
3. 遞增 `.claude-plugin/plugin.json` 的 `version`，並在 `CHANGELOG.md` 新增一節。不遞增 `version`，使用者不會收到更新。
4. commit 並 `git push`。

只提交 skill 本身，不要放入案件規範、原廠 PDF 或客戶資料。push 失敗時告訴使用者，不要 force push。
