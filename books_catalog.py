#!/usr/bin/env python3
"""
Complete 81-Book Catalog for:
  施約瑟官話修訂本 · 希臘文聖經研讀版
  (39 Canonical OT + 15 Deuterocanon + 27 NT = 81 Books, 1,362 Chapters)
"""

# OT & Deuterocanon tuple format:
# (num, id, zh, gr, chapters, lxx_code, wlc_name, testament, group)
# testament: "OT" or "DC"
OT_DC_BOOKS = [
    # 摩西五經 (5)
    (1, "genesis", "創世記", "ΓΕΝΕΣΙΣ", 50, "Gen", "Genesis", "OT", "摩西五經"),
    (2, "exodus", "出埃及記", "ΕΞΟΔΟΣ", 40, "Exod", "Exodus", "OT", "摩西五經"),
    (3, "leviticus", "利未記", "ΛΕΥΙΤΙΚΟΝ", 27, "Lev", "Leviticus", "OT", "摩西五經"),
    (4, "numbers", "民數記", "ΑΡΙΘΜΟΙ", 36, "Num", "Numbers", "OT", "摩西五經"),
    (5, "deuteronomy", "申命記", "ΔΕΥΤΕΡΟΝΟΜΙΟΝ", 34, "Deut", "Deuteronomy", "OT", "摩西五經"),
    # 歷史書 (12)
    (6, "joshua", "約書亞記", "ΙΗΣΟΥΣ ΝΑΥΗ", 24, "JoshB", "Joshua", "OT", "歷史書"),
    (7, "judges", "士師記", "ΚΡΙΤΑΙ", 21, "JudgB", "Judges", "OT", "歷史書"),
    (8, "ruth", "路得記", "ΡΟΥΘ", 4, "Ruth", "Ruth", "OT", "歷史書"),
    (9, "1-samuel", "撒母耳記上", "ΒΑΣΙΛΕΙΩΝ Α", 31, "1Sam", "I Samuel", "OT", "歷史書"),
    (10, "2-samuel", "撒母耳記下", "ΒΑΣΙΛΕΙΩΝ Β", 24, "2Sam", "II Samuel", "OT", "歷史書"),
    (11, "1-kings", "列王紀上", "ΒΑΣΙΛΕΙΩΝ Γ", 22, "1Kgs", "I Kings", "OT", "歷史書"),
    (12, "2-kings", "列王紀下", "ΒΑΣΙΛΕΙΩΝ Δ", 25, "2Kgs", "II Kings", "OT", "歷史書"),
    (13, "1-chronicles", "歷代志上", "ΠΑΡΑΛΕΙΠΟΜΕΝΩΝ Α", 29, "1Chr", "I Chronicles", "OT", "歷史書"),
    (14, "2-chronicles", "歷代志下", "ΠΑΡΑΛΕΙΠΟΜΕΝΩΝ Β", 36, "2Chr", "II Chronicles", "OT", "歷史書"),
    (15, "ezra", "以斯拉記", "ΕΣΔΡΑΣ Β (1–10)", 10, "2Esdr", "Ezra", "OT", "歷史書"),
    (16, "nehemiah", "尼希米記", "ΕΣΔΡΑΣ Β (11–23)", 13, "2Esdr_Neh", "Nehemiah", "OT", "歷史書"),
    (17, "esther", "以斯帖記", "ΕΣΘΗΡ", 10, "Esth", "Esther", "OT", "歷史書"),
    # 詩歌智慧書 (5)
    (18, "job", "約伯記", "ΙΩΒ", 42, "Job", "Job", "OT", "詩歌智慧書"),
    (19, "psalm", "詩篇", "ΨΑΛΜΟΙ", 151, "Ps", "Psalms", "OT", "詩歌智慧書"),
    (20, "proverbs", "箴言", "ΠΑΡΟΙΜΙΑΙ", 31, "Prov", "Proverbs", "OT", "詩歌智慧書"),
    (21, "ecclesiastes", "傳道書", "ΕΚΚΛΗΣΙΑΣΤΗΣ", 12, "Eccl", "Ecclesiastes", "OT", "詩歌智慧書"),
    (22, "song-of-solomon", "雅歌", "ΑΣΜΑ", 8, "Song", "Song of Solomon", "OT", "詩歌智慧書"),
    # 大先知書 (5)
    (23, "isaiah", "以賽亞書", "ΗΣΑΙΑΣ", 66, "Isa", "Isaiah", "OT", "大先知書"),
    (24, "jeremiah", "耶利米書", "ΙΕΡΕΜΙΑΣ", 52, "Jer", "Jeremiah", "OT", "大先知書"),
    (25, "lamentations", "耶利米哀歌", "ΘΡΗΝΟΙ", 5, "Lam", "Lamentations", "OT", "大先知書"),
    (26, "ezekiel", "以西結書", "ΙΕΖΕΚΙΗΛ", 48, "Ezek", "Ezekiel", "OT", "大先知書"),
    (27, "daniel", "但以理書", "ΔΑΝΙΗΛ (Θʹ)", 12, "DanTh", "Daniel", "OT", "大先知書"),
    # 小先知書 (12)
    (28, "hosea", "何西阿書", "ΩΣΗΕ", 14, "Hos", "Hosea", "OT", "小先知書"),
    (29, "joel", "約珥書", "ΙΩΗΛ", 3, "Joel", "Joel", "OT", "小先知書"),
    (30, "amos", "阿摩司書", "ΑΜΩΣ", 9, "Amos", "Amos", "OT", "小先知書"),
    (31, "obadiah", "俄巴底亞書", "ΑΒΔΙΟΥ", 1, "Obad", "Obadiah", "OT", "小先知書"),
    (32, "jonah", "約拿書", "ΙΩΝΑΣ", 4, "Jonah", "Jonah", "OT", "小先知書"),
    (33, "micah", "彌迦書", "ΜΙΧΑΙΑΣ", 7, "Mic", "Micah", "OT", "小先知書"),
    (34, "nahum", "那鴻書", "ΝΑΟΥΜ", 3, "Nah", "Nahum", "OT", "小先知書"),
    (35, "habakkuk", "哈巴谷書", "ΑΜΒΑΚΟΥΜ", 3, "Hab", "Habakkuk", "OT", "小先知書"),
    (36, "zephaniah", "西番雅書", "ΣΟΦΟΝΙΑΣ", 3, "Zeph", "Zephaniah", "OT", "小先知書"),
    (37, "haggai", "哈該書", "ΑΓΓΑΙΟΣ", 2, "Hag", "Haggai", "OT", "小先知書"),
    (38, "zechariah", "撒迦利亞書", "ΖΑΧΑΡΙΑΣ", 14, "Zech", "Zechariah", "OT", "小先知書"),
    (39, "malachi", "瑪拉基書", "ΜΑΛΑΧΙΑΣ", 4, "Mal", "Malachi", "OT", "小先知書"),
    # 次經／旁經 (15)
    (40, "1-maccabees", "馬加比一書", "ΜΑΚΚΑΒΑΙΩΝ Α", 16, "1Macc", None, "DC", "次經／旁經"),
    (41, "2-maccabees", "馬加比二書", "ΜΑΚΚΑΒΑΙΩΝ Β", 15, "2Macc", None, "DC", "次經／旁經"),
    (42, "tobit", "多比傳", "ΤΩΒΙΤ", 14, "TobBA", None, "DC", "次經／旁經"),
    (43, "judith", "猶滴傳", "ΙΟΥΔΙΘ", 16, "Jdt", None, "DC", "次經／旁經"),
    (44, "sirach", "便西拉智訓", "ΣΟΦΙΑ ΣΕΙΡΑΧ", 51, "Sir", None, "DC", "次經／旁經"),
    (45, "wisdom", "所羅門智訓", "ΣΟΦΙΑ ΣΑΛΩΜΩΝΟΣ", 19, "Wis", None, "DC", "次經／旁經"),
    (46, "1-esdras", "以斯拉續篇上", "ΕΣΔΡΑΣ Α", 9, "1Esdr", None, "DC", "次經／旁經"),
    (47, "2-esdras", "以斯拉續篇下", "IV ESDRAS (LATIN)", 16, None, None, "DC", "次經／旁經"),
    (48, "baruch", "巴錄書", "ΒΑΡΟΥΧ", 5, "Bar", None, "DC", "次經／旁經"),
    (49, "epistle-of-jeremiah", "耶利米書信", "ΕΠΙΣΤΟΛΗ ΙΕΡΕΜΙΟΥ", 1, "EpJer", None, "DC", "次經／旁經"),
    (50, "prayer-of-manasseh", "瑪拿西禱言", "ΠΡΟΣΕΥΧΗ ΜΑΝΑΣΣΗ (ΩΔΑΙ 12)", 1, "Odes12", None, "DC", "次經／旁經"),
    (51, "song-of-three-children", "三童歌", "ΔΑΝΙΗΛ 3:24–90 (Θʹ)", 1, "DanTh3Add", None, "DC", "次經／旁經"),
    (52, "susanna", "蘇撒拿傳", "ΣΟΥΣΑΝΝΑ (Θʹ)", 1, "SusTh", None, "DC", "次經／旁經"),
    (53, "bel-and-the-dragon", "比勒與大龍", "ΒΗΛ ΚΑΙ ΔΡΑΚΩΝ (Θʹ)", 1, "BelTh", None, "DC", "次經／旁經"),
    (54, "additions-to-esther", "以斯帖補編", "ΠΡΟΣΘΗΚΑΙ ΕΣΘΗΡ (A–F)", 6, "EsthAdd", None, "DC", "次經／旁經"),
]

# NT tuple format:
# (num, id, zh, gr, chapters, morph_file, app_file, tr_name, group)
NT_BOOKS = [
    (55, "matthew", "馬太福音", "ΚΑΤΑ ΜΑΘΘΑΙΟΝ", 28, "61-Mt-morphgnt.txt", "Matt.txt", "Matthew", "四福音書"),
    (56, "mark", "馬可福音", "ΚΑΤΑ ΜΑΡΚΟΝ", 16, "62-Mk-morphgnt.txt", "Mark.txt", "Mark", "四福音書"),
    (57, "luke", "路加福音", "ΚΑΤΑ ΛΟΥΚΑΝ", 24, "63-Lk-morphgnt.txt", "Luke.txt", "Luke", "四福音書"),
    (58, "john", "約翰福音", "ΚΑΤΑ ΙΩΑΝΝΗΝ", 21, "64-Jn-morphgnt.txt", "John.txt", "John", "四福音書"),
    (59, "acts", "使徒行傳", "ΠΡΑΞΕΙΣ ΑΠΟΣΤΟΛΩΝ", 28, "65-Ac-morphgnt.txt", "Acts.txt", "Acts", "歷史書"),
    (60, "romans", "羅馬書", "ΠΡΟΣ ΡΩΜΑΙΟΥΣ", 16, "66-Ro-morphgnt.txt", "Rom.txt", "Romans", "保羅書信"),
    (61, "1-corinthians", "哥林多前書", "ΠΡΟΣ ΚΟΡΙΝΘΙΟΥΣ Α", 16, "67-1Co-morphgnt.txt", "1Cor.txt", "I Corinthians", "保羅書信"),
    (62, "2-corinthians", "哥林多後書", "ΠΡΟΣ ΚΟΡΙΝΘΙΟΥΣ Β", 13, "68-2Co-morphgnt.txt", "2Cor.txt", "II Corinthians", "保羅書信"),
    (63, "galatians", "加拉太書", "ΠΡΟΣ ΓΑΛΑΤΑΣ", 6, "69-Ga-morphgnt.txt", "Gal.txt", "Galatians", "保羅書信"),
    (64, "ephesians", "以弗所書", "ΠΡΟΣ ΕΦΕΣΙΟΥΣ", 6, "70-Eph-morphgnt.txt", "Eph.txt", "Ephesians", "保羅書信"),
    (65, "philippians", "腓立比書", "ΠΡΟΣ ΦΙΛΙΠΠΗΣΙΟΥΣ", 4, "71-Php-morphgnt.txt", "Phil.txt", "Philippians", "保羅書信"),
    (66, "colossians", "歌羅西書", "ΠΡΟΣ ΚΟΛΟΣΣΑΕΙΣ", 4, "72-Col-morphgnt.txt", "Col.txt", "Colossians", "保羅書信"),
    (67, "1-thessalonians", "帖撒羅尼迦前書", "ΠΡΟΣ ΘΕΣΣΑΛΟΝΙΚΕΙΣ Α", 5, "73-1Th-morphgnt.txt", "1Thess.txt", "I Thessalonians", "保羅書信"),
    (68, "2-thessalonians", "帖撒羅尼迦後書", "ΠΡΟΣ ΘΕΣΣΑΛΟΝΙΚΕΙΣ Β", 3, "74-2Th-morphgnt.txt", "2Thess.txt", "II Thessalonians", "保羅書信"),
    (69, "1-timothy", "提摩太前書", "ΠΡΟΣ ΤΙΜΟΘΕΟΝ Α", 6, "75-1Ti-morphgnt.txt", "1Tim.txt", "I Timothy", "保羅書信"),
    (70, "2-timothy", "提摩太後書", "ΠΡΟΣ ΤΙΜΟΘΕΟΝ Β", 4, "76-2Ti-morphgnt.txt", "2Tim.txt", "II Timothy", "保羅書信"),
    (71, "titus", "提多書", "ΠΡΟΣ ΤΙΤΟΝ", 3, "77-Tit-morphgnt.txt", "Titus.txt", "Titus", "保羅書信"),
    (72, "philemon", "腓利門書", "ΠΡΟΣ ΦΙΛΗΜΟΝΑ", 1, "78-Phm-morphgnt.txt", "Phlm.txt", "Philemon", "保羅書信"),
    (73, "hebrews", "希伯來書", "ΠΡΟΣ ΕΒΡΑΙΟΥΣ", 13, "79-Heb-morphgnt.txt", "Heb.txt", "Hebrews", "大公書信"),
    (74, "james", "雅各書", "ΙΑΚΩΒΟΥ", 5, "80-Jas-morphgnt.txt", "Jas.txt", "James", "大公書信"),
    (75, "1-peter", "彼得前書", "ΠΕΤΡΟΥ Α", 5, "81-1Pe-morphgnt.txt", "1Pet.txt", "I Peter", "大公書信"),
    (76, "2-peter", "彼得後書", "ΠΕΤΡΟΥ Β", 3, "82-2Pe-morphgnt.txt", "2Pet.txt", "II Peter", "大公書信"),
    (77, "1-john", "約翰一書", "ΙΩΑΝΝΟΥ Α", 5, "83-1Jn-morphgnt.txt", "1John.txt", "I John", "大公書信"),
    (78, "2-john", "約翰二書", "ΙΩΑΝΝΟΥ Β", 1, "84-2Jn-morphgnt.txt", "2John.txt", "II John", "大公書信"),
    (79, "3-john", "約翰三書", "ΙΩΑΝΝΟΥ Γ", 1, "85-3Jn-morphgnt.txt", "3John.txt", "III John", "大公書信"),
    (80, "jude", "猶大書", "ΙΟΥΔΑ", 1, "86-Jud-morphgnt.txt", "Jude.txt", "Jude", "大公書信"),
    (81, "revelation", "啟示錄", "ΑΠΟΚΑΛΥΨΙΣ ΙΩΑΝΝΟΥ", 22, "87-Re-morphgnt.txt", "Rev.txt", "Revelation of John", "啟示書"),
]
