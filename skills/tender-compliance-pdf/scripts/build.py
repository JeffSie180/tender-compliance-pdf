"""規範達標文件 PDF：封面對照表 + 原廠文件佐證頁（螢光標注 + 規範項次標籤）。
用法: uv run --with pymupdf python -I build.py <spec.json> <輸出.pdf> [--deny 詞1,詞2] [--allow-pii] [--external]
版本：預設為精簡版（精簡對照表、各文件封面、紅框佐證頁；對照表只有項次、規範內容、頁碼）。--external 為對外版：不附對照表與封面，只有紅框佐證頁。
隱私：產生前會檢查 title、basis、各項 text 與 note、輸出檔名是否含個資，有就中止。--deny 傳入必須不出現的詞（例如機關或廠商名稱，不要寫進檔案）。
spec.json 格式見 SKILL.md；docs[].file 相對於 spec.json 所在目錄。"""
import atexit, html, os, re, importlib.util, io, json, shutil, sys, tempfile
from pathlib import Path
import pymupdf

# python -I 不會把本資料夾加進 sys.path，所以用路徑載入
_spec = importlib.util.spec_from_file_location("pii_check", Path(__file__).with_name("pii_check.py"))
pii_check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pii_check)

FONT_CANDIDATES = [  # 依序找第一個存在的字型。要用別的字型時設環境變數 TENDER_FONT
    "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",  # macOS
    "/Library/Fonts/Arial Unicode.ttf",
    "/System/Library/Fonts/PingFang.ttc",
    "/System/Library/Fonts/Hiragino Sans GB.ttc",
    "C:/Windows/Fonts/msjh.ttc",  # Windows：微軟正黑體
    "C:/Windows/Fonts/msjh.ttf",
    "C:/Windows/Fonts/mingliu.ttc",
    "C:/Windows/Fonts/kaiu.ttf",
    "C:/Windows/Fonts/msyh.ttc",
    "C:/Windows/Fonts/simsun.ttc",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",  # Linux
    "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/google-noto-cjk/NotoSansCJK-Regular.ttc",
    "/usr/share/fonts/truetype/wqy/wqy-zenhei.ttc",
    "/usr/share/fonts/wenquanyi/wqy-zenhei/wqy-zenhei.ttc",
    "/usr/share/fonts/truetype/droid/DroidSansFallbackFull.ttf",
]


def find_font(env=None, candidates=None):
    """回傳第一個存在的 CJK 字型路徑，找不到回傳 None。"""
    import os
    env = os.environ if env is None else env
    paths = ([env["TENDER_FONT"]] if env.get("TENDER_FONT") else []) + list(candidates or FONT_CANDIDATES)
    return next((Path(p) for p in paths if Path(p).is_file()), None)


FONT = find_font()
NO_FONT_MSG = ("找不到支援中文的字型。macOS 與 Windows 通常內建。Linux 請安裝 fonts-noto-cjk（apt install fonts-noto-cjk），"
               "或把字型檔路徑設進環境變數 TENDER_FONT。")
FONT_USE = FONT  # 實際用來排版與嵌入的字型。有 fontTools 時是只含用到字元的子集，見 use_subset_font()


def pick_face(names):
    """.ttc 內有多個字面時，選繁體中文的那個（Noto CJK 的順序是 JP、KR、SC、TC、HK，第 0 個是日文字形）。"""
    return next((i for i, n in enumerate(names) if re.search(r"\bTC\b|Traditional|JhengHei|MingLiU|PMingLiU", n or "")), 0)


def needed_chars(spec):
    """PDF 會用到的所有字元：spec.json 的文字、本檔裡的介面文字、ASCII 可印字元。"""
    chars = set(json.dumps(spec, ensure_ascii=False)) | set(Path(__file__).read_text(encoding="utf-8"))
    chars |= {chr(c) for c in range(32, 127)}
    return "".join(sorted(c for c in chars if c == " " or not c.isspace()))


def subset_font(src, chars, out):
    """把字型縮成只含 chars，存到 out。需要 fontTools。"""
    from fontTools import subset
    from fontTools.ttLib import TTCollection, TTFont
    if src.suffix.lower() in (".ttc", ".otc"):
        faces = TTCollection(str(src)).fonts
        font = faces[pick_face([f["name"].getDebugName(4) for f in faces])]
    else:
        font = TTFont(str(src))
    opts = subset.Options()
    opts.layout_features = []  # 不留 GSUB 字形替換：Story 排版時它會把部分數字換成私用區字形
    opts.notdef_outline = True
    # 必須保留字形編號。Noto CJK 是 CID-keyed CFF，MuPDF 嵌入時把字形編號當 CID 用，
    # 子集化後重新編號會讓每個字都指到別的字形，漢字整個畫不出來（文字抽取仍正常，容易漏看）
    opts.retain_gids = True
    sub = subset.Subsetter(opts)
    sub.populate(text=chars)
    sub.subset(font)
    font.save(str(out))


def use_subset_font(spec):
    """把 FONT_USE 換成只含用到字元的子集字型。

    為什麼：MuPDF 用字型的反向 cmap 產生 ToUnicode，整個字型有多個 Unicode 對應同一字形時
    （例如 Noto CJK 的「度」同時對應 U+5EA6 與相容字 U+FA01），PDF 抽出的文字就是錯的字元。
    縮成只含用到字元後，每個字形只剩一個對應，抽出的文字就和原文一致。檔案也小很多。
    沒有 fontTools 或設 TENDER_NO_SUBSET=1 時，退回使用完整字型。"""
    global FONT_USE
    if os.environ.get("TENDER_NO_SUBSET"):
        return
    try:
        import fontTools  # noqa: F401
    except ImportError:
        print("提示：沒有安裝 fonttools，改用完整字型。Linux 的 Noto CJK 字型下，PDF 複製或搜尋文字時部分字元可能不同。"
              "執行時加 --with fonttools 即可避免。", file=sys.stderr)
        return
    tmp = tempfile.mkdtemp(prefix="tender-font-")
    atexit.register(shutil.rmtree, tmp, True)
    out = Path(tmp) / "cjk-subset.ttf"
    try:
        subset_font(FONT, needed_chars(spec), out)
    except Exception as e:  # noqa: BLE001  字型格式特殊時不要讓整個流程失敗
        print(f"提示：字型子集化失敗（{e!r}），改用完整字型。", file=sys.stderr)
        return
    FONT_USE = out
BAND = 46  # 每頁上方標籤列高度
RED, YELLOW = (0.85, 0, 0), (1, 0.93, 0.2)
PAGE_W = 612  # 佐證頁統一寬度（pt）
STATUS_CLASS = {"符合": "ok", "部分佐證": "pt", "不符": "ng"}
CSS = """
* {font-family: cjk; font-size: 9pt;}
h1 {font-size: 17pt; margin: 0 0 4pt 0;} h2 {font-size: 11.5pt; margin: 10pt 0 4pt 0;}
table {border-collapse: collapse; width: 100%;} td, th {border: 0.5pt solid #888; padding: 3pt; vertical-align: top;}
th {background-color: #eee;} .ok {color: #0a7a2a;} .ng {color: #c00000;} .pt {color: #b26b00;} .s {font-size: 8pt; color: #444;}
"""


def _page_lines(page):
    """把字依 PDF 內部的行分組。回傳 [(行內的字, 該行的框)]。"""
    groups = {}
    for w in page.get_text("words"):
        groups.setdefault((w[5], w[6]), []).append(w)
    lines = []
    for ws in groups.values():
        ws.sort(key=lambda w: w[7])
        rect = pymupdf.Rect(ws[0][:4])
        for w in ws:
            rect.include_rect(pymupdf.Rect(w[:4]))
        lines.append((ws, rect))
    return lines


def _next_line(lines, k):
    """同一欄中，緊接在第 k 行下方的行。雙欄排版時，左右欄的字在內容順序裡可能交錯，所以用位置判斷，不用順序。"""
    rect = lines[k][1]
    best = None
    for i, (_, r) in enumerate(lines):
        overlap = min(rect.x1, r.x1) - max(rect.x0, r.x0)
        if i != k and r.y0 >= rect.y1 - 2 and overlap > 0.5 * min(rect.width, r.width) and (best is None or r.y0 < lines[best][1].y0):
            best = i
    return best


def _match(lines, k, p, toks):
    """從第 k 行第 p 個字開始逐字比對，回傳用到的 (行, 字) 索引。行尾連字號斷字（config-/uration）視為一個字。"""
    used = []
    for ti, tok in enumerate(toks):
        while p >= len(lines[k][0]):
            k = _next_line(lines, k)
            if k is None:
                return None
            p = 0
        w = lines[k][0][p][4]
        # 片語首尾可以是字的一部分（例如 `Off—The` 裡的 `Off`），中間的字必須完全相同
        if w == tok or (ti == len(toks) - 1 and w.startswith(tok)) or (ti == 0 and w.endswith(tok)):
            used.append((k, p))
            p += 1
        elif w.endswith("-") and p + 1 == len(lines[k][0]) and (nl := _next_line(lines, k)) is not None \
                and tok in (w + lines[nl][0][0][4], w[:-1] + lines[nl][0][0][4]):
            used += [(k, p), (nl, 0)]
            k, p = nl, 1
        else:
            return None
    return used


def find(page, needle):
    """找原文位置，跨行的片語依行回傳多個框。
    - 單行片語：用 search_for，框最精確，並找出所有出現處。
    - 跨行片語：用自己的逐字比對（只接受同一欄緊接的下一行，所以不會橫跨左右欄），每行一個框。
    - 自己找不到時，search_for 只在剛好一個框時才採用。它會把左右欄相鄰的字當成同一句，
      多個框無法分辨是跨欄誤判還是真的出現多次。"""
    toks = needle.split()
    lines = _page_lines(page)
    found = []
    for k, (ws, _) in enumerate(lines):
        for p in range(len(ws)):
            if used := _match(lines, k, p, toks):
                found.append(used)
    hits = page.search_for(needle)
    if not found:
        return hits if len(hits) == 1 else []
    if all(len({lk for lk, _ in used}) == 1 for used in found):
        return hits or [pymupdf.Rect(lines[used[0][0]][0][used[0][1]][:4]) for used in found]
    out = []
    for used in found:
        rects = {}
        for lk, lp in used:
            w = lines[lk][0][lp]
            rects.setdefault(lk, pymupdf.Rect(w[:4])).include_rect(pymupdf.Rect(w[:4]))
        out += list(rects.values())
    return out


def validate(spec, src):
    """回傳所有錯誤，讓使用者一次修完。"""
    errors = []
    nos = [item["no"] for item in spec["items"]]
    if len(nos) != len(set(nos)):
        errors.append("項次重複")
    for item in spec["items"]:
        tag = f"項 {item['no']}"
        if item["status"] not in STATUS_CLASS:
            errors.append(f"{tag}: status 必須是 {'/'.join(STATUS_CLASS)}")
        elif item["status"] == "符合" and not item["refs"]:
            errors.append(f"{tag}: 標為符合但沒有佐證")
        elif item["status"] != "符合" and not item.get("note"):
            errors.append(f"{tag}: {item['status']} 必須在 note 說明原因")
        for ref in item["refs"]:
            where = f"{tag} {ref['doc']} p.{ref['page']}"
            if ref["doc"] not in src:
                errors.append(f"{where}: docs 沒有這份文件")
            elif not 1 <= ref["page"] <= src[ref["doc"]].page_count:
                errors.append(f"{where}: 超出頁數")
            elif not ref["highlight"]:
                errors.append(f"{where}: highlight 是空的")
            else:
                page = src[ref["doc"]][ref["page"] - 1]
                errors += [f"{where}: 找不到 {t!r}" for t in ref["highlight"] if not find(page, t)]
    return errors


def render_cover(spec, where):
    """精簡對照表：只有項次、規範內容、頁碼（p.本檔頁碼）。不含結果、說明、依據、原廠頁碼與引用文件清單。"""
    e = html.escape
    rows = "".join(
        f"<tr><td>{item['no']}</td><td>{e(item['text'])}</td><td>{'；'.join(f'p.{where[(r['doc'], r['page'])]}' for r in item['refs'])}</td></tr>"
        for item in spec["items"])
    body = f"""<h1>{e(spec['title'])}</h1>
<h2>規範對照表</h2>
<table><tr><th>項次</th><th>規範內容</th><th>頁碼</th></tr>{rows}</table>"""
    archive = pymupdf.Archive()
    archive.add(FONT_USE.read_bytes(), "cjkfont" + FONT_USE.suffix.lower())  # 只放這一個字型檔，不掃整個字型資料夾
    face = '@font-face {font-family: cjk; src: url("cjkfont%s");}\n' % FONT_USE.suffix.lower()
    story = pymupdf.Story(html=body, user_css=face + CSS, archive=archive)
    buf = io.BytesIO()
    writer = pymupdf.DocumentWriter(buf)
    a4, more = pymupdf.paper_rect("a4"), 1
    while more:
        device = writer.begin_page(a4)
        more, _ = story.place(a4 + (36, 36, -36, -36))
        story.draw(device)
        writer.end_page()
    writer.close()
    return pymupdf.open("pdf", buf.getvalue())


NO_LINE_START = set("，。、；：！？）」』》〉】,.;:!?)]}%")


def wrap(font, s, size, width):
    """換行：中文逐字，英數字詞不拆開，句號與右括號不放在行首。"""
    tokens = re.findall(r"[A-Za-z0-9_\-+/.@']+|\s|.", s)
    lines, cur = [], []
    for tok in tokens:
        if cur and font.text_length("".join(cur) + tok, fontsize=size) > width:
            carry = []
            if tok[0] in NO_LINE_START and len(cur) > 1:  # 標點不能開頭：前一個字一起換行
                carry = [cur.pop()]
            lines.append("".join(cur).rstrip())
            cur = carry + ([] if tok.isspace() else [tok])
        else:
            cur.append(tok)
    return lines + ["".join(cur)]


def add_evidence(out, spec, src, key, marks, texts):
    """頂端每個對應項次一個紅框（框內是規範原文），紅線連到原文的黃底標注。"""
    doc, n = key
    page = src[doc][n - 1]
    s = PAGE_W / page.rect.width  # 各文件頁面大小不一（海報、橫向），一律縮放成同寬，紅框與標注大小才一致
    w, h = PAGE_W, page.rect.height * s
    font = pymupdf.Font(fontfile=str(FONT_USE))
    k = len(marks)
    right = w - 14 - 6 * k  # 右側留給連線
    boxes = [wrap(font, f"{no}. {texts[no]}", 10, right - 14 - 10) for no, _ in marks]
    box_h = [13 * len(ls) + 8 for ls in boxes]
    band = BAND if not marks else 8 + sum(bh + 5 for bh in box_h) + 16
    new = out.new_page(width=w, height=h + band)
    new.show_pdf_page(pymupdf.Rect(0, band, w, h + band), src[doc], n - 1)

    def text(x, y, s, size, color):
        new.insert_text((x, y), s, fontsize=size, color=color, fontname="cjk", fontfile=str(FONT_USE))

    new.draw_rect(pymupdf.Rect(0, 0, w, band), color=None, fill=(1, 0.97, 0.97))
    d = spec["docs"][doc]
    if not marks:
        text(14, 19, "原廠文件封面", 13, RED)
    y = 8
    for i, ((no, needles), lines, bh) in enumerate(zip(marks, boxes, box_h)):
        box = pymupdf.Rect(14, y, right, y + bh)
        new.draw_rect(box, color=RED, fill=(1, 1, 1), width=1)
        for j, line in enumerate(lines):
            text(18, y + 13 * (j + 1) - 1, line, 10, (0, 0, 0))
        first = None
        for needle in needles:
            for hit in find(page, needle):
                hit = pymupdf.Rect(hit.x0 * s, hit.y0 * s + band, hit.x1 * s, hit.y1 * s + band)
                new.draw_rect(hit, color=RED, fill=YELLOW, width=0.6, fill_opacity=0.35)
                text(3, hit.y1 - 1, f"[{no}]", 8, RED)
                first = first or hit
        if first:  # 上方的框用較右的垂直線，連線才不會穿過下方的框
            vx, my, hy = w - 8 - 4 * i, y + bh / 2, (first.y0 + first.y1) / 2
            # 同一行在標注右側還有文字時，線停在最右側文字之後，加箭頭，避免壓到字
            blockers = [b for b in page.get_text("words") if b[1] * s + band < hy < b[3] * s + band and b[2] * s > first.x1 + 0.5]
            end = max([b[2] * s for b in blockers] + [first.x1 - 3]) + 3
            new.draw_polyline([(right, my), (vx, my), (vx, hy), (end, hy)], color=RED, width=0.8)
            if blockers:
                new.draw_polyline([(end + 5, hy - 2.5), (end, hy), (end + 5, hy + 2.5)], color=RED, width=0.8)
        y += bh + 5
    text(14, band - 5, f"{d['title']}（{d['version']}）原文件 p.{n}", 8.5, (0.2, 0.2, 0.2))
    return list(dict.fromkeys(str(no) for no, _ in marks))


def pii_errors(spec, out_path, deny):
    """檢查會寫進 PDF 對照表與檔名的文字。只回報種類與遮蔽片段。"""
    fields = {"title": spec.get("title", ""), "basis": spec.get("basis", ""), "輸出檔名": Path(out_path).name}
    for item in spec["items"]:
        fields[f"項 {item['no']} text"] = item["text"]
        fields[f"項 {item['no']} note"] = item.get("note", "")
    return [f"隱私: {name} 疑似{kind} {shown}" for name, text in fields.items()
            for kind, _, shown in pii_check.scan(text, deny)]


def main(spec_path, out_path, *flags):
    if FONT is None:
        sys.exit(NO_FONT_MSG)
    deny = flags[flags.index("--deny") + 1].split(",") if "--deny" in flags else []
    spec = json.loads(Path(spec_path).read_text(encoding="utf-8"))
    if "--allow-pii" not in flags and (errs := pii_errors(spec, out_path, deny)):
        sys.exit("\n".join(errs) + "\n已中止。請把個資改成〔已遮蔽〕或通用代稱後重跑。確認沒有個資時才可加 --allow-pii。")
    base = Path(spec_path).resolve().parent
    src = {k: pymupdf.open(base / d["file"]) for k, d in spec["docs"].items()}
    for doc in src.values():
        for page in doc:
            page.remove_rotation()  # 否則旋轉頁的螢光框會偏移
    if errors := validate(spec, src):
        sys.exit("\n".join(errors))
    use_subset_font(spec)

    external = "--external" in flags
    no_table = external
    texts = {item["no"]: item["text"] for item in spec["items"]}
    marks = {} if external else {(k, 1): [] for k in src}  # 對外版不附原廠封面
    for item in sorted(spec["items"], key=lambda i: i["no"]):
        for ref in item["refs"]:
            lst = marks.setdefault((ref["doc"], ref["page"]), [])
            for i, (no, hl) in enumerate(lst):  # 同一項在同一頁引用多次：合併 highlight，紅框只出現一次
                if no == item["no"]:
                    lst[i] = (no, hl + [h for h in ref["highlight"] if h not in hl])
                    break
            else:
                lst.append((item["no"], list(ref["highlight"])))
    # 依項次排序：一頁被多項引用時，排在最小項次的位置，只出現一次
    docs_order = list(src)
    order = sorted(marks, key=lambda k: (min((no for no, _ in marks[k]), default=0), docs_order.index(k[0]), k[1]))

    # 封面頁數會影響頁碼、頁碼又會影響封面排版，重算到穩定為止
    n_cover = 0 if no_table else 1
    where = {key: n_cover + i for i, key in enumerate(order, 1)}
    out = pymupdf.open()
    for _ in range(5 if not no_table else 0):
        where = {key: n_cover + i for i, key in enumerate(order, 1)}
        out = render_cover(spec, where)
        if out.page_count == n_cover:
            break
        n_cover = out.page_count
    else:
        if not no_table:
            sys.exit("封面頁數無法收斂")

    toc = [] if no_table else [[1, "規範對照表", 1]]
    for key in order:
        nos = add_evidence(out, spec, src, key, marks[key], texts)
        toc.append([1, f"項 {', '.join(nos)} · {spec['docs'][key[0]]['short']} p.{key[1]}" if nos else f"{spec['docs'][key[0]]['short']} 封面", where[key]])
    out.set_toc(toc)
    for i, page in enumerate(out, 1):  # 左下角總頁碼，對照表的「本檔第N頁」即指此
        page.insert_text((14, page.rect.height - 5), f"Page {i} / {out.page_count}", fontsize=9, fontname="helv", color=(0.3, 0.3, 0.3))
    shared = sum(len(v) > 1 for v in marks.values())
    out.subset_fonts()  # 不做子集化時檔案會大十幾倍
    out.save(out_path, garbage=4, deflate=True)
    print(f"OK {out_path}: {out.page_count} 頁（對照表 {n_cover} 頁，佐證頁 {len(order)} 頁，其中 {shared} 頁被多項共用）")


if __name__ == "__main__":
    for stream in (sys.stdout, sys.stderr):  # Windows 主控台預設不是 UTF-8，中文訊息會出錯
        stream.reconfigure(encoding="utf-8", errors="replace")
    main(*sys.argv[1:])
