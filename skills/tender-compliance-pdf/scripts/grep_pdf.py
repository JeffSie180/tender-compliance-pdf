"""在 PDF 中找關鍵字並列出頁碼（PDF 實際頁序，從 1 起算，與 build.py 的 page 相同）。
用法: uv run --with pymupdf python -I grep_pdf.py <pdf> <關鍵字>...   印出整頁: grep_pdf.py <pdf> --page N"""
import sys
import pymupdf

for stream in (sys.stdout, sys.stderr):  # Windows 主控台預設不是 UTF-8
    stream.reconfigure(encoding="utf-8", errors="replace")

doc, args = pymupdf.open(sys.argv[1]), sys.argv[2:]
if args[:1] == ["--page"]:
    print(doc[int(args[1]) - 1].get_text())
    sys.exit()
print(f"{doc.page_count} 頁")
for key in args:
    hits = [(n, line.strip()) for n, page in enumerate(doc, 1)
            for line in page.get_text().splitlines() if key.lower() in line.lower()]
    print(f"== {key}: {len(hits)} 筆" + ("（只列前 15 筆）" if len(hits) > 15 else ""))
    for n, line in hits[:15]:
        print(f"  p.{n}  {line[:140]}")
