import html
#!/usr/bin/env python3
"""
Shared parsing, decoding, and lexicon utilities for the Chinese–Greek Bible Site.
"""
import ctypes
import re
import unicodedata
import xml.etree.ElementTree as ET
from pathlib import Path

# macOS CoreFoundation native Simplified -> Traditional Chinese converter
_CF = ctypes.CDLL('/System/Library/Frameworks/CoreFoundation.framework/CoreFoundation')
_CF.CFStringCreateWithCString.restype = ctypes.c_void_p
_CF.CFStringCreateWithCString.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_uint32]
_CF.CFStringCreateMutableCopy.restype = ctypes.c_void_p
_CF.CFStringCreateMutableCopy.argtypes = [ctypes.c_void_p, ctypes.c_long, ctypes.c_void_p]
_CF.CFStringTransform.restype = ctypes.c_bool
_CF.CFStringTransform.argtypes = [ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_bool]
_CF.CFStringGetLength.restype = ctypes.c_long
_CF.CFStringGetLength.argtypes = [ctypes.c_void_p]
_CF.CFStringGetMaximumSizeForEncoding.restype = ctypes.c_long
_CF.CFStringGetMaximumSizeForEncoding.argtypes = [ctypes.c_long, ctypes.c_uint32]
_CF.CFStringGetCString.restype = ctypes.c_bool
_CF.CFStringGetCString.argtypes = [ctypes.c_void_p, ctypes.c_char_p, ctypes.c_long, ctypes.c_uint32]
_CF.CFRelease.argtypes = [ctypes.c_void_p]

_UTF8 = 0x08000100
_S2T_TRANSFORM = _CF.CFStringCreateWithCString(None, b'Simplified-Traditional', _UTF8)

_TRAD_POSTFIX = (
    # 餘 / 余
    ('余下', '餘下'), ('其余', '其餘'), ('剩余', '剩餘'), ('余年', '餘年'),
    ('余剩', '餘剩'), ('余民', '餘民'), ('有余', '有餘'), ('盈余', '盈餘'), ('余數', '餘數'),
    # 裡 / 里（處所方位）
    ('</u>里', '</u>裡'),
    ('殿里', '殿裡'), ('帳幕里', '帳幕裡'), ('火里', '火裡'), ('水里', '水裡'),
    ('野里', '野裡'), ('雲里', '雲裡'), ('血里', '血裡'), ('夢里', '夢裡'),
    ('睡里', '睡裡'), ('海里', '海裡'), ('腹里', '腹裡'), ('城里', '城裡'),
    ('屋里', '屋裡'), ('房里', '房裡'), ('園里', '園裡'), ('心里', '心裡'),
    ('手里', '手裡'), ('口里', '口裡'), ('眼里', '眼裡'), ('耳里', '耳裡'),
    ('方舟里', '方舟裡'), ('地里', '地裡'), ('田里', '田裡'), ('山里', '山裡'),
    ('那里', '那裡'), ('这里', '這裡'), ('哪里', '哪裡'), ('夜里', '夜裡'),
    ('暗里', '暗裡'),
    # 麵 / 面
    ('細面', '細麵'), ('白面', '白麵'), ('大麥面', '大麥麵'), ('小麥面', '小麥麵'),
    ('四麵包', '四面包'), ('外麵包', '外面包'), ('地麵', '地面'), ('海麵', '海面'),
    ('水麵', '水面'), ('臉麵', '臉面'), ('顏麵', '顏面'), ('麵前', '面前'),
    # 發 / 髮
    ('一髮命', '一發命'), ('一髮聲', '一發聲'), ('一髮怒', '一發怒'), ('頭髮光', '頭發光'),
    ('髮命', '發命'), ('髮聲', '發聲'), ('髮怒', '發怒'), ('髮光', '發光'),
    ('髮熱', '發熱'), ('髮言', '發言'), ('髮生', '發生'), ('髮出', '發出'),
    ('髮現', '發現'), ('髮誓', '發誓'),
    ('剃發', '剃髮'), ('剪發', '剪髮'), ('頭發', '頭髮'), ('白發', '白髮'),
    ('黑發', '黑髮'), ('長發', '長髮'), ('毛發', '毛髮'), ('披發', '披髮'),
    # 隻 / 只
    ('隻是', '只是'), ('隻有', '只有'), ('隻管', '只管'), ('隻得', '只得'),
    ('隻能', '只能'), ('隻見', '只見'), ('隻留', '只留'), ('隻剩', '只剩'),
    ('隻怕', '只怕'), ('隻須', '只須'),
    ('兩只手', '兩隻手'), ('那只手', '那隻手'), ('兩只腳', '兩隻腳'),
    ('兩只船', '兩隻船'), ('那只船', '那隻船'), ('這只船', '這隻船'), ('一隻船', '一隻船'),
    ('兩只羊', '兩隻羊'), ('那只羊', '那隻羊'), ('這只羊', '這隻羊'), ('幾只羊', '幾隻羊'),
    ('那只牛', '那隻牛'), ('兩只牛', '兩隻牛'), ('一隻', '一隻'),
    # 斗 / 鬥、穀 / 谷、歷 / 曆、復 / 複、云 / 雲、繫 / 系
    ('升鬥', '升斗'), ('量谷', '量穀'), ('五谷', '五穀'), ('禾谷', '禾穀'),
    ('山穀', '山谷'), ('幽穀', '幽谷'), ('深穀', '深谷'), ('死蔭穀', '死蔭谷'),
    ('來曆', '來歷'), ('經曆', '經歷'), ('重復', '重複'), ('報複', '報復'),
    ('恢複', '恢復'), ('答複', '答復'), ('複活', '復活'), ('複興', '復興'),
    ('雲雲', '云云'), ('經雲', '經云'), ('詩雲', '詩云'),
    ('系戀', '繫戀'), ('關系', '關係'), ('聯系', '聯繫'),
    ('開辟', '開闢'), ('王後', '王后'), ('皇後', '皇后'), ('太後', '太后'),
    # 舍 / 捨、了 / 瞭、麼 / 幺、處所「裡」與量詞「隻」
    ('捨下', '舍下'), ('捨客勒', '舍客勒'),
    ('洞里', '洞裡'), ('瓶里', '瓶裡'), ('駱駝里', '駱駝裡'), ('樹里', '樹裡'),
    ('井里', '井裡'), ('坑里', '坑裡'), ('袋里', '袋裡'), ('杯里', '杯裡'), ('鍋里', '鍋裡'),
    ('罪惡里', '罪惡裡'), ('倉里', '倉裡'), ('腰系', '腰繫'),
    ('窗戶里', '窗戶裡'), ('羊群里', '羊群裡'), ('兩只肥', '兩隻肥'),
    ('谷酒', '穀酒'), ('嘉谷', '嘉穀'), ('暗黑里', '暗黑裡'),
    ('再咸', '再鹹'), ('鬥底下', '斗底下'), ('誡命里', '誡命裡'),
    ('公堂里', '公堂裡'), ('地獄里', '地獄裡'), ('惡里', '惡裡'),
    ('水槽里', '水槽裡'), ('會堂里', '會堂裡'), ('屋子里', '屋子裡'), ('爐里', '爐裡'),
    ('荊棘里', '荊棘裡'), ('蒺藜里', '蒺藜裡'), ('墳墓里', '墳墓裡'), ('豬群里', '豬群裡'),
    ('小子里', '小子裡'), ('監里', '監裡'), ('王宮里', '王宮裡'), ('天國里', '天國裡'), ('他後名', '他后名'),
    ('紅線系', '紅線繫'), ('房子里', '房子裡'), ('好土里', '好土裡'), ('麥子里', '麥子裡'),
    ('三斗面里', '三斗麵裡'), ('面酵', '麵酵'), ('面就都發', '麵就都發'),
    ('罪里', '罪裡'), ('的國里', '的國裡'), ('器皿里', '器皿裡'), ('火窯里', '火窯裡'),
    ('庫里', '庫裡'), ('盤子里', '盤子裡'), ('村子里', '村子裡'),
    ('筐子里', '筐子裡'), ('這國里', '這國裡'), ('茅廁里', '茅廁裡'),
    ('先知里', '先知裡'), ('他國里', '他國裡'),
    ('行囊里', '行囊裡'), ('宮里', '宮裡'),
    ('你國里', '你國裡'), ('我國里', '我國裡'),
    ('系在', '繫在'), ('殿宇里', '殿宇裡'),
    ('蘆葦里', '蘆葦裡'), ('婦人里', '婦人裡'), ('砂土里', '砂土裡'), ('患難里', '患難裡'), ('鄰捨', '鄰舍'),
    ('門徒里', '門徒裡'), ('父國里', '父國裡'), ('院子里', '院子裡'),
    ('揉面盆里', '揉麵盆裡'), ('牲畜里', '牲畜裡'), ('里衣', '裡衣'), ('醋里', '醋裡'),
    ('國里', '國裡'), ('綿羊里', '綿羊裡'), ('山羊里', '山羊裡'), ('腰間系', '腰間繫'),
    ('盆里', '盆裡'), ('生面', '生麵'), ('摶面', '摶麵'), ('月里', '月裡'),
    ('日里', '日裡'), ('谷實', '穀實'), ('種里', '種裡'), ('陰涼里', '陰涼裡'), ('船里', '船裡'),
    ('石里', '石裡'), ('腰帶里', '腰帶裡'),
    ('百谷', '百穀'), ('網里', '網裡'), ('櫃里', '櫃裡'), ('櫃子里', '櫃子裡'), ('座、乾', '座、幹'),
    ('所余', '所餘'), ('各余', '各餘'), ('鬥紋', '斗紋'), ('系住', '繫住'), ('胸牌里', '胸牌裡'), ('眼睛里', '眼睛裡'),
    ('系上', '繫上'), ('用以系', '用以繫'), ('腰里系', '腰裡繫'), ('蓋髒', '蓋臟'), ('惟髒', '惟臟'), ('髒上', '臟上'), ('與髒', '與臟'), ('腿，髒', '腿，臟'), ('洗淨髒', '洗淨臟'), ('將髒與腿', '將臟與腿'),
    ('兩只未', '兩隻未'), ('獻面', '獻麵'), ('和油的面', '和油的麵'), ('用面與油', '用麵與油'), ('剩下的面', '剩下的麵'), ('取面和油', '取麵和油'), ('新谷', '新穀'),
    ('會幕里', '會幕裡'), ('聖所里', '聖所裡'), ('湖里', '湖裡'), ('榮光里', '榮光裡'), ('個人里', '個人裡'), ('杯盤里', '杯盤裡'), ('眾人里', '眾人裡'), ('使徒里', '使徒裡'),
    ('營里', '營裡'), ('石穴里', '石穴裡'), ('網羅里', '網羅裡'), ('亞捨拉', '亞舍拉'),
    ('母胎里', '母胎裡'), ('馬槽里', '馬槽裡'), ('親友里', '親友裡'), ('兩只斑鳩', '兩隻斑鳩'), ('兩只雛鴿', '兩隻雛鴿'),
    ('家鄉里', '家鄉裡'), ('百姓里', '百姓裡'), ('身子里', '身子裡'),
    ('那只公', '那隻公'), ('兩只公', '兩隻公'), ('這只公', '這隻公'),
    ('天明瞭', '天明了'), ('黎明瞭', '黎明了'), ('顯明瞭', '顯明了'),
    ('辨明瞭', '辨明了'), ('證明瞭', '證明了'), ('分明瞭', '分明了'),
    ('講明瞭', '講明了'), ('探明瞭', '探明了'),
    ('幺？', '麼？'), ('幺，', '麼，'), ('幺。', '麼。'), ('幺；', '麼；'),
    ('幺！', '麼！'), ('幺」', '麼」'), ('幺”', '麼”'),
    ('須間', '鬚間'), ('須上', '鬚上'), ('剃須', '剃鬚'), ('頭上的發', '頭上的髮'), ('取兩只', '取兩隻'), ('那只活鳥', '那隻活鳥'), ('羊羔兩只', '羊羔兩隻'), ('發須', '髮鬚'), ('左掌里', '左掌裡'), ('掌中里', '掌中裡'), ('糞里', '糞裡'),
    ('香面', '香麵'), ('那只活', '那隻活'), ('火焰里', '火焰裡'),
    ('升、鬥', '升、斗'),
    ('新面', '新麵'), ('山羊兩只', '山羊兩隻'), ('公會里', '公會裡'), ('監牢里', '監牢裡'), ('在死人里', '在死人裡'), ('每餅用面', '每餅用麵'), ('第十只', '第十隻'), ('何乾', '何干'), ('髮芽', '發芽'),
)


def to_trad(s: str) -> str:
    """Converts any Simplified Chinese characters in s to Traditional Chinese using macOS ICU."""
    if not s:
        return s
    src = _CF.CFStringCreateWithCString(None, s.encode('utf-8'), _UTF8)
    if not src:
        return s
    mut = _CF.CFStringCreateMutableCopy(None, 0, src)
    _CF.CFRelease(src)
    _CF.CFStringTransform(mut, None, _S2T_TRANSFORM, False)
    n = _CF.CFStringGetLength(mut)
    buf_len = _CF.CFStringGetMaximumSizeForEncoding(n, _UTF8) + 1
    buf = ctypes.create_string_buffer(buf_len)
    _CF.CFStringGetCString(mut, buf, buf_len, _UTF8)
    _CF.CFRelease(mut)
    out = buf.value.decode('utf-8')
    for a, b in _TRAD_POSTFIX:
        if a in out:
            out = out.replace(a, b)
    return out


# MorphGNT (NT) decoders (Traditional Chinese)
NT_POS_MAP = {
    'A-': '形容詞', 'C-': '連詞', 'D-': '副詞', 'I-': '感嘆詞',
    'N-': '名詞', 'P-': '介詞', 'RA': '定冠詞', 'RD': '指示代詞',
    'RI': '疑問/不定代詞', 'RP': '人稱代詞', 'RR': '關係代詞',
    'V-': '動詞', 'X-': '小品詞'
}
PERSON_MAP = {'1': '第一人稱', '2': '第二人稱', '3': '第三人稱'}
TENSE_MAP = {'P': '現在時', 'I': '未完成過去時', 'F': '將來時', 'A': '不定過去時', 'X': '完成時', 'Y': '過去完成時'}
VOICE_MAP = {'A': '主動態', 'M': '關身態', 'P': '被動態'}
MOOD_MAP = {'I': '直說語氣', 'D': '命令語氣', 'S': '假設語氣', 'O': '祈願語氣', 'N': '不定式', 'P': '分詞'}
CASE_MAP = {'N': '主格', 'G': '屬格', 'D': '與格', 'A': '賓格', 'V': '呼格'}
NUM_MAP = {'S': '單數', 'P': '複數'}
GEN_MAP = {'M': '陽性', 'F': '陰性', 'N': '中性'}
DEG_MAP = {'C': '比較級', 'S': '最高級'}

OT_POS_MAP = {
    'A': '形容詞', 'C': '連詞', 'D': '副詞', 'I': '感嘆詞',
    'N': '名詞', 'P': '介詞', 'RA': '定冠詞', 'RD': '指示代詞',
    'RI': '疑問/不定代詞', 'RP': '人稱代詞', 'RR': '關係代詞',
    'V': '動詞', 'X': '小品詞', 'M': '數詞'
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
    # Convert any Simplified Chinese in source text to Traditional Chinese during processing
    raw = to_trad(raw)

    # Extract footnotes [^id]: ... (both standalone lines AND inline-concatenated definitions)
    footnotes = []
    fn_map = {}
    def_rx = re.compile(r'\[\^([^\]]+)\]:\s*(.*?)(?=\[\^[^\]]+\]:|\Z)', flags=re.S)
    body_lines = []
    for line in raw.splitlines():
        st = line.strip()
        # Standalone footnote line (may contain multiple [^id]: ... concatenated)
        if re.match(r'^\[\^[^\]]+\]:', st):
            for m_fn in def_rx.finditer(st):
                fid = m_fn.group(1).strip()
                ftxt = m_fn.group(2).strip()
                if ftxt:
                    fn_map[fid] = ftxt
        elif ']:' in line and '[^' in line:
            # Inline footnote definitions appended at the end of a verse line
            m_first = re.search(r'\[\^[^\]]+\]:', line)
            if m_first:
                body_lines.append(line[:m_first.start()].rstrip())
                tail = line[m_first.start():]
                for m_fn in def_rx.finditer(tail):
                    fid = m_fn.group(1).strip()
                    ftxt = m_fn.group(2).strip()
                    if ftxt:
                        fn_map[fid] = ftxt
            else:
                body_lines.append(line)
        else:
            body_lines.append(line)

    # Map footnote IDs to clean display numbers (keep pure digits, number alphanumeric sequentially)
    fn_num_map = {}
    next_fn_num = 1
    for fid in fn_map:
        if fid.isdigit():
            fn_num_map[fid] = int(fid)
            if int(fid) >= next_fn_num:
                next_fn_num = int(fid) + 1
    for fid, ftxt in fn_map.items():
        if fid not in fn_num_map:
            fn_num_map[fid] = next_fn_num
            next_fn_num += 1
        footnotes.append({'id': fn_num_map[fid], 'text': ftxt})
    footnotes.sort(key=lambda x: x['id'])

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
            # Convert [^id] into hoverable <sup class="orig-fn">[註N]</sup>
            def repl_fn(m):
                raw_id = m.group(1).strip()
                disp_id = fn_num_map.get(raw_id)
                if disp_id is None:
                    nonlocal next_fn_num
                    disp_id = int(raw_id) if raw_id.isdigit() else next_fn_num
                    if disp_id >= next_fn_num:
                        next_fn_num = disp_id + 1
                    fn_num_map[raw_id] = disp_id
                ft = html.escape(fn_map.get(raw_id, ''), quote=True)
                return f'<button type="button" class="orig-fn" data-fn-id="{disp_id}" data-fn="{ft}" aria-label="查看原註 {disp_id}">[註{disp_id}]</button>'
            vtxt = re.sub(r'\[\^([^\]]+)\]', repl_fn, vtxt)
            verses[vn] = vtxt.strip()

    return {
        'verses': verses,
        'headings': headings,
        'footnotes': footnotes,
        'latin_incipit': latin_incipit,
    }
