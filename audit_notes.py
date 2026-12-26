#!/usr/bin/env python3
"""
Automated Audit & Review Tool (覆盤檢查腳本) for Bible Study Notes:
  Scans all notes/{book_id}-{ch}.json files and validates against:
  1. JSON schema, valid verse numbers, and strict 4-tag allowlist (別譯/文法/異文/背景)
  2. Unmatched quotes/brackets, stray Markdown syntax, and common Simplified Chinese leaks
  3. Greek token grounding against chapter LXX/SBLGNT/TR primary text (normalized)
  4. Hebrew consonant-skeleton grounding against chapter WLC primary text (OT)
  5. Compiled HTML sync check (dist/{book_id}-{ch}.html note-item count == JSON count)
  Outputs summary to stdout and saves detailed report to notes/.audit_report.json.
"""
import html as html_lib
import json
import re
import sys
import unicodedata
from pathlib import Path

from books_catalog import NT_BOOKS, OT_DC_BOOKS

ROOT = Path(__file__).resolve().parent
NOTES_DIR = ROOT / "notes"
DIST_DIR = ROOT / "dist"
VENDOR = ROOT / "vendor" / "vendor_bundle"
REPORT_PATH = NOTES_DIR / ".audit_report.json"

VALID_TAGS = {"別譯", "文法", "異文", "背景"}

# High-confidence Simplified-only characters that should not appear in Traditional Chinese notes
SIMPLIFIED_CHARS = set(
    "为说经这们来对后与异译书语节献亚隐义记号灭绝归万国众号称读"
    "问应见观现发复变乱传扬筑墙门开关闭进出动动物类飞鸟兽虫鱼"
    "选拣爱忧欢乐气灵圣神礼仪祷告赞美赐福咒诅惩罚罪恶悔改"
)
# Exclude characters that are identical in Traditional Chinese
IDENTICAL_TRAD = set("天地人山水中大上下左右前後南北東西日月年歲時日")
SIMPLIFIED_ONLY = set(
    "为说经这们来对异译书语节献亚隐义记号灭绝归万国众称读"
    "问应见观现发复变乱传扬筑墙门开闭进动类飞鸟兽虫鱼"
    "选爱忧欢气灵圣礼仪祷赞赐诅罚恶"
)

# High-confidence 1-to-many Simplified -> Traditional conversion errors
S2T_ERROR_RX = re.compile("|".join([
    r"(?:王|皇|太|母)後",
    r"(?:以|之|然|隨|背|身|今|死|事|其|前|最|往|從|此)后",
    r"后(?:來|裔|代|世|面|頭|邊|背|悔|生|人|日|半)",
    r"(?:地|海|水|臉|顏|四|外|前|後|對|當)麵",
    r"(?:無酵|細|白|大麥|小麥)面(?!前|對)",
    r"(?:山|幽|深|溪|死蔭)穀",
    r"(?:五|禾|麥|量)谷",
    r"(?:殿|帳幕|火|水|野|雲|血|夢|睡|海|腹|城|屋|房|園|心|手|口|眼|耳|方舟|田|那|這|哪|夜|暗)里",
    r"隻(?:是|有|管|得|能|見|留|剩|怕|須)",
    r"(?:兩|那|這|幾)只(?:手|船|羊|牛|鳥|鴿|鴉|眼|耳|腳)",
    r"(?:頭|白|黑|長|毛|剃|剪|披)發",
    r"髮(?:命|聲|怒|光|生|出|現|誓|問|言|兵|熱|抖|顫)",
    r"(?:有|其|剩|多|寬|豐|結|盈)余",
    r"余(?:下|民|年|剩|生|數|孽|黨)",
    r"複(?:活|興|仇|原|歸|回|返|蘇|位|起|得|見|燃)",
    r"(?:報|答|恢|收|反|回)複",
    r"重復",
    r"升鬥",
    r"雲雲|經雲|詩雲",
    r"來曆|經曆",
    r"(?:關|聯)系|系戀",
    r"開辟",
    r"捨下|捨客勒",
    r"(?:洞|瓶|駱駝|樹|井|坑|袋|杯|鍋|罪惡|倉|窗戶|羊群|暗黑|誡命|公堂|地獄|惡|水槽|會堂|屋子|爐|荊棘|蒺藜|墳墓|豬群)里",
    r"兩只肥|谷酒|嘉谷|再咸|鬥底下",
    r"腰系",
    r"(?:那|兩|這)只公",
    r"(?:天|黎|顯|辨|證|分|講|探)明瞭",
    r"幺(?=[？?，,、。！!；;：:」』”’])",
]))


def strip_greek_diacritics(s: str) -> str:
    nfd = unicodedata.normalize("NFD", s.lower())
    out = "".join(ch for ch in nfd if unicodedata.category(ch) != "Mn")
    return out.replace("ς", "σ")


def extract_greek_words(text: str) -> list:
    # Match Greek & Extended Greek word tokens (min length 2)
    return re.findall(r"[\u0370-\u03ff\u1f00-\u1fff]{2,}", text)


def strip_hebrew_niqqud(s: str) -> str:
    # Keep only Hebrew base consonants U+05D0..U+05EA
    return "".join(ch for ch in s if "\u05d0" <= ch <= "\u05ea")


def extract_hebrew_words(text: str) -> list:
    raw = re.findall(r"[\u0590-\u05ff]+", text)
    words = []
    for w in raw:
        c = strip_hebrew_niqqud(w)
        if len(c) >= 2:
            words.append((w, c))
    return words


def parse_dist_chapter(html_path: Path):
    """Extracts per-verse Greek words, Hebrew words, Chinese text, and rendered note-item count from dist HTML."""
    s = html_path.read_text(encoding="utf-8")
    verses = {}
    all_gr = set()
    all_he = set()

    # Split by <article class="verse-block" id="vN">
    parts = re.split(r'<article class="verse-block" id="v(\d+)">', s)
    for i in range(1, len(parts), 2):
        vn = parts[i]
        block = parts[i + 1].split("</article>", 1)[0]

        zh_m = re.search(r'<span class="zh-text">(.*?)</span>', block, re.S)
        zh_text = html_lib.unescape(re.sub(r"<[^>]+>", "", zh_m.group(1))) if zh_m else ""

        gr_tokens = set()
        for wm in re.finditer(r'class="gr-word"[^>]*data-l="([^"]*)"[^>]*>([^<]+)</button>', block):
            lemma, surf = html_lib.unescape(wm.group(1)), html_lib.unescape(wm.group(2))
            for tok in (lemma, surf):
                for gw in extract_greek_words(tok):
                    ng = strip_greek_diacritics(gw)
                    gr_tokens.add(ng)
                    all_gr.add(ng)
        # Also include TR and apparatus Greek text in this verse
        for am in re.finditer(r'lang="grc"[^>]*>(.*?)</(?:li|p)>', block, re.S):
            plain = html_lib.unescape(re.sub(r"<[^>]+>", " ", am.group(1)))
            for gw in extract_greek_words(plain):
                ng = strip_greek_diacritics(gw)
                gr_tokens.add(ng)
                all_gr.add(ng)

        he_tokens = set()
        for hm in re.finditer(r'class="hebrew-line"[^>]*>(.*?)</p>', block, re.S):
            plain = html_lib.unescape(re.sub(r"<[^>]+>", " ", hm.group(1)))
            for _, cons in extract_hebrew_words(plain):
                he_tokens.add(cons)
                all_he.add(cons)

        verses[vn] = {
            "zh": zh_text,
            "gr": gr_tokens,
            "he": he_tokens,
        }

    note_items_html = s.count('class="note-item"')
    return verses, all_gr, all_he, note_items_html


def check_balanced_punct(text: str) -> list:
    errs = []
    pairs = [("「", "」"), ("『", "』"), ("（", "）"), ("(", ")")]
    for op, cl in pairs:
        if text.count(op) != text.count(cl):
            errs.append(f"括號／引號不配對：{op}({text.count(op)}) vs {cl}({text.count(cl)})")
    return errs


def audit_all():
    book_meta = {}
    for b in OT_DC_BOOKS:
        book_meta[b[1]] = {"zh": b[2], "chapters": b[4], "testament": b[7]}
    for b in NT_BOOKS:
        book_meta[b[1]] = {"zh": b[2], "chapters": b[4], "testament": "NT"}

    note_files = sorted(
        p for p in NOTES_DIR.glob("*.json") if not p.name.startswith(".")
    )

    report = {
        "total_files": len(note_files),
        "passed": 0,
        "warnings": 0,
        "errors": 0,
        "chapters": {},
    }

    for p in note_files:
        stem = p.stem
        m = re.match(r"^(.+)-(\d+)$", stem)
        if not m:
            report["errors"] += 1
            report["chapters"][stem] = {"status": "error", "errors": ["檔名格式不符 {book_id}-{ch}.json"], "warnings": []}
            continue
        book_id, ch = m.group(1), int(m.group(2))
        errs = []
        warns = []

        if book_id not in book_meta:
            errs.append(f"未知書卷 ID：{book_id}")
        elif not (1 <= ch <= book_meta[book_id]["chapters"]):
            errs.append(f"章號超出範圍：{ch}（全卷共 {book_meta[book_id]['chapters']} 章）")

        try:
            data = json.loads(p.read_text(encoding="utf-8"))
        except Exception as e:
            report["errors"] += 1
            report["chapters"][stem] = {"status": "error", "errors": [f"JSON 解析失敗：{e}"], "warnings": []}
            continue

        if not isinstance(data, dict) or not data:
            errs.append("JSON 頂層應為非空物件")

        dist_html = DIST_DIR / f"{stem}.html"
        verses_map, ch_gr, ch_he, html_note_cnt = ({}, set(), set(), -1)
        if not dist_html.exists():
            errs.append(f"缺少已編譯網頁：dist/{stem}.html")
        else:
            verses_map, ch_gr, ch_he, html_note_cnt = parse_dist_chapter(dist_html)

        total_notes = 0
        for vn, items in data.items():
            if not isinstance(items, list) or not items:
                errs.append(f"第 {vn} 節：筆記列表為空或非陣列")
                continue
            if verses_map and vn not in verses_map:
                errs.append(f"第 {vn} 節：此節號不存在於 dist/{stem}.html")

            v_info = verses_map.get(vn, {"zh": "", "gr": set(), "he": set()})
            for idx, item in enumerate(items, 1):
                total_notes += 1
                tag = item.get("tag", "")
                text = item.get("text", "")
                if tag not in VALID_TAGS:
                    errs.append(f"第 {vn} 節第 {idx} 條：無效標籤「{tag}」（須為 別譯/文法/異文/背景）")
                if not isinstance(text, str) or len(text.strip()) < 10:
                    errs.append(f"第 {vn} 節第 {idx} 條：內文過短或為空")
                    continue

                # Check balanced quotes/parens
                for pe in check_balanced_punct(text):
                    errs.append(f"第 {vn} 節第 {idx} 條：{pe}")

                # Check stray Markdown markers
                if "**" in text or re.search(r"(^|\s)##+\s", text):
                    errs.append(f"第 {vn} 節第 {idx} 條：內文殘留 Markdown 標記")

                # Check Simplified Chinese characters
                simp_hits = sorted(set(text) & SIMPLIFIED_ONLY)
                if simp_hits:
                    errs.append(f"第 {vn} 節第 {idx} 條：疑混入簡體字 {''.join(simp_hits)}")

                # Check 1-to-many S2T conversion errors in study note
                s2t_hits = sorted(set(S2T_ERROR_RX.findall(text.replace("第十隻須", "第十隻｜須"))))
                if s2t_hits:
                    errs.append(f"第 {vn} 節第 {idx} 條：疑繁簡轉換誤字 {'、'.join(s2t_hits)}")

                # Check Greek tokens against verse/chapter (informational warning if cross-ref/etymology)
                if verses_map:
                    gr_words = extract_greek_words(text)
                    missing_gr = []
                    for gw in gr_words:
                        ng = strip_greek_diacritics(gw)
                        if ng not in v_info["gr"] and ng not in ch_gr:
                            # Allow stem/prefix overlap (e.g., inflected vs lemma)
                            if not any((ng[:4] == cg[:4] and len(ng) >= 4) for cg in ch_gr):
                                missing_gr.append(gw)
                    if missing_gr:
                        warns.append(f"第 {vn} 節第 {idx} 條（{tag}）：希臘文詞彙未見於本章底檔（可能為跨卷引文或詞源，請覆核）：{', '.join(missing_gr[:6])}")

                    # Check Hebrew tokens (OT only)
                    if book_meta.get(book_id, {}).get("testament") == "OT":
                        he_words = extract_hebrew_words(text)
                        missing_he = []
                        for raw_hw, cons in he_words:
                            if cons not in v_info["he"] and cons not in ch_he:
                                if not any((cons in ch_w or ch_w in cons) for ch_w in ch_he if len(ch_w) >= 2):
                                    missing_he.append(raw_hw)
                        if missing_he:
                            warns.append(f"第 {vn} 節第 {idx} 條（{tag}）：希伯來文詞彙未見於本章 WLC（可能為詞根或異文讀法，請覆核）：{', '.join(missing_he[:5])}")

        # Also audit the chapter's rendered Chinese Bible text for S2T conversion errors & leaked footnote markers
        for v_k, v_inf in verses_map.items():
            zh_t = v_inf.get("zh", "")
            zh_s2t = sorted(set(S2T_ERROR_RX.findall(zh_t.replace("第十隻須", "第十隻｜須"))))
            if zh_s2t:
                errs.append(f"經文第 {v_k} 節：疑繁簡轉換誤字 {'、'.join(zh_s2t)}（請補入 lib_common.py _TRAD_POSTFIX）")
            if "[^" in zh_t:
                leaked = re.findall(r"\[\^[^\]]+\]:?", zh_t)
                errs.append(f"經文第 {v_k} 節：殘留未轉換 Markdown 註腳標記 {'、'.join(leaked[:5])}（請檢查 lib_common.py parse_chinese_md）")

        if html_note_cnt >= 0 and html_note_cnt != total_notes:
            errs.append(f"HTML 編譯不同步：JSON 有 {total_notes} 條，但 dist/{stem}.html 僅渲染 {html_note_cnt} 條（請重跑 build_site.py）")

        status = "error" if errs else ("warning" if warns else "passed")
        if status == "error":
            report["errors"] += 1
        elif status == "warning":
            report["warnings"] += 1
        else:
            report["passed"] += 1

        report["chapters"][stem] = {
            "book_zh": book_meta.get(book_id, {}).get("zh", book_id),
            "chapter": ch,
            "verses": len(data),
            "notes": total_notes,
            "status": status,
            "errors": errs,
            "warnings": warns,
        }

    REPORT_PATH.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")

    print(f"=== 研讀筆記覆盤報告（共 {report['total_files']} 章）===")
    print(f"通過: {report['passed']} | 需人工覆核提醒: {report['warnings']} | 硬性錯誤: {report['errors']}")
    for stem, info in report["chapters"].items():
        mark = "OK" if info["status"] == "passed" else ("WARN" if info["status"] == "warning" else "ERR")
        print(f"  [{mark:4s}] {stem:14s} ({info['verses']:2d}節/{info['notes']:2d}條) | err={len(info['errors'])} warn={len(info['warnings'])}")
        for e in info["errors"]:
            print(f"         [ERR]  {e}")
        for w in info["warnings"]:
            print(f"         [WARN] {w}")

    return 1 if report["errors"] > 0 else 0


if __name__ == "__main__":
    sys.exit(audit_all())
