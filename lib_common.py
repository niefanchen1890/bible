#!/usr/bin/env python3
"""
Shared parsing, decoding, and lexicon utilities for the Chinese–Greek Bible Site.
"""
import re
import unicodedata
import xml.etree.ElementTree as ET
from pathlib import Path

# MorphGNT (NT) decoders
NT_POS_MAP = {
    'A-': '形容词', 'C-': '连词', 'D-': '副词', 'I-': '感叹词',
    'N-': '名词', 'P-': '介词', 'RA': '定冠词', 'RD': '指示代词',
    'RI': '疑问/不定代词', 'RP': '人称代词', 'RR': '关系代词',
    'V-': '动词', 'X-': '小品词'
}
PERSON_MAP = {'1': '第一人称', '2': '第二人称', '3': '第三人称'}
TENSE_MAP = {'P': '现在时', 'I': '未完成过去时', 'F': '将来时', 'A': '不定过去时', 'X': '完成时', 'Y': '过去完成时'}
VOICE_MAP = {'A': '主动态', 'M': '关身态', 'P': '被动态'}
MOOD_MAP = {'I': '直说语气', 'D': '命令语气', 'S': '假设语气', 'O': '祈愿语气', 'N': '不定式', 'P': '分词'}
CASE_MAP = {'N': '主格', 'G': '属格', 'D': '与格', 'A': '宾格', 'V': '呼格'}
NUM_MAP = {'S': '单数', 'P': '复数'}
GEN_MAP = {'M': '阳性', 'F': '阴性', 'N': '中性'}
DEG_MAP = {'C': '比较级', 'S': '最高级'}

OT_POS_MAP = {
    'A': '形容词', 'C': '连词', 'D': '副词', 'I': '感叹词',
    'N': '名词', 'P': '介词', 'RA': '定冠词', 'RD': '指示代词',
    'RI': '疑问/不定代词', 'RP': '人称代词', 'RR': '关系代词',
    'V': '动词', 'X': '小品词', 'M': '数词'
}


def strip_accents(s: str) -> str:
    s = s.replace('-', '').replace('—', '').replace('’', '').replace("'", '').replace('·', '')
    return ''.join(
        c for c in unicodedata.normalize('NFD', s)
        if unicodedata.category(c) != 'Mn'
    ).lower().strip()


def norm_greek_words(s: str):
    s = re.sub(r'[⸀⸁⸂⸃⸄⸅,.;·()\[\]«»—]', ' ', s)
    return [strip_accents(w) for w in s.split() if strip_accents(w)]


def decode_nt_morph(pos: str, p: str) -> str:
    parts = [NT_POS_MAP.get(pos, pos)]
    if len(p) >= 8:
        if p[1] != '-': parts.append(TENSE_MAP.get(p[1], p[1]))
        if p[2] != '-': parts.append(VOICE_MAP.get(p[2], p[2]))
        if p[3] != '-': parts.append(MOOD_MAP.get(p[3], p[3]))
        if p[0] != '-': parts.append(PERSON_MAP.get(p[0], p[0]))
        if p[4] != '-': parts.append(CASE_MAP.get(p[4], p[4]))
        if p[5] != '-': parts.append(NUM_MAP.get(p[5], p[5]))
        if p[6] != '-': parts.append(GEN_MAP.get(p[6], p[6]))
        if p[7] != '-': parts.append(DEG_MAP.get(p[7], p[7]))
    return '·'.join(parts)


def decode_lxx_morph(code: str) -> str:
    parts = code.split('.')
    pos = parts[0]
    res = [OT_POS_MAP.get(pos, pos)]
    if len(parts) < 2 or not parts[1]:
        return '·'.join(res)
    f = parts[1]
    if pos == 'V':
        if len(f) >= 3:
            res.append(TENSE_MAP.get(f[0], f[0]))
            res.append(VOICE_MAP.get(f[1], f[1]))
            res.append(MOOD_MAP.get(f[2], f[2]))
            rest = f[3:]
            if f[2] == 'P' and len(rest) >= 3:
                res.append(CASE_MAP.get(rest[0], rest[0]))
                res.append(NUM_MAP.get(rest[1], rest[1]))
                res.append(GEN_MAP.get(rest[2], rest[2]))
            elif len(rest) >= 2:
                res.append(PERSON_MAP.get(rest[0], rest[0]))
                res.append(NUM_MAP.get(rest[1], rest[1]))
    else:
        if len(f) >= 1 and f[0] in CASE_MAP: res.append(CASE_MAP[f[0]])
        if len(f) >= 2 and f[1] in NUM_MAP: res.append(NUM_MAP[f[1]])
        if len(f) >= 3 and f[2] in GEN_MAP: res.append(GEN_MAP[f[2]])
        if len(f) >= 4 and f[3] in DEG_MAP: res.append(DEG_MAP[f[3]])
    return '·'.join(res)


AS_ALIASES = {
    'Λευίτης': 'Λευείτης',
    'Ναζαρέτ': 'Ναζαρά',
    'Χριστός': 'χριστός',
    'ἀποκρίνομαι': 'ἀπο-κρίνω',
    'Ἠλίας': 'Ἠλείας',
    'Ἰσραηλίτης': 'Ἰσραηλείτης',
    'ῥαββί': 'ῥαββεί',
    'Δαβίδ': 'Δαυίδ',
    'μέ': 'ἐγώ',
    'μου': 'ἐγώ',
    'ἐμοῦ': 'ἐγώ',
    'σοῦ': 'σύ',
    'ἐνώπιος': 'ἐνώπιον',
    'ὥς': 'ὡς',
    'κρείσσων': 'κράτιστος',
}


def load_abbott_smith(xml_path: Path) -> dict:
    ns = {'tei': 'http://www.crosswire.org/2013/TEIOSIS/namespace'}
    as_root = ET.parse(xml_path).getroot()
    as_exact = {}
    as_norm = {}
    for entry in as_root.findall('.//tei:entry', ns):
        orth = entry.find('.//tei:orth', ns)
        if orth is None or not orth.text:
            continue
        raw_head = orth.text.strip()
        glosses = [g.text.strip() for g in entry.findall('.//tei:gloss', ns) if g.text and g.text.strip()]
        sense = entry.find('.//tei:sense', ns)
        excerpt = ''
        if sense is not None:
            excerpt = ' '.join(''.join(sense.itertext()).split())
            if len(excerpt) > 220:
                excerpt = excerpt[:217].rsplit(' ', 1)[0] + '…'
        info = {
            'headword': raw_head,
            'glosses': '; '.join(list(dict.fromkeys(glosses))[:8]),
            'excerpt': excerpt
        }
        clean_head = re.sub(r'\s*\([^)]*\)', '', raw_head)
        first_part = clean_head.split(',')[0].strip()
        exact_key = first_part.replace('-', '').strip()
        if exact_key and exact_key not in as_exact:
            as_exact[exact_key] = info
        nk = strip_accents(first_part)
        if nk and nk not in as_norm:
            as_norm[nk] = info
        if first_part in ('ὁ', 'οὐ'):
            for part in clean_head.split(','):
                ek = part.replace('-', '').strip()
                if ek and ek not in as_exact:
                    as_exact[ek] = info
                pk = strip_accents(part)
                if pk and pk not in as_norm:
                    as_norm[pk] = info
    return {'exact': as_exact, 'norm': as_norm}


def lookup_abbott_smith(as_index: dict, lemma: str):
    key = AS_ALIASES.get(lemma, lemma)
    if 'exact' in as_index:
        hit = as_index['exact'].get(key.replace('-', '').strip())
        if hit:
            return hit
        return as_index['norm'].get(strip_accents(key))
    return as_index.get(strip_accents(key))


def parse_chinese_md(md_path: Path, is_psalm: bool = False) -> dict:
    """
    Parses a chapter Markdown file from 聖經·施約瑟官話譯本修訂版.
    Handles:
      - YAML frontmatter
      - ## <center>...</center> super-headings and ## Pericope headings
      - <sup>N</sup> verse markers OR <ol><li>...</li></ol> list verses
      - [^N] footnote references and [^N]: footnote definitions
      - For Psalms: strips liturgical asterisk ＊ (and <br>＊ -> seamless text)
    Returns:
      {
        "verses": {int: zh_html},
        "headings": {int: {"super": str|None, "title": str|None}},
        "footnotes": [{"id": int, "text": str}],
        "latin_incipit": str|None
      }
    """
    raw = md_path.read_text(encoding='utf-8')
    # Strip YAML frontmatter
    if raw.startswith('---'):
        parts = raw.split('---', 2)
        if len(parts) == 3:
            raw = parts[2]

    # Extract footnotes [^n]: ...
    footnotes = []
    fn_map = {}
    body_lines = []
    for line in raw.splitlines():
        m_fn = re.match(r'^\[\^(\d+)\]:\s*(.+)$', line.strip())
        if m_fn:
            fid = int(m_fn.group(1))
            ftxt = m_fn.group(2).strip()
            footnotes.append({'id': fid, 'text': ftxt})
            fn_map[fid] = ftxt
        else:
            body_lines.append(line)

    body = '\n'.join(body_lines).strip()

    # Check if <ol ...><li> format (e.g. Psalm 23)
    verses = {}
    headings = {}
    latin_incipit = None

    pending_super = None
    pending_title = None

    if '<ol' in body and '<li>' in body:
        # Extract headings & Latin incipit before <ol>
        pre_ol = body.split('<ol', 1)[0]
        for line in pre_ol.splitlines():
            s = line.strip()
            if not s:
                continue
            if s.startswith('##'):
                h = re.sub(r'^#+\s*', '', s).strip()
                if '<center>' in h:
                    pending_super = re.sub(r'</?center>', '', h).strip()
                else:
                    pending_title = h
            elif re.match(r'^[A-Za-z][A-Za-z\s,\.\'\-]+$', s):
                latin_incipit = s

        m_start = re.search(r'<ol[^>]*start=["\']?(\d+)', body)
        vnum = 1 if is_psalm else (int(m_start.group(1)) if m_start else 1)
        start_vnum = vnum
        for m_li in re.finditer(r'<li[^>]*>(.*?)</li>', body, flags=re.S):
            vtxt = m_li.group(1).strip()
            if is_psalm:
                # Strip liturgical asterisk ＊ and preceding <br>
                vtxt = re.sub(r'<br\s*/?>\s*[＊*]\s*', '', vtxt)
                vtxt = re.sub(r'[＊*]\s*', '', vtxt)
                vtxt = re.sub(r'<br\s*/?>\s*', '', vtxt)
            vtxt = re.sub(r'\s+', ' ', vtxt).strip()
            if vnum == start_vnum and (pending_super or pending_title):
                headings[vnum] = {'super': pending_super, 'title': pending_title}
                pending_super = pending_title = None
            verses[vnum] = vtxt
            vnum += 1
    else:
        # Standard <sup>N</sup> OR **CH:V** format
        for line in body.splitlines():
            s = line.strip()
            if not s:
                continue
            if s.startswith('#'):
                # Skip top-level # book/chapter title
                if s.startswith('# ') and not s.startswith('##'):
                    continue
                h = re.sub(r'^#+\s*', '', s).strip()
                h = re.sub(r'^\*\*(.+)\*\*$', r'\1', h).strip()
                if '<center>' in h:
                    pending_super = re.sub(r'</?center>', '', h).strip()
                else:
                    pending_title = h
                continue
            # Check **CH:V** format (e.g. **2:1** ...)
            m_bv = re.match(r'^\*\*\d+:(\d+)\*\*\s*(.+)$', s)
            if m_bv:
                cur_v = int(m_bv.group(1))
                if pending_super or pending_title:
                    headings[cur_v] = {'super': pending_super, 'title': pending_title}
                    pending_super = pending_title = None
                verses[cur_v] = m_bv.group(2).strip()
                continue
            # Split by <sup>N</sup>
            parts = re.split(r'(<sup>\d+</sup>)', s)
            cur_v = None
            for part in parts:
                if not part:
                    continue
                m_sup = re.match(r'^<sup>(\d+)</sup>$', part)
                if m_sup:
                    cur_v = int(m_sup.group(1))
                    if pending_super or pending_title:
                        headings[cur_v] = {'super': pending_super, 'title': pending_title}
                        pending_super = pending_title = None
                    if cur_v not in verses:
                        verses[cur_v] = ''
                else:
                    if cur_v is not None:
                        verses[cur_v] += part
                    elif verses:
                        last_v = max(verses.keys())
                        verses[last_v] += part

        # Clean up verses
        for vn in list(verses.keys()):
            vtxt = verses[vn].strip()
            if is_psalm:
                vtxt = re.sub(r'<br\s*/?>\s*[＊*]\s*', '', vtxt)
                vtxt = re.sub(r'[＊*]\s*', '', vtxt)
                vtxt = re.sub(r'<br\s*/?>\s*', '', vtxt)
            # Convert [^n] into hoverable <sup class="orig-fn">[注n]</sup>
            def repl_fn(m):
                fid = int(m.group(1))
                ft = fn_map.get(fid, '').replace('"', '&quot;')
                return f'<sup class="orig-fn" title="原注：{ft}">[注{fid}]</sup>'
            vtxt = re.sub(r'\[\^(\d+)\]', repl_fn, vtxt)
            verses[vn] = vtxt.strip()

    return {
        'verses': verses,
        'headings': headings,
        'footnotes': footnotes,
        'latin_incipit': latin_incipit,
    }
