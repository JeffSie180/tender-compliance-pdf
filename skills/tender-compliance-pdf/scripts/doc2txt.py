"""把開標規範轉成純文字，在 macOS、Windows、Linux 都能用，不需要 textutil。
用法: uv run -q --with pymupdf python -I doc2txt.py <檔案>
支援 .docx、.pdf、.txt、.md。.doc 需要 macOS 的 textutil 或 LibreOffice（soffice）。
.docx 的自動編號不會輸出，原文若有編號請沿用。表格的每一列以 Tab 分隔儲存格。"""
import shutil, subprocess, sys, tempfile, zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"


def para_text(p):
    out = []
    for el in p.iter():
        if el.tag == W + "t":
            out.append(el.text or "")
        elif el.tag == W + "tab":
            out.append("\t")
        elif el.tag in (W + "br", W + "cr"):
            out.append("\n")
    return "".join(out)


def docx_text(path):
    with zipfile.ZipFile(path) as z:
        data = z.read("word/document.xml")
    if b"<!DOCTYPE" in data or b"<!ENTITY" in data:  # 正常的 Word 檔沒有 DTD。擋掉實體展開攻擊，不必另裝 defusedxml
        sys.exit("拒絕讀取：document.xml 含 DTD 或實體宣告，可能是惡意檔案。")
    root = ET.fromstring(data)
    lines = []
    for el in root.find(W + "body"):
        if el.tag == W + "p":
            lines.append(para_text(el))
        elif el.tag == W + "tbl":
            for tr in el.iter(W + "tr"):
                cells = ["\n".join(para_text(p) for p in tc.iter(W + "p")) for tc in tr.findall(W + "tc")]
                lines.append("\t".join(cells))
    return "\n".join(lines)


def doc_text(path):
    """舊版 .doc：先試 macOS 的 textutil，再試 LibreOffice。都沒有就回報怎麼辦。"""
    if shutil.which("textutil"):
        return subprocess.run(["textutil", "-convert", "txt", "-stdout", str(path)], capture_output=True, text=True, check=True).stdout
    office = shutil.which("soffice") or shutil.which("libreoffice")
    if office:
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run([office, "--headless", "--convert-to", "docx", "--outdir", tmp, str(path)], capture_output=True, check=True)
            return docx_text(Path(tmp) / (Path(path).stem + ".docx"))
    sys.exit("無法讀取 .doc：這台電腦沒有 textutil 或 LibreOffice。請用 Word 另存成 .docx 或 .pdf 後重跑。")


def pdf_text(path):
    import pymupdf
    return "\n".join(f"--- 第 {n} 頁 ---\n{p.get_text()}" for n, p in enumerate(pymupdf.open(path), 1))


def read_any(path):
    ext = Path(path).suffix.lower()
    if ext == ".docx":
        return docx_text(path)
    if ext == ".doc":
        return doc_text(path)
    if ext == ".pdf":
        return pdf_text(path)
    if ext in (".txt", ".md"):
        return Path(path).read_text(encoding="utf-8", errors="replace")
    sys.exit(f"不支援的檔案類型：{ext}。支援 .docx、.doc、.pdf、.txt、.md。")


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):  # Windows 主控台預設不是 UTF-8
        stream.reconfigure(encoding="utf-8", errors="replace")
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    print(read_any(sys.argv[1]))
