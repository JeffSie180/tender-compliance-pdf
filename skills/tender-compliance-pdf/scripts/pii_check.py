"""個資檢查：找出文字中疑似個人資料的片段。只用規則比對，會漏抓（例如沒有標籤的姓名、機關名稱）。
用法: uv run --with pymupdf python -I pii_check.py <檔案>... [--deny 詞1,詞2]
檔案可為 .pdf、.json 或純文字。有任何發現就以 exit 1 結束。輸出只顯示遮蔽後的片段，不重現完整個資。
build.py 也會載入本檔，檢查 spec.json 與輸出檔名。"""
import re, sys
from pathlib import Path

CJK = r"[一-鿿]"
PATTERNS = {
    "email": re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"),
    "手機": re.compile(r"(?<!\d)09\d{2}[-\s]?\d{3}[-\s]?\d{3}(?!\d)"),
    "市話": re.compile(r"(?<!\d)(?:\(0\d{1,2}\)|0\d{1,2}[-\s])\s?\d{3,4}[-\s]?\d{3,4}(?:\s?(?:#|分機)\s?\d+)?(?!\d)"),
    "身分證／居留證號": re.compile(r"(?<![A-Za-z0-9])[A-Z][12ABCD]\d{8}(?![A-Za-z0-9])"),
    "統一編號": re.compile(r"(?:統一編號|統編)\s*[:：]?\s*\d{8}"),
    "地址": re.compile(rf"{CJK}{{2,3}}[縣市](?:{CJK}{{1,4}}[區鄉鎮市])?{CJK}{{0,8}}[路街段巷弄]\s?\d*(?:號|之)?"),
    "帶標籤的姓名／聯絡資料": re.compile(
        r"(?:聯絡人|承辦人|承辦|窗口|負責人|代表人|姓名|收件人|傳真|聯絡電話|電話|信箱|E-?mail)\s*[:：]\s*\S+", re.I),
    "銀行帳號": re.compile(r"(?:帳號|帳戶)\s*[:：]?\s*\d[\d-]{8,}"),
}


def mask(s):
    s = s.strip()
    return s[:2] + "＊" * min(max(len(s) - 2, 1), 6)


def scan(text, deny=()):
    """回傳 [(種類, 行號, 遮蔽後片段)]。"""
    found = []
    for n, line in enumerate(text.splitlines(), 1):
        for kind, rx in PATTERNS.items():
            found += [(kind, n, mask(m.group())) for m in rx.finditer(line)]
        found += [("自訂禁用詞", n, mask(w)) for w in deny if w and w in line]
    return found


def read_text(path):
    if Path(path).suffix.lower() == ".pdf":
        import pymupdf
        return "\n".join(p.get_text() for p in pymupdf.open(path))
    return Path(path).read_text(encoding="utf-8", errors="ignore")


def main(argv):
    deny = []
    if "--deny" in argv:
        i = argv.index("--deny")
        deny = argv[i + 1].split(",")
        argv = argv[:i] + argv[i + 2:]
    bad = 0
    for path in argv:
        for kind, n, shown in scan(read_text(path), deny):
            bad += 1
            print(f"{path}:{n}: 疑似{kind} {shown}")
    print(f"共 {bad} 處疑似個資。此檢查會漏抓，仍需人工逐項確認。" if bad else
          "沒有發現符合規則的個資。此檢查會漏抓（例如沒有標籤的姓名、機關名稱），仍需人工確認。")
    return 1 if bad else 0


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):  # Windows 主控台預設不是 UTF-8
        stream.reconfigure(encoding="utf-8", errors="replace")
    sys.exit(main(sys.argv[1:]))
