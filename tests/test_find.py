"""build.find() 的測試。執行：uv run -q --with pymupdf python -I tests/test_find.py
涵蓋：單行、跨行、雙欄排版、行尾連字號斷字、找不到。"""
import importlib.util, sys
from pathlib import Path
import pymupdf

SCRIPT = Path(__file__).resolve().parent.parent / "skills/tender-compliance-pdf/scripts/build.py"
spec = importlib.util.spec_from_file_location("build", SCRIPT)
build = importlib.util.module_from_spec(spec)
spec.loader.exec_module(build)
find = build.find


def make_page(*columns):
    """每個 column 是 (x, [行...])；各欄依序寫入，模擬 PDF 逐欄輸出的內容順序。"""
    doc = pymupdf.open()
    page = doc.new_page()
    for x, lines in columns:
        for n, line in enumerate(lines):
            page.insert_text((x, 100 + 16 * n), line, fontsize=11)
    return page


def test_single_line():
    page = make_page((50, ["The server supports hot-plug fans."]))
    assert len(find(page, "supports hot-plug fans.")) == 99  # 故意失敗


def test_multi_line():
    page = make_page((50, ["A 3-year subscription is added", "by default when ordering a server."]))
    hits = find(page, "subscription is added by default when ordering")
    assert len(hits) == 2 and hits[0].y0 < hits[1].y0


def test_two_columns_stay_in_own_column():
    left = (50, ["Left column starts here and", "continues on the next line."])
    right = (320, ["Right column has other", "words on the same lines."])
    page = make_page(left, right)
    hits = find(page, "starts here and continues on the next line.")
    assert len(hits) == 2 and all(h.x1 < 300 for h in hits)
    hits = find(page, "Right column has other words on the same lines.")
    assert len(hits) == 2 and all(h.x0 > 300 for h in hits)


def test_two_columns_written_line_by_line():
    """內容順序是左右欄交錯（左1、右1、左2、右2）時，仍要能找到單欄內的跨行片語。"""
    doc = pymupdf.open()
    page = doc.new_page()
    left = ["Left column starts here and", "continues on the next line."]
    right = ["Right column has other", "words on the same lines."]
    for n in range(2):
        page.insert_text((50, 100 + 16 * n), left[n], fontsize=11)
        page.insert_text((320, 100 + 16 * n), right[n], fontsize=11)
    hits = find(page, "starts here and continues on the next line.")
    assert len(hits) == 2 and all(h.x1 < 300 for h in hits)


def test_phrase_across_columns_not_found():
    page = make_page((50, ["Left column ends with the"]), (320, ["unrelated right column"]))
    assert find(page, "ends with the unrelated right column") == []


def test_hyphenation_removed():
    page = make_page((50, ["Select the new config-", "uration option from the list."]))
    hits = find(page, "the new configuration option from")
    assert len(hits) == 2


def test_hyphen_kept_in_compound():
    page = make_page((50, ["Supports Self-", "Encrypting drives for data at rest."]))
    assert len(find(page, "Supports Self-Encrypting drives")) == 2


def test_phrase_end_inside_word():
    """片語結尾是字的一部分（`Off—The` 裡的 `Off`）時，兩處都要找到。"""
    page = make_page((50, ["Force Power Off—The same as pressing.", "Force Power Off—The server is powered off."]))
    assert len(find(page, "Force Power Off")) == 2


def test_not_found():
    page = make_page((50, ["Nothing to see here."]))
    assert find(page, "absent phrase") == []


if __name__ == "__main__":
    tests = [(k, v) for k, v in globals().items() if k.startswith("test_")]
    failed = 0
    for name, fn in tests:
        try:
            fn()
            print("PASS", name)
        except AssertionError:
            failed += 1
            print("FAIL", name)
    sys.exit(1 if failed else 0)
