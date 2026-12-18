"""build.py 輸出的測試：正確性（標注、頁碼、順序、版本內容）與完整性（每項、每頁、每份文件都在）。
用合成的原廠文件，不需要任何案件資料。
執行：uv run -q --with pymupdf --with fonttools python -I tests/test_build.py
需要支援中文的字型（build.py 的 find_font()）；沒有時整組略過。"""
import importlib.util, json, os, re, subprocess, sys, tempfile
from pathlib import Path
import pymupdf

SCRIPT = Path(__file__).resolve().parent.parent / "skills/tender-compliance-pdf/scripts/build.py"
_spec = importlib.util.spec_from_file_location("build_mod", SCRIPT)
build_mod = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(build_mod)
FONT = build_mod.FONT
YELLOW = (1, 0.93, 0.2)

# (文件, 頁) -> 該頁的每一行。第 2 頁的第二行刻意跨行，驗證跨行標注。
DOCS = {
    "A": ["Alpha cover page", ["Alpha page two", "Rack height is 2U for this server.", "Power supply 800W hot plug redundant."],
          ["Alpha page three", "The management controller supports remote power on,", "power off and reset of the server."]],
    "B": ["Bravo cover page", ["Bravo page two", "Cooling uses six hot plug fans."], ["Bravo page three", "Redundant supplies are hot plug."]],
}
SPEC_ITEMS = [
    {"no": 1, "text": "高度為 2U 機架式。", "status": "符合", "note": "NOTE-ONE 內部備註",
     "refs": [{"doc": "A", "page": 2, "highlight": ["Rack height is 2U"]}]},
    {"no": 2, "text": "電源 800W 並支援 Redundant。", "status": "符合", "note": "NOTE-TWO",
     "refs": [{"doc": "A", "page": 2, "highlight": ["800W hot plug redundant"]}, {"doc": "B", "page": 3, "highlight": ["Redundant supplies are hot plug."]}]},
    {"no": 3, "text": "風扇須為水冷。", "status": "不符", "note": "NOTE-THREE 風扇為空冷",
     "refs": [{"doc": "B", "page": 2, "highlight": ["six hot plug fans"]}]},
    {"no": 5, "text": "支援遠端開機、關機與重置。", "status": "符合", "note": "NOTE-FIVE",
     "refs": [{"doc": "A", "page": 3, "highlight": ["supports remote power on, power off and reset of the server."]}]},
]


def make_case(root, items=None):
    for key, pages in DOCS.items():
        doc = pymupdf.open()
        for lines in pages:  # 第 1 頁是單一字串（封面），其餘是行的清單
            page = doc.new_page()
            for n, line in enumerate([lines] if isinstance(lines, str) else lines):
                page.insert_text((50, 100 + 16 * n), line, fontsize=11)
        doc.save(root / f"{key}.pdf")
    spec = {"title": "測試機種 達標文件", "basis": "開標規範",
            "docs": {k: {"file": f"{k}.pdf", "title": f"{k} Datasheet", "short": f"{k} DS", "version": "V1", "source": "測試"} for k in DOCS},
            "items": items if items is not None else SPEC_ITEMS}
    path = root / "spec.json"
    path.write_text(json.dumps(spec, ensure_ascii=False), encoding="utf-8")
    return path


def run(root, spec_path, *flags, out="out.pdf", env=None):
    r = subprocess.run([sys.executable, "-I", str(SCRIPT), str(spec_path), str(root / out), *flags], capture_output=True, text=True, encoding="utf-8", env={**os.environ, **(env or {})})
    return r, root / out


def norm(s):
    return re.sub(r"\s+", "", s)


def evidence_pages(pdf):
    """TOC 標題「項 1, 2 · A DS p.2」→ {(簡稱, 原文頁): (本檔頁, [項次])}"""
    out = {}
    for _, title, page in pdf.get_toc():
        m = re.match(r"項 ([\d, ]+) · (.+) p\.(\d+)$", title)
        if m:
            out[(m[2], int(m[3]))] = (page, [int(n) for n in m[1].split(",")])
    return out


class Case:
    """每個測試用獨立的暫存資料夾。"""
    def __enter__(self):
        self.tmp = tempfile.TemporaryDirectory(ignore_cleanup_errors=True)  # Windows 上還開著的 PDF 會讓刪除失敗
        self.root = Path(self.tmp.name)
        return self

    def __exit__(self, *a):
        self.tmp.cleanup()


def build(root, *flags, items=None):
    r, pdf = run(root, make_case(root, items), *flags)
    assert r.returncode == 0, r.stderr + r.stdout
    return pymupdf.open("pdf", Path(pdf).read_bytes())  # 讀進記憶體，不鎖檔。Windows 上開著的檔案不能被下一次 build 覆寫或刪除


# ---------- 完整性 ----------
def test_every_cited_page_is_present_exactly_once():
    with Case() as c:
        pdf = build(c.root, "--external")
        ev = evidence_pages(pdf)
        want = {("A DS", 2), ("A DS", 3), ("B DS", 2), ("B DS", 3)}
        assert set(ev) == want
        assert len({p for p, _ in ev.values()}) == len(want)  # 沒有重複頁
        assert pdf.page_count == len(want)  # 對外版：沒有封面、沒有對照表


def test_shared_page_lists_all_its_items():
    with Case() as c:
        ev = evidence_pages(build(c.root, "--external"))
        assert ev[("A DS", 2)][1] == [1, 2]


def test_internal_has_cover_table_and_vendor_covers():
    with Case() as c:
        pdf = build(c.root)
        assert pdf.get_toc()[0][1] == "規範對照表"
        assert {t[1] for t in pdf.get_toc() if t[1].endswith("封面")} == {"A DS 封面", "B DS 封面"}  # 每份文件一張封面
        assert pdf.page_count == pdf.get_toc()[1][2] - 1 + 2 + 4  # 對照表 + 2 封面 + 4 佐證頁


def test_cover_table_lists_every_item_with_only_item_text_and_pages():
    with Case() as c:
        pdf = build(c.root)
        n_cover = pdf.get_toc()[1][2] - 1
        text = norm("".join(pdf[i].get_text() for i in range(n_cover)))
        ev = evidence_pages(pdf)
        for item in SPEC_ITEMS:
            assert norm(item["text"]) in text, f"缺項 {item['no']}: 實際文字 {text[:400]!r}"
            assert norm(item["note"]) not in text, "不應出現說明"
            for ref in item["refs"]:
                assert f"p.{ev[(f'{ref['doc']} DS', ref['page'])][0]}" in text, (item["no"], text[:300])
        assert "符合" not in text and "不符" not in text and "依據" not in text and "結果" not in text
        assert "頁碼" in text and "規範對照表" in text
        assert "原文" not in text and "本檔第" not in text and "→" not in text
        assert "引用原廠文件" not in text and "ADatasheet" not in text


def test_every_page_has_page_number():
    with Case() as c:
        for flags in ([], ["--external"]):
            pdf = build(c.root, *flags)
            for i, page in enumerate(pdf, 1):
                assert f"Page {i} / {pdf.page_count}" in page.get_text(), (flags, i)


# ---------- 正確性 ----------
def test_cover_table_page_numbers_point_to_the_right_pages():
    with Case() as c:
        pdf = build(c.root)
        ev = evidence_pages(pdf)
        n_cover = pdf.get_toc()[1][2] - 1
        lines = [norm(l) for i in range(n_cover) for l in pdf[i].get_text().split("\n")]
        for item in SPEC_ITEMS:
            want = "；".join(f"p.{ev[(f'{r['doc']} DS', r['page'])][0]}" for r in item["refs"])
            assert any(want in l for l in lines), (item["no"], want, lines[:12])


def test_evidence_page_shows_source_content_and_spec_text():
    with Case() as c:
        pdf = build(c.root, "--external")
        ev = evidence_pages(pdf)
        for item in SPEC_ITEMS:
            for ref in item["refs"]:
                page = pdf[ev[(f"{ref['doc']} DS", ref["page"])][0] - 1]
                text = norm(page.get_text())
                assert norm(f"{item['no']}. {item['text']}") in text, f"項 {item['no']} 紅框缺規範原文: 實際文字 {text[:400]!r}"
                assert norm(DOCS[ref["doc"]][ref["page"] - 1][0]) in text, "缺原廠頁面內容"


def test_highlight_covers_the_cited_phrase_including_across_lines():
    with Case() as c:
        pdf = build(c.root, "--external")
        ev = evidence_pages(pdf)
        for item in SPEC_ITEMS:
            for ref in item["refs"]:
                page = pdf[ev[(f"{ref['doc']} DS", ref["page"])][0] - 1]
                fills = [d["rect"] for d in page.get_drawings() if d.get("fill") and all(abs(a - b) < 0.01 for a, b in zip(d["fill"], YELLOW))]
                for phrase in ref["highlight"]:
                    hits = [h for h in page.search_for(phrase)] or [h for h in page.search_for(phrase.split(",")[0])]
                    assert hits, f"{phrase!r} 不在輸出頁"
                    for hit in hits:
                        assert any(f.intersects(hit) for f in fills), f"項 {item['no']} 的 {phrase!r} 沒有黃底"
        # 跨行句：第 2 行也要有黃底
        page = pdf[ev[("A DS", 3)][0] - 1]
        fills = [d["rect"] for d in page.get_drawings() if d.get("fill") and all(abs(a - b) < 0.01 for a, b in zip(d["fill"], YELLOW))]
        assert len(fills) == 2, f"跨行片語應有 2 個黃底，實際 {len(fills)}"


def test_pages_are_ordered_by_item_number():
    with Case() as c:
        pdf = build(c.root, "--external")
        firsts = [int(re.match(r"項 (\d+)", t[1])[1]) for t in pdf.get_toc()]
        assert firsts == sorted(firsts)


def test_bookmarks_point_to_their_own_pages():
    with Case() as c:
        pdf = build(c.root, "--external")
        for _, title, page in pdf.get_toc():
            no = re.match(r"項 (\d+)", title)[1]
            assert f"{no}." in norm(pdf[page - 1].get_text()), (title, norm(pdf[page - 1].get_text())[:300])


def test_external_has_no_table_no_covers_and_no_notes():
    with Case() as c:
        ext = build(c.root, "--external")
        text = "".join(p.get_text() for p in ext)
        assert not any(n in text for n in ("NOTE-ONE", "NOTE-TWO", "NOTE-THREE", "NOTE-FIVE"))
        assert "規範對照表" not in text and "Alpha cover page" not in text and "Bravo cover page" not in text
        assert ext.page_count < build(c.root).page_count


def test_same_item_cited_twice_on_one_page_has_one_box_and_both_highlights():
    items = [{"no": 1, "text": "重複引用測試規範。", "status": "符合", "note": "",
              "refs": [{"doc": "A", "page": 2, "highlight": ["Rack height is 2U"]},
                       {"doc": "A", "page": 2, "highlight": ["800W hot plug redundant"]}]}]
    with Case() as c:
        pdf = build(c.root, items=items)
        page = pdf[next(t[2] for t in pdf.get_toc() if t[1] == "項 1 · A DS p.2") - 1]
        assert norm(page.get_text()).count(norm("重複引用測試規範。")) == 1, "同一項的紅框重複"
        assert [t[1] for t in pdf.get_toc() if t[1].startswith("項")] == ["項 1 · A DS p.2"]
        for phrase in ("Rack height is 2U", "800W hot plug redundant"):
            assert any(page.get_textbox(r).strip() for r in page.search_for(phrase)), phrase


def test_all_pages_same_width_even_when_source_pages_differ_in_size():
    with Case() as c:
        spec = make_case(c.root)
        doc = pymupdf.open()  # A.pdf 改成 2 倍大的海報頁，字也放大 2 倍
        for lines in DOCS["A"]:
            page = doc.new_page(width=1224, height=1584)
            for n, line in enumerate([lines] if isinstance(lines, str) else lines):
                page.insert_text((100, 200 + 32 * n), line, fontsize=22)
        doc.save(c.root / "A.pdf")
        r, pdf_path = run(c.root, spec)
        assert r.returncode == 0, r.stderr + r.stdout
        pdf = pymupdf.open(pdf_path)
        assert {round(p.rect.width) for p in list(pdf)[1:]} == {612}  # 第 1 頁是對照表（A4）
        ev = evidence_pages(pdf)
        page_no, _ = ev[("A DS", 2)]
        page = pdf[page_no - 1]
        fills = [d["rect"] for d in page.get_drawings() if d.get("fill") and all(abs(a - b) < 0.01 for a, b in zip(d["fill"], YELLOW))]
        assert fills, "黃底標注不見了"
        words = page.get_text("words")
        for f in fills:  # 標注框要落在被標注的文字上
            assert any(abs(w[0] - f.x0) < 3 and abs(w[1] - f.y0) < 6 for w in words), f


def test_red_box_wrap_keeps_english_words_whole_and_punctuation_off_line_start():
    mod = build_mod
    font = pymupdf.Font(fontfile=str(mod.FONT))
    text = "能以Email 回報原廠與管理人員，且提供GUI/Web based 圖形介面，並保留資料。"
    for width in range(60, 200, 7):  # 各種寬度都不能拆字或讓標點開頭
        lines = mod.wrap(font, text, 10, width)
        assert "".join(lines).replace(" ", "") == text.replace(" ", ""), (width, lines)
        for word in ("Email", "GUI/Web", "based"):
            assert not any(word in l for l in lines) or all(w in "".join(lines) for w in [word]), (width, lines)
            joined = "\n".join(lines)
            assert word in joined, (width, lines)  # 字沒有被換行拆開
        assert not any(l and l[0] in "，。、；：" for l in lines), (width, lines)


def test_source_documents_are_not_modified():
    with Case() as c:
        make_case(c.root)
        before = {k: (c.root / f"{k}.pdf").read_bytes() for k in DOCS}
        run(c.root, c.root / "spec.json")
        assert before == {k: (c.root / f"{k}.pdf").read_bytes() for k in DOCS}


# ---------- 錯誤與隱私 ----------
def fails(root, items, *flags, expect):
    (root / "out.pdf").unlink(missing_ok=True)
    r, _ = run(root, make_case(root, items), *flags)
    assert r.returncode != 0 and expect in r.stderr + r.stdout, (r.returncode, r.stderr, r.stdout)
    assert not (root / "out.pdf").exists()  # 失敗時不留下半成品


def test_rejects_bad_specs_and_leaves_no_output():
    ok = lambda **kw: {**SPEC_ITEMS[0], **kw}
    with Case() as c:
        fails(c.root, [ok(refs=[])], expect="沒有佐證")
        fails(c.root, [ok(refs=[{"doc": "A", "page": 2, "highlight": ["not in the page"]}])], expect="找不到")
        fails(c.root, [ok(refs=[{"doc": "A", "page": 99, "highlight": ["x"]}])], expect="超出頁數")
        fails(c.root, [ok(refs=[{"doc": "Z", "page": 1, "highlight": ["x"]}])], expect="沒有這份文件")
        fails(c.root, [ok(), ok()], expect="項次重複")
        fails(c.root, [ok(status="不符", note="")], expect="note")
        fails(c.root, [ok(status="亂寫")], expect="status")


def test_pii_blocks_build_and_allow_pii_overrides():
    with Case() as c:
        leaky = [{**SPEC_ITEMS[0], "note": "承辦人：王小明 電話 0912-345-678"}]
        fails(c.root, leaky, expect="隱私")
        r, _ = run(c.root, make_case(c.root, leaky), "--allow-pii")
        assert r.returncode == 0
        fails(c.root, [{**SPEC_ITEMS[0], "note": "某某機關專案"}], "--deny", "某某機關", expect="自訂禁用詞")


def test_pii_in_output_filename_is_blocked():
    with Case() as c:
        r, _ = run(c.root, make_case(c.root), out="王小明_0912345678.pdf")
        assert r.returncode != 0 and "隱私" in r.stderr + r.stdout


def has_fonttools():
    try:
        import fontTools  # noqa: F401
        return True
    except ImportError:
        return False


def all_text(pdf):
    return norm("".join(p.get_text() for p in pdf))


def test_extracted_text_equals_source_text_exactly():
    """PDF 抽出的文字要和 spec 的原文完全相同，不可出現相容字或私用區字元（Linux 的 Noto CJK 曾發生）。
    這個保證靠 fontTools 把字型縮成只含用到的字元，所以沒有 fontTools 時略過。"""
    if not has_fonttools():
        return
    with Case() as c:
        pdf = build(c.root)
        text = all_text(pdf)
        for item in SPEC_ITEMS:
            assert norm(item["text"]) in text, f"項 {item['no']} 抽出的文字與原文不同"
        odd = sorted({f"U+{ord(ch):04X}" for ch in text if 0xE000 <= ord(ch) <= 0xF8FF or 0xF900 <= ord(ch) <= 0xFAFF or 0x2F00 <= ord(ch) <= 0x2FDF})
        assert not odd, f"出現相容字或私用區字元 {odd}"


def test_subset_font_renders_like_full_font():
    """子集字型不能少字：兩種字型的畫面墨水量要接近。"""
    if not has_fonttools():
        return
    with Case() as c:
        sub = build(c.root)
        r, pdf = run(c.root, make_case(c.root), out="full.pdf", env={"TENDER_NO_SUBSET": "1"})
        assert r.returncode == 0, r.stderr
        full = pymupdf.open("pdf", Path(pdf).read_bytes())
        assert sub.page_count == full.page_count
        for i in range(sub.page_count):
            ink = [sum(1 for v in d[i].get_pixmap(dpi=50, colorspace=pymupdf.csGRAY).samples if v < 200) for d in (sub, full)]
            assert ink[0] > 0 and abs(ink[0] - ink[1]) <= 0.05 * ink[1], (i + 1, ink)


def test_build_still_works_without_subsetting():
    with Case() as c:
        r, pdf = run(c.root, make_case(c.root), env={"TENDER_NO_SUBSET": "1"})
        assert r.returncode == 0, r.stderr
        assert "規範對照表" in pymupdf.open("pdf", Path(pdf).read_bytes())[0].get_text()


def test_subset_keeps_only_needed_characters_and_picks_traditional_face():
    spec = {"title": "標題ABC", "items": [{"text": "高度為 2U"}]}
    chars = build_mod.needed_chars(spec)
    assert all(ch in chars for ch in "標題高度為2U ABC") and "龜" not in chars
    assert build_mod.pick_face(["Noto Sans CJK JP", "Noto Sans CJK KR", "Noto Sans CJK SC", "Noto Sans CJK TC", "Noto Sans CJK HK"]) == 3
    assert build_mod.pick_face(["Microsoft JhengHei", "Microsoft JhengHei UI"]) == 0
    assert build_mod.pick_face([None, "Arial"]) == 0


def test_find_font_order_and_override():
    with tempfile.TemporaryDirectory() as tmp:
        a, b = Path(tmp) / "a.ttf", Path(tmp) / "b.ttf"
        a.write_bytes(b"x")
        b.write_bytes(b"x")
        assert build_mod.find_font({}, [str(Path(tmp) / "none.ttf"), str(a), str(b)]) == a  # 依序取第一個存在的
        assert build_mod.find_font({"TENDER_FONT": str(b)}, [str(a)]) == b  # 環境變數優先
        assert build_mod.find_font({"TENDER_FONT": str(Path(tmp) / "none.ttf")}, [str(a)]) == a  # 指定的不存在就退回清單
        assert build_mod.find_font({}, [str(Path(tmp) / "none.ttf")]) is None


def test_font_names_with_spaces_and_collections_work():
    """字型檔名含空格（如 Arial Unicode.ttf）或是 .ttc 時，對照表仍能顯示中文。"""
    assert FONT is not None
    with Case() as c:
        r, pdf = run(c.root, make_case(c.root))
        assert r.returncode == 0, r.stderr
        assert "規範對照表" in pymupdf.open(pdf)[0].get_text()


if __name__ == "__main__":
    if FONT is None:
        print("SKIP 找不到字型")
        sys.exit(0)
    failed = 0
    for name, fn in [(k, v) for k, v in globals().items() if k.startswith("test_")]:
        try:
            fn()
            print("PASS", name)
        except Exception as e:  # noqa: BLE001
            failed += 1
            print("FAIL", name, "-", str(e)[-600:])
    sys.exit(1 if failed else 0)
