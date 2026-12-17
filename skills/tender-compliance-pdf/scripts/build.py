"""規範達標佐證 PDF：封面對照表 + 原廠文件引用頁（螢光標注 + 規範項次標籤）。
用法: uv run --with pymupdf python -I build.py <spec.json> <輸出.pdf> [--deny 詞1,詞2] [--allow-pii]
隱私：產生前會檢查 title、basis、各項 text 與 note、輸出檔名是否含個資，有就中止。--deny 傳入必須不出現的詞（例如機關或廠商名稱，不要寫進檔案）。
spec.json 格式見 SKILL.md；docs[].file 相對於 spec.json 所在目錄。"""
import html, importlib.util, io, json, sys
from pathlib import Path
import pymupdf

# python -I 不會把本資料夾加進 sys.path，所以用路徑載入
_spec = importlib.util.spec_from_file_location("pii_check", Path(__file__).with_name("pii_check.py"))
pii_check = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(pii_check)

# shortcut: 只支援 macOS 內建字型，要在其他系統執行時再改路徑
FONT = Path("/System/Library/Fonts/Supplemental/Arial Unicode.ttf")
BAND = 46  # 每頁上方標籤列高度
RED, YELLOW = (0.85, 0, 0), (1, 0.93, 0.2)
STATUS_CLASS = {"符合": "ok", "部分佐證": "pt", "不符": "ng"}
CSS = """
@font-face {font-family: cjk; src: url("Arial Unicode.ttf");}
* {font-family: cjk; font-size: 9pt;}
h1 {font-size: 17pt; margin: 0 0 4pt 0;} h2 {font-size: 11.5pt; margin: 10pt 0 4pt 0;}
table {border-collapse: collapse; width: 100%;} td, th {border: 0.5pt solid #888; padding: 3pt; vertical-align: top;}
th {background-color: #eee;} .ok {color: #0a7a2a;} .ng {color: #c00000;} .pt {color: #b26b00;} .s {font-size: 8pt; color: #444;}
"""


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
                errors += [f"{where}: 找不到 {t!r}" for t in ref["highlight"] if not page.search_for(t)]
    return errors


def render_cover(spec, where):
    e = html.escape
    docs = spec["docs"]
    rows = "".join(
        f"<tr><td>{item['no']}</td><td>{e(item['text'])}</td><td class='{STATUS_CLASS[item['status']]}'><b>{item['status']}</b><br>"
        f"<span class='s'>{e(item.get('note', ''))}</span><br>"
        f"<span class='s'><b>佐證頁：</b>"
        + "；".join(f"{e(docs[r['doc']]['short'])} 原文 p.{r['page']} → 本檔第{where[(r['doc'], r['page'])]}頁" for r in item["refs"])
        + "</span></td></tr>"
        for item in spec["items"])
    doc_rows = "".join(
        f"<tr><td>{e(d['short'])}</td><td>{e(d['title'])}</td><td>{e(d['version'])}</td><td>{e(d['source'])}</td></tr>"
        for d in docs.values())
    body = f"""<h1>{e(spec['title'])}</h1>
<p class='s'>依據：{e(spec['basis'])}　｜　引用頁以黃底紅框標注，[n] 為規範項次。佐證頁格式：原文頁碼 → 本檔頁碼（右下角 Page N / 總頁數）。</p>
<h2>規範對照表</h2>
<table><tr><th>項次</th><th>規範內容</th><th>結果 / 說明</th></tr>{rows}</table>
<h2>引用原廠文件</h2>
<table><tr><th>簡稱</th><th>文件</th><th>版本</th><th>取得來源</th></tr>{doc_rows}</table>"""
    story = pymupdf.Story(html=body, user_css=CSS, archive=pymupdf.Archive(str(FONT.parent)))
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


def add_evidence(out, spec, src, key, marks):
    doc, n = key
    page = src[doc][n - 1]
    w, h = page.rect.width, page.rect.height
    new = out.new_page(width=w, height=h + BAND)
    new.show_pdf_page(pymupdf.Rect(0, BAND, w, h + BAND), src[doc], n - 1)

    def text(x, y, s, size, color):
        new.insert_text((x, y), s, fontsize=size, color=color, fontname="cjk", fontfile=str(FONT))

    for no, needles in marks:
        for needle in needles:
            for hit in page.search_for(needle):
                hit += (0, BAND, 0, BAND)
                new.draw_rect(hit, color=RED, fill=YELLOW, width=0.6, fill_opacity=0.35)
                text(3, hit.y1 - 1, f"[{no}]", 8, RED)
    nos = list(dict.fromkeys(str(no) for no, _ in marks))
    d = spec["docs"][doc]
    new.draw_rect(pymupdf.Rect(0, 0, w, BAND), color=None, fill=(1, 0.95, 0.95))
    # 用「對應」不用「符合」：引用頁也可能是不符的依據
    text(14, 19, f"對應規範第 {'、'.join(nos)} 項" if nos else "原廠文件封面", 13, RED)
    text(14, 37, f"{d['title']}（{d['version']}）原文件 p.{n}", 8.5, (0.2, 0.2, 0.2))
    return nos


def pii_errors(spec, out_path, deny):
    """檢查會寫進 PDF 對照表與檔名的文字。只回報種類與遮蔽片段。"""
    fields = {"title": spec.get("title", ""), "basis": spec.get("basis", ""), "輸出檔名": Path(out_path).name}
    for item in spec["items"]:
        fields[f"項 {item['no']} text"] = item["text"]
        fields[f"項 {item['no']} note"] = item.get("note", "")
    return [f"隱私: {name} 疑似{kind} {shown}" for name, text in fields.items()
            for kind, _, shown in pii_check.scan(text, deny)]


def main(spec_path, out_path, *flags):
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

    marks = {(k, 1): [] for k in src}  # 每份文件都附封面頁
    for item in spec["items"]:
        for ref in item["refs"]:
            marks.setdefault((ref["doc"], ref["page"]), []).append((item["no"], ref["highlight"]))
    order = sorted(marks, key=lambda k: (list(src).index(k[0]), k[1]))

    # 封面頁數會影響頁碼、頁碼又會影響封面排版，重算到穩定為止
    n_cover = 1
    for _ in range(5):
        where = {key: n_cover + i for i, key in enumerate(order, 1)}
        out = render_cover(spec, where)
        if out.page_count == n_cover:
            break
        n_cover = out.page_count
    else:
        sys.exit("封面頁數無法收斂")

    toc, last = [[1, "規範對照表", 1]], None
    for key in order:
        nos = add_evidence(out, spec, src, key, marks[key])
        if key[0] != last:
            last = key[0]
            toc.append([1, spec["docs"][last]["title"], where[key]])
        toc.append([2, f"p.{key[1]} " + (f"項 {', '.join(nos)}" if nos else "封面"), where[key]])
    out.set_toc(toc)
    for i, page in enumerate(out, 1):  # 右下角總頁碼，對照表的「本檔第N頁」即指此
        page.insert_text((page.rect.width - 80, page.rect.height - 12), f"Page {i} / {out.page_count}", fontsize=9, fontname="helv", color=(0.3, 0.3, 0.3))
    out.subset_fonts()  # 不做子集化時檔案會大十幾倍
    out.save(out_path, garbage=4, deflate=True)
    print(f"OK {out_path}: {out.page_count} 頁（對照表 {n_cover} 頁）")


if __name__ == "__main__":
    main(*sys.argv[1:])
