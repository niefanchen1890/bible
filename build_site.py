#!/usr/bin/env python3
"""
Full 81-Book Production Static Site Generator:
  施約瑟官話修訂本 · 希臘文聖經研讀版
  - 39 Canonical OT Books (LXX Rahlfs 1935 + CCAT + WLC Hebrew + Abbott-Smith/LXX fallback)
  - 15 Deuterocanonical Books (LXX Rahlfs 1935 + CCAT + Abbott-Smith/LXX fallback)
  - 27 New Testament Books (SBLGNT 2010 + MorphGNT + Official Apparatus + TR diff + Abbott-Smith)
  - Psalms: liturgical asterisk ＊ / * stripped verbatim
"""
import difflib
import html
import json
import re
import time
from collections import defaultdict
from pathlib import Path

from books_catalog import NT_BOOKS, OT_DC_BOOKS
from lib_common import (
    decode_lxx_morph,
    decode_nt_morph,
    load_abbott_smith,
    lookup_abbott_smith,
    norm_greek_words,
    parse_chinese_md,
    to_trad,
)

ROOT = Path(__file__).resolve().parent
PROJECT_DIR = ROOT.parent
ZH_DIR = PROJECT_DIR / "聖經·施約瑟官話譯本修訂版"
SSEB_DIR = PROJECT_DIR / "SSEB"
VENDOR = ROOT / "vendor" / "vendor_bundle"
NOTES_DIR = ROOT / "notes"
DIST = ROOT / "dist"
PROTO_DATA = PROJECT_DIR / "site-prototype" / "data"

BOOK_ID_TO_SSEB = {
    # 舊約正典 39 卷
    "genesis": "GEN", "exodus": "EXO", "leviticus": "LEV", "numbers": "NUM", "deuteronomy": "DEU",
    "joshua": "JOS", "judges": "JDG", "ruth": "RUT", "1-samuel": "1SA", "2-samuel": "2SA",
    "1-kings": "1KI", "2-kings": "2KI", "1-chronicles": "1CH", "2-chronicles": "2CH",
    "ezra": "EZR", "nehemiah": "NEH", "esther": "EST", "job": "JOB", "psalm": "PSA",
    "proverbs": "PRO", "ecclesiastes": "ECC", "song-of-solomon": "SNG", "isaiah": "ISA",
    "jeremiah": "JER", "lamentations": "LAM", "ezekiel": "EZK", "daniel": "DAN",
    "hosea": "HOS", "joel": "JOL", "amos": "AMO", "obadiah": "OBA", "jonah": "JON",
    "micah": "MIC", "nahum": "NAM", "habakkuk": "HAB", "zephaniah": "ZEP",
    "haggai": "HAG", "zechariah": "ZEC", "malachi": "MAL",
    # 新約全書 27 卷
    "matthew": "MAT", "mark": "MRK", "luke": "LUK", "john": "JHN", "acts": "ACT",
    "romans": "ROM", "1-corinthians": "1CO", "2-corinthians": "2CO", "galatians": "GAL",
    "ephesians": "EPH", "philippians": "PHP", "colossians": "COL", "1-thessalonians": "1TH",
    "2-thessalonians": "2TH", "1-timothy": "1TI", "2-timothy": "2TI", "titus": "TIT",
    "philemon": "PHM", "hebrews": "HEB", "james": "JAS", "1-peter": "1PE", "2-peter": "2PE",
    "1-john": "1JN", "2-john": "2JN", "3-john": "3JN", "jude": "JUD", "revelation": "REV",
}

TAG_CLASS = {
    "别译": "tag-gloss", "別譯": "tag-gloss",
    "文法": "tag-grammar",
    "异文": "tag-variant", "異文": "tag-variant",
    "背景": "tag-context",
}

ESTH_ADD_PREFIXES = {
    1: ("Esth", 1, "1"),   # 甲 (Add A): Esth.1.1a..1r
    2: ("Esth", 3, "13"),  # 乙 (Add B): Esth.3.13a..g
    3: ("Esth", 4, "17"),  # 丙 (Add C): Esth.4.17a..z
    4: ("Esth", 5, "1"),   # 丁 (Add D): Esth.5.1a..f, 5.2a..b
    5: ("Esth", 8, "12"),  # 戊 (Add E): Esth.8.12a..x
    6: ("Esth", 10, "3"),  # 己 (Add F): Esth.10.3a..l
}


def build_zh_file_index() -> dict:
    """Scans ZH_DIR once and maps (book_num, chapter) -> Path cleanly."""
    idx = {}
    for p in sorted(ZH_DIR.rglob("*.md")):
        rel = str(p.relative_to(ZH_DIR))
        m_num = re.match(r"^(\d+)", rel)
        if not m_num:
            continue
        bnum = int(m_num.group(1))
        stem = p.stem
        # Special Chinese chapter format: "马太福音 第1章"
        m_zh_ch = re.search(r"第(\d+)章", stem)
        if m_zh_ch:
            ch = int(m_zh_ch.group(1))
        else:
            m_tail = re.search(r"-(\d+)$", stem)
            ch = int(m_tail.group(1)) if m_tail else 1
        idx[(bnum, ch)] = p
    return idx


def seed_prototype_notes():
    NOTES_DIR.mkdir(parents=True, exist_ok=True)
    seeds = [
        (PROTO_DATA / "john-01.json", NOTES_DIR / "john-1.json"),
        (PROTO_DATA / "psalm-23.json", NOTES_DIR / "psalm-23.json"),
    ]
    for src, dst in seeds:
        if src.exists() and not dst.exists():
            data = json.loads(src.read_text(encoding="utf-8"))
            out = {}
            for v in data.get("verses", []):
                notes = v.get("notes", [])
                if notes:
                    out[str(v["verse"])] = notes
            dst.write_text(json.dumps(out, ensure_ascii=False, indent=2), encoding="utf-8")


def load_notes(book_id: str, ch: int) -> dict:
    p = NOTES_DIR / f"{book_id}-{ch}.json"
    if not p.exists():
        return {}
    raw = json.loads(p.read_text(encoding="utf-8"))
    return {
        vn: [{"tag": to_trad(n.get("tag", "背景")), "text": to_trad(n.get("text", ""))} for n in items]
        for vn, items in raw.items()
    }


def load_tr_index() -> dict:
    raw = json.loads((VENDOR / "tr.json").read_text(encoding="utf-8"))
    idx = {}
    for b in raw["books"]:
        bname = b["name"]
        for c in b["chapters"]:
            cnum = c["chapter"]
            for v in c["verses"]:
                idx[(bname, cnum, v["verse"])] = v["text"].strip()
    return idx


def load_wlc_all() -> dict:
    raw = json.loads((VENDOR / "wlc.json").read_text(encoding="utf-8"))
    idx = {}
    for b in raw["books"]:
        bname = b["name"]
        for c in b["chapters"]:
            cnum = c["chapter"]
            for v in c["verses"]:
                idx[(bname, cnum, v["verse"])] = v["text"].strip()
    return idx


def load_sseb_all() -> dict:
    """Loads all Schereschewsky Easy Wenli Bible (SSEB) JSON files (66 books, 1,189 chapters)."""
    idx = {}
    if not SSEB_DIR.exists():
        return idx
    for p in sorted(SSEB_DIR.glob("sseb_*.json")):
        m = re.match(r"^sseb_([A-Z0-9]+)_(\d+)\.json$", p.name)
        if not m:
            continue
        bk, ch = m.group(1), int(m.group(2))
        data = json.loads(p.read_text(encoding="utf-8"))
        for vk, vt in data.get("verses", {}).items():
            if str(vk).isdigit() and isinstance(vt, str) and vt.strip():
                idx[(bk, ch, int(vk))] = vt.strip()
    return idx


def parse_sblgnt_apparatus(path: Path) -> dict:
    app = defaultdict(list)
    cur_ch = None
    cur_v = None
    for line in path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s:
            continue
        m_ref = re.match(r"^(?:[123]\s+)?[A-Za-z]+\s+(\d+):(\d+)$", s)
        if m_ref:
            cur_ch = int(m_ref.group(1))
            cur_v = int(m_ref.group(2))
            continue
        if cur_ch is not None and cur_v is not None:
            cleaned = s.lstrip("•\u00a0 ").strip()
            if cleaned:
                app[(cur_ch, cur_v)].append(cleaned)
    return app


def parse_morphgnt_book(path: Path) -> dict:
    verses = defaultdict(list)
    for line in path.read_text(encoding="utf-8").splitlines():
        cols = line.strip().split()
        if len(cols) < 7:
            continue
        bcv = cols[0]
        ch = int(bcv[2:4])
        v = int(bcv[4:6])
        pos = cols[1]
        parse = cols[2]
        text = cols[3]
        lemma = cols[6]
        verses[(ch, v)].append({
            "text": text,
            "lemma": lemma,
            "code": f"{pos} {parse}",
            "parse_zh": decode_nt_morph(pos, parse),
        })
    return verses


def load_lxx_all() -> dict:
    """
    Loads the entire LXX Rahlfs 1935 corpus (623,693 words) cleanly in one pass.
    Returns:
      verses_by_ref: {(lxx_book, lxx_ch_int, lxx_v_str): [(text, lemma, code, lxx_gloss), ...]}
      esth_adds: {1..6: [ (ref_label, [(text, lemma, code, lxx_gloss), ...]), ... ]}
    """
    lxx_dir = VENDOR / "lxx"
    starts = []
    with (lxx_dir / "vmap.csv").open(encoding="utf-8") as f:
        for line in f:
            parts = line.rstrip("\n").split("\t")
            if len(parts) >= 2 and parts[1].isdigit():
                starts.append((parts[0], int(parts[1])))

    # Read parallel arrays (1-indexed by word ID)
    max_id = 625000
    texts = [""] * max_id
    morphs = [""] * max_id
    lexemes = [""] * max_id
    glosses = [""] * max_id

    with (lxx_dir / "text_accented.csv").open(encoding="utf-8") as f:
        for line in f:
            p = line.rstrip("\n").split("\t")
            if len(p) >= 3 and p[0].isdigit():
                wid = int(p[0])
                if wid < max_id:
                    texts[wid] = p[2].strip()

    with (lxx_dir / "morph.csv").open(encoding="utf-8") as f:
        for line in f:
            p = line.rstrip("\n").split("\t")
            if len(p) >= 2 and p[0].isdigit():
                wid = int(p[0])
                if wid < max_id:
                    morphs[wid] = p[1].strip()

    with (lxx_dir / "lexemes.csv").open(encoding="utf-8") as f:
        for line in f:
            p = line.rstrip("\n").split("\t")
            if len(p) >= 2 and p[0].isdigit():
                wid = int(p[0])
                if wid < max_id:
                    lexemes[wid] = p[1].strip()

    with (lxx_dir / "gloss.csv").open(encoding="utf-8") as f:
        for line in f:
            p = line.rstrip("\n").split("\t")
            if len(p) >= 2 and p[0].isdigit():
                wid = int(p[0])
                if wid < max_id:
                    glosses[wid] = p[1].replace("<br>", "; ").strip()

    verses_by_ref = {}
    esth_adds = defaultdict(list)

    for i, (ref, s_wid) in enumerate(starts):
        e_wid = starts[i + 1][1] if i + 1 < len(starts) else s_wid + 100
        parts = ref.split(".")
        if len(parts) < 3 or not parts[1].isdigit():
            continue
        bk, ch_i, v_str = parts[0], int(parts[1]), parts[2]
        toks = []
        for wid in range(s_wid, min(e_wid, max_id)):
            t = texts[wid]
            if not t:
                continue
            toks.append((t, lexemes[wid] or t, morphs[wid], glosses[wid]))
        verses_by_ref[(bk, ch_i, v_str)] = toks

        # Collect Esther Additions (alphabetic verse suffixes in Esth)
        if bk == "Esth" and re.search(r"[a-z]$", v_str):
            if ch_i == 1 and v_str.startswith("1"):
                esth_adds[1].append((f"Esth 1:{v_str}", toks))
            elif ch_i == 3 and v_str.startswith("13"):
                esth_adds[2].append((f"Esth 3:{v_str}", toks))
            elif ch_i == 4 and v_str.startswith("17"):
                esth_adds[3].append((f"Esth 4:{v_str}", toks))
            elif ch_i == 5 and (v_str.startswith("1") or v_str.startswith("2")):
                esth_adds[4].append((f"Esth 5:{v_str}", toks))
            elif ch_i == 8 and v_str.startswith("12"):
                esth_adds[5].append((f"Esth 8:{v_str}", toks))
            elif ch_i == 10 and v_str.startswith("3"):
                esth_adds[6].append((f"Esth 10:{v_str}", toks))

    return verses_by_ref, esth_adds


def mt_psalm_to_lxx(mt_ch: int, mt_v: int):
    if 1 <= mt_ch <= 8:
        return mt_ch, mt_v
    if mt_ch == 9:
        return 9, mt_v
    if mt_ch == 10:
        return 9, mt_v + 21
    if 11 <= mt_ch <= 113:
        return mt_ch - 1, mt_v
    if mt_ch == 114:
        return 113, mt_v
    if mt_ch == 115:
        return 113, mt_v + 8
    if mt_ch == 116:
        return (114, mt_v) if mt_v <= 9 else (115, mt_v - 9)
    if 117 <= mt_ch <= 146:
        return mt_ch - 1, mt_v
    if mt_ch == 147:
        return (146, mt_v) if mt_v <= 11 else (147, mt_v - 11)
    return mt_ch, mt_v


def mt_psalm_lxx_label(mt_ch: int) -> str:
    if mt_ch <= 8 or mt_ch >= 148:
        return f"LXX {mt_ch}"
    if mt_ch == 9:
        return "LXX 9:1–21"
    if mt_ch == 10:
        return "LXX 9:22–39"
    if mt_ch == 114:
        return "LXX 113:1–8"
    if mt_ch == 115:
        return "LXX 113:9–26"
    if mt_ch == 116:
        return "LXX 114–115"
    if mt_ch == 147:
        return "LXX 146–147"
    return f"LXX {mt_ch - 1}"


def resolve_lxx_tokens(lxx_code, ch: int, vn: int, lxx_all: dict, esth_adds: dict):
    """Returns (toks_list, lxx_ref_label) for any OT/DC book chapter & verse."""
    if not lxx_code:
        return [], ""
    if lxx_code == "Ps":
        lc, lv = mt_psalm_to_lxx(ch, vn)
        return lxx_all.get(("Ps", lc, str(lv)), []), f"LXX {lc}:{lv}"
    if lxx_code == "2Esdr_Neh":
        lc = ch + 10
        return lxx_all.get(("2Esdr", lc, str(vn)), []), f"LXX 2Esdr {lc}:{vn}"
    if lxx_code == "Odes12":
        return lxx_all.get(("Odes", 12, str(vn)), []), f"LXX Odes 12:{vn}"
    if lxx_code == "DanTh3Add":
        lv = vn + 23
        return lxx_all.get(("DanTh", 3, str(lv)), []), f"LXX Dan(Θ) 3:{lv}"
    if lxx_code == "EsthAdd":
        lst = esth_adds.get(ch, [])
        if 1 <= vn <= len(lst):
            lbl, toks = lst[vn - 1]
            return toks, f"LXX {lbl}"
        return [], ""
    if lxx_code == "Joel":
        if ch == 2 and vn >= 28:
            return lxx_all.get(("Joel", 3, str(vn - 27)), []), f"LXX 3:{vn - 27}"
        if ch == 3:
            return lxx_all.get(("Joel", 4, str(vn)), []), f"LXX 4:{vn}"
        return lxx_all.get(("Joel", ch, str(vn)), []), f"LXX {ch}:{vn}"
    if lxx_code == "Mal":
        if ch == 4:
            return lxx_all.get(("Mal", 3, str(vn + 18)), []), f"LXX 3:{vn + 18}"
        return lxx_all.get(("Mal", ch, str(vn)), []), f"LXX {ch}:{vn}"
    if lxx_code == "Prov" and 25 <= ch <= 29:
        # In eliranwong/LXX-Rahlfs-1935 vmap.csv, LXX Prov 25-29 are numbered 32-36 (after 31:1-9)
        toks = lxx_all.get(("Prov", ch + 7, str(vn)), [])
        return toks, (f"LXX {ch}:{vn}" if toks else "")
    # Default 1:1 chapter/verse lookup
    toks = lxx_all.get((lxx_code, ch, str(vn)), [])
    return toks, (f"LXX {ch}:{vn}" if toks else "")


def render_shell(title: str, active_nav: str, body_html: str, extra_scripts: str = "") -> str:
    nav_items = [
        ("index.html", "全書總目", "home"),
        ("index.html#ot-books", "舊約 39 卷", "ot"),
        ("index.html#dc-books", "次經 15 卷", "dc"),
        ("index.html#nt-books", "新約 27 卷", "nt"),
        ("about.html", "關於", "about"),
    ]
    nav_html = "\n".join(
        f'<a href="{href}"{" aria-current=\"page\"" if active_nav == key else ""}>{label}</a>'
        for href, label, key in nav_items
    )
    return f"""<!DOCTYPE html>
<html lang="zh-Hant">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>{html.escape(title)} — 施約瑟官話修訂本 · 希臘文聖經研讀版</title>
  <link rel="stylesheet" href="style.css">
</head>
<body>
  <header class="site-header">
    <div class="wrap">
      <div class="brand-row">
        <a class="brand" href="index.html">施約瑟官話修訂本 · 希臘文聖經研讀版</a>
        <span class="badge-proto">81 卷全本</span>
      </div>
      <nav class="top-nav" aria-label="主導覽">
        {nav_html}
      </nav>
    </div>
  </header>
  <main class="wrap">
    {body_html}
  </main>
  <footer class="site-footer">
    <div class="wrap">
      施約瑟官話修訂本 · 希臘文聖經研讀版 · <a href="about.html">關於與版權說明</a>
    </div>
  </footer>
  {extra_scripts}
</body>
</html>
"""


POPOVER_HTML = """
<div id="morph-popover" class="morph-popover" role="dialog" aria-hidden="true" aria-label="希臘文詞形與辭典解析">
  <div class="morph-header">
    <span id="mp-surface" class="morph-surface" lang="grc"></span>
    <button id="mp-close" class="morph-close" type="button" aria-label="關閉">&times;</button>
  </div>
  <dl class="morph-grid">
    <dt>詞元 (Lemma)</dt><dd id="mp-lemma" lang="grc"></dd>
    <dt>詞形解析</dt><dd id="mp-parse"></dd>
    <dt>詞形編碼</dt><dd id="mp-code" class="mono"></dd>
  </dl>
  <div class="as-box">
    <div class="as-head-row">
      <span id="mp-lex-src" class="src-pill src-as">Abbott-Smith (1922, PD)</span>
      <span id="mp-as-head" class="as-headword" lang="grc"></span>
    </div>
    <p id="mp-as-gloss" class="as-glosses"></p>
    <p id="mp-as-excerpt" class="as-excerpt"></p>
  </div>
</div>
<div id="fn-popover" class="fn-popover" role="dialog" aria-hidden="true" aria-label="施約瑟官話修訂本原註">
  <div class="fn-pop-header">
    <span id="fp-title" class="fn-pop-title">施約瑟官話修訂本原註</span>
    <button id="fp-close" class="morph-close" type="button" aria-label="關閉">&times;</button>
  </div>
  <p id="fp-body" class="fn-pop-body"></p>
</div>
"""


def render_toolbar(has_sseb: bool = False) -> str:
    sseb_btn = (
        '  <button id="sseb-toggle" class="sseb-toggle active" type="button" aria-pressed="true" title="切換顯示或隱藏施約瑟淺文理譯本對照">淺文理對照</button>\n'
        if has_sseb else ""
    )
    return f"""
<div class="toolbar" role="region" aria-label="閱讀模式切換">
  <span class="toolbar-label">閱讀模式</span>
  <div class="mode-group">
    <button class="mode-btn active" type="button" data-mode="full" aria-pressed="true">完整研讀</button>
    <button class="mode-btn" type="button" data-mode="primary-only" aria-pressed="false">僅原始底檔</button>
    <button class="mode-btn" type="button" data-mode="bilingual" aria-pressed="false">希中並列</button>
    <button class="mode-btn" type="button" data-mode="zh-only" aria-pressed="false">純中文</button>
  </div>
{sseb_btn}  <span class="toolbar-hint">點擊任意希臘文詞彙查看詞形與辭典</span>
</div>
"""


def render_notes_block(notes: list) -> str:
    if not notes:
        return ""
    items = []
    for n in notes:
        tag = n.get("tag", "背景")
        cls = TAG_CLASS.get(tag, "tag-context")
        items.append(
            f'<li class="note-item"><span class="note-tag {cls}">{html.escape(tag)}</span>'
            f'<span class="note-body">{html.escape(n.get("text", ""))}</span></li>'
        )
    return (
        '<div class="verse-notes">'
        '<div class="note-head-row">'
        '<p class="note-label">研讀筆記</p>'
        '</div>'
        f'<ul class="note-list">{"".join(items)}</ul>'
        '</div>'
    )


def render_chapter_nav(book_id: str, book_zh: str, ch: int, total_ch: int, unit: str = "章") -> str:
    if total_ch <= 1:
        return f'<div class="chapter-nav"><span class="ch-nav-btn disabled">全書共 1 {unit}</span><a class="ch-nav-btn ch-nav-toc" href="index.html">返回全書總目</a><span class="ch-nav-btn disabled">&nbsp;</span></div>'
    prev_link = (
        f'<a class="ch-nav-btn" href="{book_id}-{ch-1}.html">&larr; 第 {ch-1} {unit}</a>'
        if ch > 1 else '<span class="ch-nav-btn disabled">&larr; 首章</span>'
    )
    toc_link = f'<a class="ch-nav-btn ch-nav-toc" href="{book_id}-toc.html">{html.escape(book_zh)}目錄</a>'
    next_link = (
        f'<a class="ch-nav-btn" href="{book_id}-{ch+1}.html">第 {ch+1} {unit} &rarr;</a>'
        if ch < total_ch else '<span class="ch-nav-btn disabled">末章 &rarr;</span>'
    )
    return f'<div class="chapter-nav">{prev_link}{toc_link}{next_link}</div>'


def build_ot_dc_book(book_tuple, zh_index: dict, as_index: dict, lxx_all: dict, esth_adds: dict, wlc_all: dict, sseb_all: dict):
    bnum, book_id, book_zh, book_gr, total_ch, lxx_code, wlc_name, testament, group = book_tuple
    is_psalm = (book_id == "psalm")
    unit = "篇" if is_psalm else "章"
    nav_key = "ot" if testament == "OT" else "dc"
    sseb_code = BOOK_ID_TO_SSEB.get(book_id)

    stats = {"chapters": total_ch, "verses": 0, "lxx_verses": 0, "wlc_verses": 0, "sseb_verses": 0, "noted_chapters": 0}
    toc_cards = []

    for ch in range(1, total_ch + 1):
        md_path = zh_index[(bnum, ch)]
        parsed = parse_chinese_md(md_path, is_psalm=is_psalm)
        zh_verses = parsed["verses"]
        headings = parsed["headings"]
        footnotes = parsed["footnotes"]
        latin_incipit = parsed["latin_incipit"]
        notes_map = load_notes(book_id, ch)
        if notes_map:
            stats["noted_chapters"] += 1

        all_vnums = sorted(zh_verses.keys())
        zh_crossref_note = ""
        if not all_vnums and lxx_code:
            raw_md = md_path.read_text(encoding="utf-8")
            if raw_md.startswith("---"):
                parts = raw_md.split("---", 2)
                if len(parts) == 3:
                    raw_md = parts[2]
            zh_crossref_note = to_trad(re.sub(r"^#+\s*", "", raw_md.strip()).strip())
            all_vnums = sorted(
                int(v_s) for (bk, c_i, v_s) in lxx_all.keys()
                if bk == lxx_code and c_i == ch and v_s.isdigit()
            )
        stats["verses"] += len(all_vnums)
        lxx_ch_label = mt_psalm_lxx_label(ch) if is_psalm else (f"LXX {ch}" if lxx_code else "無希臘文存本")

        chapter_lex = {}
        verse_blocks = []
        ch_lxx_cnt = 0
        ch_sseb_cnt = 0

        for vn in all_vnums:
            hinfo = headings.get(vn)
            if hinfo:
                if hinfo.get("super"):
                    verse_blocks.append(f'<h2 class="section-super">{hinfo["super"]}</h2>')
                if hinfo.get("title"):
                    verse_blocks.append(f'<h3 class="pericope">{hinfo["title"]}</h3>')

            zh_html = zh_verses.get(vn, "")
            sseb_text = sseb_all.get((sseb_code, ch, vn), "") if sseb_code else ""
            toks, lxx_ref_label = resolve_lxx_tokens(lxx_code, ch, vn, lxx_all, esth_adds)
            wlc_text = wlc_all.get((wlc_name, ch, vn), "") if wlc_name else ""

            if sseb_text:
                ch_sseb_cnt += 1
                stats["sseb_verses"] += 1
            if toks:
                ch_lxx_cnt += 1
                stats["lxx_verses"] += 1
            if wlc_text:
                stats["wlc_verses"] += 1

            btn_parts = []
            for t_text, lemma, code, lxx_gloss in toks:
                if lemma not in chapter_lex:
                    as_hit = lookup_abbott_smith(as_index, lemma)
                    if as_hit:
                        chapter_lex[lemma] = {
                            "s": "Abbott-Smith (1922, PD · 新舊約共通詞)",
                            "h": as_hit["headword"],
                            "g": as_hit["glosses"],
                            "e": as_hit["excerpt"],
                        }
                    else:
                        lg = lxx_gloss or "（見七十士譯本上下文）"
                        chapter_lex[lemma] = {
                            "s": "LXX Rahlfs 詞典回退（舊約／次經獨有詞）",
                            "h": lemma,
                            "g": lg,
                            "e": f"此詞元未收錄於新約辭典 Abbott-Smith (1922)，已自動回退採用 LXX Rahlfs 1935 開放詞表：{lg}。",
                        }
                parse_zh = decode_lxx_morph(code) if code else ""
                btn_parts.append(
                    f'<button type="button" class="gr-word" '
                    f'data-l="{html.escape(lemma)}" '
                    f'data-p="{html.escape(parse_zh)}" '
                    f'data-c="{html.escape(code)}">'
                    f'{html.escape(t_text)}</button>'
                )

            ref_badge = f'<span class="verse-badge badge-lxx">{html.escape(lxx_ref_label)}</span>' if lxx_ref_label else ""

            mt_box = ""
            if wlc_text:
                mt_box = (
                    '<details class="apparatus-box">'
                    '<summary><span>希伯來文馬索拉文本對照 (WLC)</span>'
                    f'<span class="app-meta">MT {ch}:{vn}{" ↔ " + html.escape(lxx_ref_label) if lxx_ref_label else ""}</span></summary>'
                    '<div class="apparatus-body"><div class="app-sub">'
                    '<span class="src-pill src-mt">Westminster Leningrad Codex (PD)</span>'
                    f'<p class="hebrew-line" lang="he" dir="rtl">{html.escape(wlc_text)}</p>'
                    '</div></div></details>'
                )
            elif is_psalm and ch == 151:
                mt_box = (
                    '<details class="apparatus-box">'
                    '<summary><span>文本說明</span><span class="app-meta">僅見於七十士譯本 (LXX 151)</span></summary>'
                    '<div class="apparatus-body"><div class="app-sub">'
                    '<span class="src-pill src-sbl">七十士譯本獨有詩篇</span>'
                    '<p class="app-entry">詩篇第 151 篇不見於希伯來文馬索拉正典（WLC），收錄於七十士譯本（LXX）與死海古卷 11QPsᵃ。</p>'
                    '</div></div></details>'
                )

            notes_html = render_notes_block(notes_map.get(str(vn), []))
            sseb_div = (
                f'<div class="verse-sseb"><span class="sseb-pill">淺文理</span>'
                f'<span class="sseb-text">{html.escape(sseb_text)}</span></div>'
                if sseb_text else ""
            )
            gr_div = f'<div class="verse-gr" lang="grc">{" ".join(btn_parts)}</div>' if btn_parts else ""

            verse_blocks.append(
                f'<article class="verse-block" id="v{vn}">'
                f'<div class="verse-zh"><a class="verse-num" href="#v{vn}">{ch}:{vn}</a>'
                f'<span class="zh-text">{zh_html}</span>{ref_badge}</div>'
                f'{sseb_div}{gr_div}{mt_box}{notes_html}'
                f'</article>'
            )

        notice_html = ""
        if book_id == "2-esdras":
            notice_html = (
                '<div class="apparatus-box" style="margin-bottom:16px;">'
                '<span class="src-pill src-mt">古抄本存世說明</span>'
                '<p class="app-entry" style="margin-top:6px;">《以斯拉續篇下》（即武加大譯本《以斯拉四書》4 Esdras）的古希臘文原稿已佚失，七十士譯本（LXX Rahlfs 1935）未收錄此書，現存最古完整底本為拉丁文武加大譯本與敘利亞文等古譯本；本頁完整保留施約瑟官話修訂本中文經文。</p>'
                '</div>'
            )
        elif zh_crossref_note:
            notice_html = (
                '<div class="apparatus-box" style="margin-bottom:16px;">'
                '<span class="src-pill src-sbl">原底本互見說明（以下補附七十士譯本希臘文全文）</span>'
                f'<p class="app-entry" style="margin-top:6px;">{html.escape(zh_crossref_note)}</p>'
                '</div>'
            )

        jump_links = "".join(f'<a href="#v{vn}">{vn}</a>' for vn in all_vnums)
        fn_html = ""

        incipit_line = f' · <em>{html.escape(latin_incipit)}</em>' if latin_incipit else ""
        ch_title = f"{book_zh} 第 {ch} {unit}" if total_ch > 1 else book_zh
        ch_nav = render_chapter_nav(book_id, book_zh, ch, total_ch, unit=unit)
        gr_head = f"{book_gr} ({lxx_ch_label} / MT {ch})" if is_psalm else book_gr

        body_html = f"""
<div class="chapter-head">
  <p class="greek-book-title" lang="grc">{html.escape(gr_head)}</p>
  <h1>{html.escape(ch_title)}</h1>
  <p class="meta-line">{html.escape(group)} · 共 {len(all_vnums)} 節 · LXX 對應 {ch_lxx_cnt} 節{" · 含淺文理對照" if ch_sseb_cnt else ""}{incipit_line}{" · 含研讀筆記" if notes_map else ""}</p>
</div>
{ch_nav}
{render_toolbar(has_sseb=bool(ch_sseb_cnt))}
{notice_html}
<details class="jump">
  <summary>快速跳轉經節（共 {len(all_vnums)} 節）</summary>
  <div class="verse-grid">{jump_links}</div>
</details>
<div id="chapter-content" class="chapter-content mode-full">
  {"".join(verse_blocks)}
</div>
{fn_html}
{ch_nav}
{POPOVER_HTML}
"""
        lex_json = json.dumps(chapter_lex, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
        scripts = f'<script id="chapter-lex" type="application/json">{lex_json}</script>\n<script src="reader.js"></script>'
        (DIST / f"{book_id}-{ch}.html").write_text(render_shell(ch_title, nav_key, body_html, scripts), encoding="utf-8")

        note_tag = ' <span class="mini-pill">含筆記</span>' if notes_map else ""
        meta_sub = f"{html.escape(lxx_ch_label)} · {len(all_vnums)} 節{note_tag}" if is_psalm else f"{len(all_vnums)} 節{note_tag}"
        toc_cards.append(
            f'<a class="ch-card" href="{book_id}-{ch}.html">'
            f'<span class="ch-card-num">第 {ch} {unit}</span>'
            f'<span class="ch-card-meta">{meta_sub}</span>'
            f'</a>'
        )

    if total_ch > 1:
        extra_meta = " · 已依規範移除禮儀星號（＊）" if is_psalm else ""
        toc_body = f"""
<div class="chapter-head">
  <p class="greek-book-title" lang="grc">{html.escape(book_gr)}</p>
  <h1>{html.escape(book_zh)}</h1>
  <p class="meta-line">{html.escape(group)} · 共 {total_ch} {unit} · {stats["verses"]:,} 節 · LXX 希臘文 {stats["lxx_verses"]:,} 節{" · WLC 希伯來文 " + f"{stats['wlc_verses']:,} 節" if wlc_name else ""}{extra_meta}</p>
</div>
<div class="ch-grid">{"".join(toc_cards)}</div>
"""
        (DIST / f"{book_id}-toc.html").write_text(render_shell(f"{book_zh}目錄", nav_key, toc_body), encoding="utf-8")

    return stats



def render_tr_diff_html(sbl_toks: list, tr_text: str):
    """Compares SBLGNT tokens against TR text word-by-word and returns (summary_html, highlighted_tr_html)."""
    sbl_pairs = []
    for t in sbl_toks:
        surf = re.sub(r'[⸀⸁⸂⸃⸄⸅]', '', t["text"]).strip()
        norms = norm_greek_words(surf)
        if norms:
            sbl_pairs.append((surf, norms[0]))

    tr_pairs = []
    for raw_w in tr_text.split():
        norms = norm_greek_words(raw_w)
        if norms:
            tr_pairs.append((raw_w, norms[0]))

    sbl_norms = [n for _, n in sbl_pairs]
    tr_norms = [n for _, n in tr_pairs]

    sm = difflib.SequenceMatcher(None, sbl_norms, tr_norms, autojunk=False)
    tr_parts = []
    chips = []

    for tag, i1, i2, j1, j2 in sm.get_opcodes():
        if tag == "equal":
            for surf, _ in tr_pairs[j1:j2]:
                tr_parts.append(html.escape(surf))
        elif tag == "replace":
            s_phrase = " ".join(surf for surf, _ in sbl_pairs[i1:i2])
            t_phrase = " ".join(surf for surf, _ in tr_pairs[j1:j2])
            tr_parts.append(f'<mark class="tr-diff-chg">{html.escape(t_phrase)}</mark>')
            chips.append(
                f'<span class="tr-chip tr-chip-chg" title="SBLGNT 與 TR 替換">'
                f'{html.escape(s_phrase)} → <strong>{html.escape(t_phrase)}</strong></span>'
            )
        elif tag == "insert":
            t_phrase = " ".join(surf for surf, _ in tr_pairs[j1:j2])
            tr_parts.append(f'<mark class="tr-diff-add">{html.escape(t_phrase)}</mark>')
            chips.append(
                f'<span class="tr-chip tr-chip-add" title="TR 多出此字詞">'
                f'+ <strong>{html.escape(t_phrase)}</strong></span>'
            )
        elif tag == "delete":
            s_phrase = " ".join(surf for surf, _ in sbl_pairs[i1:i2])
            chips.append(
                f'<span class="tr-chip tr-chip-del" title="TR 省略此字詞（SBLGNT 有）">'
                f'− <s>{html.escape(s_phrase)}</s></span>'
            )

    summary_html = f'<div class="tr-diff-summary" lang="grc">{"".join(chips)}</div>' if chips else ""
    return summary_html, " ".join(tr_parts)


def build_nt_book(book_tuple, zh_index: dict, as_index: dict, tr_index: dict, sseb_all: dict):
    bnum, book_id, book_zh, book_gr, total_ch, morph_file, app_file, tr_name, group = book_tuple
    morph_verses = parse_morphgnt_book(VENDOR / "morphgnt" / morph_file)
    app_verses = parse_sblgnt_apparatus(VENDOR / "sblgntapp" / app_file)
    sseb_code = BOOK_ID_TO_SSEB.get(book_id)

    stats = {"chapters": total_ch, "verses": 0, "app_verses": 0, "tr_diffs": 0, "sseb_verses": 0, "noted_chapters": 0}
    toc_cards = []

    for ch in range(1, total_ch + 1):
        md_path = zh_index[(bnum, ch)]
        parsed = parse_chinese_md(md_path, is_psalm=False)
        zh_verses = parsed["verses"]
        headings = parsed["headings"]
        footnotes = parsed["footnotes"]
        notes_map = load_notes(book_id, ch)
        if notes_map:
            stats["noted_chapters"] += 1

        morph_vnums = sorted(v for (c, v) in morph_verses.keys() if c == ch)
        all_vnums = sorted(set(zh_verses.keys()) | set(morph_vnums))
        stats["verses"] += len(all_vnums)

        chapter_lex = {}
        verse_blocks = []
        ch_app_cnt = 0
        ch_tr_cnt = 0
        ch_sseb_cnt = 0

        for vn in all_vnums:
            hinfo = headings.get(vn)
            if hinfo:
                if hinfo.get("super"):
                    verse_blocks.append(f'<h2 class="section-super">{hinfo["super"]}</h2>')
                if hinfo.get("title"):
                    verse_blocks.append(f'<h3 class="pericope">{hinfo["title"]}</h3>')

            zh_html = zh_verses.get(vn, "")
            sseb_text = sseb_all.get((sseb_code, ch, vn), "") if sseb_code else ""
            toks = morph_verses.get((ch, vn), [])
            app_entries = app_verses.get((ch, vn), [])
            tr_text = tr_index.get((tr_name, ch, vn), "")

            sbl_text = " ".join(t["text"] for t in toks)
            tr_differs = bool(tr_text and toks and norm_greek_words(sbl_text) != norm_greek_words(tr_text))

            if sseb_text:
                ch_sseb_cnt += 1
                stats["sseb_verses"] += 1
            if app_entries:
                ch_app_cnt += 1
                stats["app_verses"] += 1
            if tr_differs:
                ch_tr_cnt += 1
                stats["tr_diffs"] += 1

            btn_parts = []
            for t in toks:
                lemma = t["lemma"]
                if lemma not in chapter_lex:
                    as_hit = lookup_abbott_smith(as_index, lemma)
                    if as_hit:
                        chapter_lex[lemma] = {
                            "s": "Abbott-Smith (1922, PD)",
                            "h": as_hit["headword"],
                            "g": as_hit["glosses"],
                            "e": as_hit["excerpt"],
                        }
                    else:
                        chapter_lex[lemma] = {
                            "s": "MorphGNT 詞元",
                            "h": lemma,
                            "g": "（Abbott-Smith 未收錄此專名或變體）",
                            "e": "",
                        }
                btn_parts.append(
                    f'<button type="button" class="gr-word" '
                    f'data-l="{html.escape(lemma)}" '
                    f'data-p="{html.escape(t["parse_zh"])}" '
                    f'data-c="{html.escape(t["code"])}">'
                    f'{html.escape(t["text"])}</button>'
                )

            badges = []
            if app_entries:
                badges.append(f'<span class="verse-badge badge-app">SBLGNT 異文 ({len(app_entries)})</span>')
            if tr_differs:
                badges.append('<span class="verse-badge badge-tr">TR 差異</span>')

            app_box = ""
            if app_entries or tr_differs:
                sub_parts = []
                if app_entries:
                    li_html = "".join(f'<li class="app-entry" lang="grc">{html.escape(e)}</li>' for e in app_entries)
                    sub_parts.append(
                        '<div class="app-sub">'
                        '<span class="src-pill src-sbl">SBLGNT 官方校勘記</span>'
                        f'<ul class="app-list">{li_html}</ul>'
                        '</div>'
                    )
                if tr_differs:
                    tr_summary_html, tr_hl_html = render_tr_diff_html(toks, tr_text)
                    sub_parts.append(
                        '<div class="app-sub">'
                        '<span class="src-pill src-tr">公認文本 Textus Receptus (PD) 對照（標亮處為與 SBLGNT 差異詞）</span>'
                        f'{tr_summary_html}'
                        f'<p class="tr-line" lang="grc">{tr_hl_html}</p>'
                        '</div>'
                    )
                app_box = (
                    '<details class="apparatus-box">'
                    '<summary><span>校勘異文與版本對照</span>'
                    f'<span class="app-meta">SBLGNT 校勘 {len(app_entries)} 條{" · TR 有差異" if tr_differs else ""}</span></summary>'
                    f'<div class="apparatus-body">{"".join(sub_parts)}</div>'
                    '</details>'
                )

            notes_html = render_notes_block(notes_map.get(str(vn), []))
            sseb_div = (
                f'<div class="verse-sseb"><span class="sseb-pill">淺文理</span>'
                f'<span class="sseb-text">{html.escape(sseb_text)}</span></div>'
                if sseb_text else ""
            )
            gr_div = f'<div class="verse-gr" lang="grc">{" ".join(btn_parts)}</div>' if btn_parts else ""

            verse_blocks.append(
                f'<article class="verse-block" id="v{vn}">'
                f'<div class="verse-zh"><a class="verse-num" href="#v{vn}">{ch}:{vn}</a>'
                f'<span class="zh-text">{zh_html}</span>{"".join(badges)}</div>'
                f'{sseb_div}{gr_div}{app_box}{notes_html}'
                f'</article>'
            )

        jump_links = "".join(f'<a href="#v{vn}">{vn}</a>' for vn in all_vnums)
        fn_html = ""

        ch_title = f"{book_zh} 第 {ch} 章" if total_ch > 1 else book_zh
        ch_nav = render_chapter_nav(book_id, book_zh, ch, total_ch, unit="章")

        body_html = f"""
<div class="chapter-head">
  <p class="greek-book-title" lang="grc">{html.escape(book_gr)}</p>
  <h1>{html.escape(ch_title)}</h1>
  <p class="meta-line">{html.escape(group)} · 共 {len(all_vnums)} 節 · SBLGNT 官方校勘記覆蓋 {ch_app_cnt} 節 · TR 差異 {ch_tr_cnt} 節{" · 含淺文理對照" if ch_sseb_cnt else ""}{" · 含研讀筆記" if notes_map else ""}</p>
</div>
{ch_nav}
{render_toolbar(has_sseb=bool(ch_sseb_cnt))}
<details class="jump">
  <summary>快速跳轉經節（共 {len(all_vnums)} 節）</summary>
  <div class="verse-grid">{jump_links}</div>
</details>
<div id="chapter-content" class="chapter-content mode-full">
  {"".join(verse_blocks)}
</div>
{fn_html}
{ch_nav}
{POPOVER_HTML}
"""
        lex_json = json.dumps(chapter_lex, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
        scripts = f'<script id="chapter-lex" type="application/json">{lex_json}</script>\n<script src="reader.js"></script>'
        (DIST / f"{book_id}-{ch}.html").write_text(render_shell(ch_title, "nt", body_html, scripts), encoding="utf-8")

        note_tag = ' <span class="mini-pill">含筆記</span>' if notes_map else ""
        toc_cards.append(
            f'<a class="ch-card" href="{book_id}-{ch}.html">'
            f'<span class="ch-card-num">第 {ch} 章</span>'
            f'<span class="ch-card-meta">{len(all_vnums)} 節{note_tag}</span>'
            f'</a>'
        )

    if total_ch > 1:
        toc_body = f"""
<div class="chapter-head">
  <p class="greek-book-title" lang="grc">{html.escape(book_gr)}</p>
  <h1>{html.escape(book_zh)}</h1>
  <p class="meta-line">{html.escape(group)} · 共 {total_ch} 章 · {stats["verses"]:,} 節 · SBLGNT 校勘 {stats["app_verses"]:,} 節 · TR 差異 {stats["tr_diffs"]:,} 節</p>
</div>
<div class="ch-grid">{"".join(toc_cards)}</div>
"""
        (DIST / f"{book_id}-toc.html").write_text(render_shell(f"{book_zh}目錄", "nt", toc_body), encoding="utf-8")

    return stats


def render_book_groups(results: list, is_nt: bool = False) -> str:
    seen = []
    grouped = defaultdict(list)
    for b, st in results:
        g = b[8]
        if g not in seen:
            seen.append(g)
        grouped[g].append((b, st))

    out = []
    for g in seen:
        cards = []
        for b, st in grouped[g]:
            book_id, book_zh, book_gr, total_ch = b[1], b[2], b[3], b[4]
            href = f"{book_id}-1.html" if total_ch == 1 else f"{book_id}-toc.html"
            unit = "篇" if book_id == "psalm" else "章"
            if is_nt:
                meta = f'{st["verses"]:,} 節 · 校勘 {st["app_verses"]} · TR異 {st["tr_diffs"]}'
            else:
                if b[5] is None:
                    meta = f'{st["verses"]:,} 節 · 僅存拉丁文/古譯本'
                elif b[6]:
                    meta = f'{st["verses"]:,} 節 · LXX {st["lxx_verses"]:,} · WLC {st["wlc_verses"]:,}'
                else:
                    meta = f'{st["verses"]:,} 節 · LXX {st["lxx_verses"]:,}'
            cards.append(
                f'<a class="book-card" href="{href}">'
                f'<div class="book-card-top"><strong>{html.escape(book_zh)}</strong><span>{total_ch} {unit}</span></div>'
                f'<div class="book-card-gr" lang="grc">{html.escape(book_gr)}</div>'
                f'<div class="book-card-meta">{meta}</div>'
                f'</a>'
            )
        heading = f'<h3 class="group-title">{html.escape(g)}</h3>' if len(seen) > 1 else ''
        out.append(f'{heading}<div class="book-grid">{"".join(cards)}</div>')
    return "".join(out)


def build_index(ot_results: list, dc_results: list, nt_results: list):
    body_html = f"""
<div class="chapter-head">
  <p class="greek-book-title" lang="grc">Η ΠΑΛΑΙΑ ΚΑΙ Η ΚΑΙΝΗ ΔΙΑΘΗΚΗ</p>
  <h1>施約瑟官話修訂本 · 希臘文聖經研讀版</h1>
</div>

<section class="section-block" id="ot-books">
  <h2 class="section-heading">舊約正典 39 卷</h2>
  {render_book_groups(ot_results, is_nt=False)}
</section>

<section class="section-block" id="dc-books">
  <h2 class="section-heading">次經 15 卷</h2>
  {render_book_groups(dc_results, is_nt=False)}
</section>

<section class="section-block" id="nt-books">
  <h2 class="section-heading">新約全書 27 卷</h2>
  {render_book_groups(nt_results, is_nt=True)}
</section>
"""
    (DIST / "index.html").write_text(render_shell("81 卷全本總目", "home", body_html), encoding="utf-8")


def build_about(ot_results: list, dc_results: list, nt_results: list):
    ot_ch = sum(r["chapters"] for _, r in ot_results)
    ot_v = sum(r["verses"] for _, r in ot_results)
    dc_ch = sum(r["chapters"] for _, r in dc_results)
    dc_v = sum(r["verses"] for _, r in dc_results)
    nt_ch = sum(r["chapters"] for _, r in nt_results)
    nt_v = sum(r["verses"] for _, r in nt_results)
    nt_app = sum(r["app_verses"] for _, r in nt_results)
    nt_tr = sum(r["tr_diffs"] for _, r in nt_results)

    body_html = f"""
<div class="chapter-head">
  <p class="greek-book-title" lang="grc">ΠΕΡΙ ΤΗΣ ΕΚΔΟΣΕΩΣ · ABOUT &amp; COPYRIGHT</p>
  <h1>關於本站與版權說明</h1>
</div>

<section class="colophon" style="margin-top:0;">
  <h3>一、收錄規模與結構</h3>
  <ul>
    <li><strong>全本總計</strong>：舊約 39 卷（{ot_ch} 章 / {ot_v:,} 節）+ 次經 15 卷（{dc_ch} 章 / {dc_v:,} 節）+ 新約 27 卷（{nt_ch} 章 / {nt_v:,} 節）＝ <strong>{ot_ch + dc_ch + nt_ch:,} 章 / {ot_v + dc_v + nt_v:,} 節</strong>。</li>
    <li><strong>舊約正典（39 卷）</strong>：共 {ot_ch} 章 · {ot_v:,} 節（LXX Rahlfs 1935 + WLC 希伯來文對照）。詩篇 151 篇已全數清除禮儀星號（<code>＊</code>）並附 MT/LXX 雙編號。</li>
    <li><strong>次經（15 卷）</strong>：共 {dc_ch} 章 · {dc_v:,} 節（七十士譯本 LXX Rahlfs 1935），包含瑪拿西禱言（Odes 12）、三童歌（Dan 3:24–90）、以斯帖補編（甲–己）；《以斯拉續篇下》（4 Esdras）因古希臘文原稿佚失而保留中文底本與存世說明。</li>
    <li><strong>新約全書（27 卷）</strong>：共 {nt_ch} 章 · {nt_v:,} 節（SBLGNT + MorphGNT + 官方校勘記 + TR 對照），含 SBLGNT 官方校勘記 {nt_app:,} 節、TR 差異 {nt_tr:,} 節。</li>
  </ul>
</section>

<section class="colophon">
  <h3>二、閱讀模式與編輯規範</h3>
  <ul>
    <li><strong>四種閱讀模式與淺文理對照</strong>：各章提供「完整研讀」、「僅原始底檔」、「希中並列」、「純中文」四種模式；正典 66 卷（舊約 39 卷與新約 27 卷，共 1,189 章）另附「淺文理對照」獨立開關，可於任意閱讀模式下即時顯示或隱藏施約瑟淺文理譯本逐節對照。點擊任意希臘文詞彙可即時查閱詞元（Lemma）、詞形解析與辭典釋義。</li>
    <li><strong>嚴格分層原則</strong>：所有一手原始底檔（官話中文經文、淺文理譯本對照、希臘文原文、詞形、官方校勘記、TR／WLC 對照、辭典）與「別譯／文法／異文／背景」研讀筆記嚴格分離，可隨時切換至「僅原始底檔」模式檢視純原始底檔。</li>
  </ul>
</section>

<section class="colophon">
  <h3>三、文本來源與版權授權（Copyright &amp; Licenses）</h3>
  <ul>
    <li><strong>中文主底本</strong>：施約瑟官話譯本修訂版（京委本底子，81 卷 1,362 章原文照錄；參照思高聖經學會譯本〔思高本〕修訂標點符號並補充經文標題，詩篇依規範移除禮儀星號 <code>＊</code>）。</li>
    <li><strong>中文對照譯本</strong>：施約瑟淺文理聖經譯本（Schereschewsky Easy Wenli Bible / SSEB, 1902，屬<strong>公有領域 Public Domain</strong>），收錄正典 66 卷（舊約 39 卷＋新約 27 卷，共 1,189 章）逐節原文照錄對照。</li>
    <li><strong>新約希臘文底本</strong>：<em>The Greek New Testament: SBL Edition</em>（SBLGNT, 2010, Michael W. Holmes 編），依 <strong>CC BY 4.0</strong> 授權使用。</li>
    <li><strong>新約逐詞詞形</strong>：MorphGNT（James Tauber 編製），依 <strong>CC BY-SA 3.0</strong> 授權使用。</li>
    <li><strong>新約官方校勘記</strong>：Faithlife / SBLGNT Official Critical Apparatus，依 <strong>CC BY 4.0</strong> 授權使用。</li>
    <li><strong>公認文本對照</strong>：Textus Receptus（TR, Scrivener 1894），屬<strong>公有領域（Public Domain）</strong>，本站採程式逐節自動比對呈現差異。</li>
    <li><strong>舊約與次經希臘文</strong>：<em>Septuaginta</em>（Alfred Rahlfs 1935），屬<strong>公有領域（Public Domain）</strong>；詞形解析採用 CCAT / James Tauber 開放語料。</li>
    <li><strong>舊約希伯來文對照</strong>：Westminster Leningrad Codex（WLC），屬<strong>公有領域（Public Domain）</strong>。</li>
    <li><strong>希臘文辭典</strong>：G. Abbott-Smith, <em>A Manual Greek Lexicon of the New Testament</em>（1922），屬<strong>公有領域（Public Domain）</strong>；舊約與次經獨有詞自動回退至 LXX Rahlfs 開放詞表。</li>
    <li><strong>校勘與詞彙權威參考</strong>：STEP Bible 資料集（<em>STEPBible-Data</em>，劍橋丁道爾研究院發起／<a href="https://www.STEPBible.org" target="_blank" rel="noopener">www.STEPBible.org</a> 維護，採用 TAGNT、TAHOT、TBESG、TBESH、TFLSJ），依 <strong>CC BY 4.0</strong> 授權用於研讀筆記之跨版本校勘與詞彙查核。</li>
  </ul>
</section>

<section class="colophon" id="apparatus-guide">
  <h3>四、新約 SBLGNT 官方校勘記縮寫與符號速查</h3>
  <ul>
    <li><strong>讀法範例</strong>：<code>15 πρὸς αὐτόν Treg NA28 RP ] αὐτῷ WH</code> 表示第 15 節中，右方括號 <code>]</code> 左側為 SBLGNT 正文採用的讀法（<code>πρὸς αὐτόν</code>）及支持該讀法的版本（Treg、NA28、RP），右側為其他版本的異文讀法（WH 讀作 <code>αὐτῷ</code>）。</li>
    <li><strong><code>WH</code></strong>：Westcott–Hort（韋斯科特–霍特校勘本，1881）；<code>WHmarg</code> 為其頁邊備選讀法，<code>WHapp</code> 為其附錄。</li>
    <li><strong><code>Treg</code></strong>：Tregelles（特雷蓋勒斯校勘本，1857–1879）；<code>Tregmarg</code> 為其頁邊備選讀法。</li>
    <li><strong><code>NA28</code>／<code>NA27</code></strong>：Nestle–Aland 第 28 版／第 27 版（現行標準學術校勘本）。</li>
    <li><strong><code>NIV</code></strong>：NIV 英譯本所據希臘文底本（多見於 NIV 與 NA28 讀法分歧處）。</li>
    <li><strong><code>RP</code></strong>：Robinson–Pierpont（羅賓遜–皮爾龐特《拜占庭多數文本》，2005）。</li>
    <li><strong><code>Holmes</code></strong>：SBLGNT 編者 Michael W. Holmes 獨立採納的讀法。</li>
    <li><strong><code>TR</code>／<code>em</code></strong>：<code>TR</code> 為公認文本（Textus Receptus）；<code>em</code> 為校勘性推測修訂（emendation）。</li>
    <li><strong>校勘記符號</strong>：<code>]</code> 分隔正文讀法（左）與異文讀法（右）；<code>;</code> 分隔多組不同異文；<code>+</code> 表該版本增補字詞；<code>–</code> 表該版本省略字詞；<code>…</code> 表略去中間相同字詞。</li>
    <li><strong>正文定位記號</strong>：<code>⸀</code> 標記單詞異文；<code>⸁</code> 標記省略；<code>⸂…⸃</code> 與 <code>⸄…⸅</code> 標記多詞片語的異文範圍。</li>
  </ul>
</section>
"""
    (DIST / "about.html").write_text(render_shell("關於與版權說明", "about", body_html), encoding="utf-8")


def main():
    t0 = time.time()
    DIST.mkdir(parents=True, exist_ok=True)
    seed_prototype_notes()

    print("Indexing Chinese Bible Markdown files (81 books)...")
    zh_index = build_zh_file_index()
    print(f"  -> {len(zh_index):,} chapter files indexed.")

    print("Loading Abbott-Smith (1922) lexicon...")
    as_index = load_abbott_smith(VENDOR / "abbott-smith.xml")
    print(f"  -> {len(as_index['exact']):,} exact / {len(as_index['norm']):,} normalized headwords.")

    print("Loading Textus Receptus (NT), WLC Hebrew (OT) & SSEB Easy Wenli...")
    tr_index = load_tr_index()
    wlc_all = load_wlc_all()
    sseb_all = load_sseb_all()
    print(f"  -> TR: {len(tr_index):,} verses | WLC: {len(wlc_all):,} verses | SSEB: {len(sseb_all):,} verses.")

    print("Loading full LXX Rahlfs 1935 corpus (623,693 words)...")
    lxx_all, esth_adds = load_lxx_all()
    print(f"  -> {len(lxx_all):,} LXX verses loaded (Esther Additions: {sum(len(v) for v in esth_adds.values())} verses).")

    print("Building 39 OT + 15 Deuterocanon books...")
    ot_results = []
    dc_results = []
    for b in OT_DC_BOOKS:
        st = build_ot_dc_book(b, zh_index, as_index, lxx_all, esth_adds, wlc_all, sseb_all)
        if b[7] == "OT":
            ot_results.append((b, st))
        else:
            dc_results.append((b, st))
    print(f"  -> Built {sum(r['chapters'] for _, r in ot_results)} OT chapters + {sum(r['chapters'] for _, r in dc_results)} DC chapters.")

    print("Building 27 New Testament books...")
    nt_results = []
    for b in NT_BOOKS:
        st = build_nt_book(b, zh_index, as_index, tr_index, sseb_all)
        nt_results.append((b, st))
    print(f"  -> Built {sum(r['chapters'] for _, r in nt_results)} NT chapters.")

    print("Building index.html & about.html...")
    build_index(ot_results, dc_results, nt_results)
    build_about(ot_results, dc_results, nt_results)

    dt = time.time() - t0
    total_html = len(list(DIST.glob("*.html")))
    print(f"DONE in {dt:.2f}s! Generated {total_html:,} HTML pages in {DIST}")


if __name__ == "__main__":
    main()
