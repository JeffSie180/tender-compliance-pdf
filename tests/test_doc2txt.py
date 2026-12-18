"""doc2txt.py 的測試。不需要字型，Windows、macOS、Linux 都能跑。
執行：uv run -q --with pymupdf python -I tests/test_doc2txt.py
涵蓋：.docx 段落與表格、.txt、.pdf、拒絕含 DTD 的 .docx、不支援的副檔名、命令列在 UTF-8 下輸出中文。"""
import importlib.util, subprocess, sys, tempfile, zipfile
from pathlib import Path
import pymupdf

SCRIPT = Path(__file__).resolve().parent.parent / "skills/tender-compliance-pdf/scripts/doc2txt.py"
_spec = importlib.util.spec_from_file_location("doc2txt", SCRIPT)
doc2txt = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(doc2txt)

NS = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'


def make_docx(path, body_xml, prefix=""):
    xml = f'<?xml version="1.0" encoding="UTF-8"?>{prefix}<w:document {NS}><w:body>{body_xml}</w:body></w:document>'
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("word/document.xml", xml)


def p(text):
    return f"<w:p><w:r><w:t>{text}</w:t></w:r></w:p>"


def test_docx_paragraphs_and_table():
    with tempfile.TemporaryDirectory() as tmp:
        f = Path(tmp) / "a.docx"
        table = f"<w:tbl><w:tr><w:tc>{p('1')}</w:tc><w:tc>{p('高度為 2U')}</w:tc></w:tr></w:tbl>"
        make_docx(f, p("伺服器規範") + table + "<w:p><w:r><w:t>甲</w:t><w:tab/><w:t>乙</w:t></w:r></w:p>")
        lines = doc2txt.read_any(f).splitlines()
        assert lines == ["伺服器規範", "1\t高度為 2U", "甲\t乙"], lines


def test_docx_with_dtd_is_rejected():
    with tempfile.TemporaryDirectory() as tmp:
        f = Path(tmp) / "evil.docx"
        make_docx(f, p("x"), prefix='<!DOCTYPE d [<!ENTITY a "aaaa">]>')
        r = subprocess.run([sys.executable, "-I", str(SCRIPT), str(f)], capture_output=True)
        assert r.returncode != 0 and "拒絕" in r.stderr.decode("utf-8")


def test_txt_and_pdf():
    with tempfile.TemporaryDirectory() as tmp:
        t = Path(tmp) / "a.txt"
        t.write_text("第一項\n第二項", encoding="utf-8")
        assert doc2txt.read_any(t) == "第一項\n第二項"
        pdf = Path(tmp) / "a.pdf"
        d = pymupdf.open()
        d.new_page().insert_text((50, 50), "Hello page one")
        d.save(pdf)
        out = doc2txt.read_any(pdf)
        assert "第 1 頁" in out and "Hello page one" in out


def test_unsupported_extension_exits():
    with tempfile.TemporaryDirectory() as tmp:
        f = Path(tmp) / "a.xyz"
        f.write_text("x")
        r = subprocess.run([sys.executable, "-I", str(SCRIPT), str(f)], capture_output=True)
        assert r.returncode != 0 and "不支援" in r.stderr.decode("utf-8")


def test_command_line_prints_utf8():
    """子行程的標準輸出一律是 UTF-8，不受系統編碼影響（Windows 預設是 cp950）。"""
    with tempfile.TemporaryDirectory() as tmp:
        f = Path(tmp) / "a.docx"
        make_docx(f, p("伺服器須提供 2 個以上網路埠。"))
        r = subprocess.run([sys.executable, "-I", str(SCRIPT), str(f)], capture_output=True)
        assert r.returncode == 0, r.stderr
        assert "伺服器須提供 2 個以上網路埠。" in r.stdout.decode("utf-8")


if __name__ == "__main__":
    failed = 0
    for name, fn in [(k, v) for k, v in globals().items() if k.startswith("test_")]:
        try:
            fn()
            print("PASS", name)
        except Exception as e:  # noqa: BLE001
            failed += 1
            print("FAIL", name, repr(e))
    print(f"{failed} FAIL" if failed else "ALL PASS")
    sys.exit(1 if failed else 0)
