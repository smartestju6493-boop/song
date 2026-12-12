"""
LyricFlow AI - Korean Traditional Music Theory (국악 이론 데이터)

Rule data used by the traditional composer:
  - 장단 (jangdan): rhythmic cycles with basic janggu strokes
  - 토리/선법 (tori / mode): scale tones (ascending/descending), final tone,
    and 시김새 (ornaments: 요성 떠는소리, 퇴성 꺾는소리, 앞꾸밈음)
  - The three arrangement variants (정가풍 / 민요풍 / 창작국악)

Sources for the core facts (see README for links):
  - 가곡 16박, 도드리 6박 장구 구음 위치, 각 민속악 장단의 박·소박 구조:
    한국민족문화대백과사전 「장단」
  - 굿거리 기본형 구음 "덩 기덕 쿵 더러러러 쿵 기덕 쿵 더러러러"
  - 중중모리 북 구음 "덩 궁 딱 궁 딱 딱 궁 궁 딱 궁 웅 궁" (판소리 고법)
  - 토리별 구성음·종지음: 한국민족문화대백과사전 「토리」, 「경토리」, 「육자배기토리」
Where a source only describes a cycle in words (e.g. 중모리, 자진모리, 진양,
엇모리), the stroke placement here is a simplified basic form (기본형 단순화).
"""

from typing import Dict, Any, List, Tuple

# ---------------------------------------------------------------------------
# Solfege (movable do) pitch classes
# ---------------------------------------------------------------------------
SOLFEGE_PC = {"do": 0, "re": 2, "mi": 4, "fa": 5, "sol": 7, "la": 9, "si": 11}
SOLFEGE_KO = {"do": "도", "re": "레", "mi": "미", "fa": "파", "sol": "솔", "la": "라", "si": "시"}

# ---------------------------------------------------------------------------
# Janggu strokes (장구 구음) and how they are written as notes
#   쿵 = 북편(궁편, left hand)   -> pitch 41 (GM Low Floor Tom)
#   덕 = 채편(right stick)       -> pitch 37 (GM Side Stick)
#   덩 = 합장단 (both together)   -> 41 + 37
#   기덕 = 겹채 (grace 기 + 덕)
#   더러러 = 채 굴림 (roll)
#   북 = 소리북/큰북 low accent (창작국악 only) -> pitch 36
# ---------------------------------------------------------------------------
STROKE_PITCH = {"쿵": 41, "덕": 37, "북": 36}

# ---------------------------------------------------------------------------
# 장단 (rhythmic cycles)
#   bak:        number of 박 (beats) in one cycle
#   sobak:      subdivisions per 박 (3 = 3소박, 2 = 2소박)
#   bak_units:  optional explicit 소박 count per 박 (엇모리 3+2+2+3)
#   measures:   how many 4-beat measures of the editor grid one cycle occupies
#   eumbo:      how many 음보 (metrical feet) of text are sung per cycle
#   tempo:      (min, max, default) in 박 per minute
#   strokes:    list of (박 number 1-based, 소박 offset, stroke, accent)
# ---------------------------------------------------------------------------
JANGDAN: Dict[str, Dict[str, Any]] = {
    "gagok16": {
        "name": "가곡 16박",
        "family": "정악",
        "bak": 16, "sobak": 3, "measures": 4, "eumbo": 4,
        "tempo": (24, 60, 36),
        "description": "가곡(정가)의 느린 16박 장단. 시조 한 장을 한 장단에 길게 얹어 부릅니다.",
        "strokes": [
            (1, 0, "덩", True), (3, 0, "더러러", False), (4, 0, "쿵", False),
            (6, 0, "덕", False), (7, 0, "기덕", False), (9, 0, "쿵", False),
            (11, 0, "덕", False), (12, 0, "덩", True), (14, 0, "더러러", False),
            (15, 0, "쿵", False), (16, 0, "덕", False),
        ],
    },
    "dodeuri": {
        "name": "도드리 (6박)",
        "family": "정악",
        "bak": 6, "sobak": 3, "measures": 2, "eumbo": 2,
        "tempo": (40, 80, 56),
        "description": "가사(歌詞)·정악에 쓰이는 6박 장단. 4음보 한 줄을 두 장단에 나누어 부릅니다.",
        "strokes": [(1, 0, "덩", True), (3, 0, "기덕", False), (4, 0, "쿵", False), (5, 0, "더러러", False)],
    },
    "jinyang": {
        "name": "진양",
        "family": "민속악",
        "bak": 24, "sobak": 3, "measures": 6, "eumbo": 4,
        "tempo": (24, 48, 32),
        "description": "가장 느린 민속악 장단(6박×4각). 깊은 슬픔·회고를 담는 대목에 씁니다.",
        "strokes": [
            # 각1 (기경/밀기)
            (1, 0, "덩", True), (5, 0, "덕", False),
            # 각2 (달기)
            (7, 0, "쿵", False), (11, 0, "덕", False), (12, 0, "덕", False),
            # 각3 (맺기: 강하게)
            (13, 0, "쿵", False), (17, 0, "덩", True),
            # 각4 (풀기)
            (19, 0, "쿵", False), (23, 0, "쿵", False), (24, 0, "쿵", False),
        ],
    },
    "jungmori": {
        "name": "중모리",
        "family": "민속악",
        "bak": 12, "sobak": 2, "measures": 3, "eumbo": 4,
        "tempo": (60, 110, 84),
        "description": "보통 빠르기의 12박 장단. 담담하게 이야기하듯 부르는 시에 어울립니다.",
        "strokes": [
            (1, 0, "덩", True), (3, 0, "덕", False), (4, 0, "쿵", False),
            (6, 0, "덕", False), (7, 0, "쿵", False), (8, 0, "덕", False),
            (9, 0, "덕", True), (10, 0, "쿵", False), (11, 0, "쿵", False),
            (11, 1, "쿵", False), (12, 0, "쿵", False),
        ],
    },
    "jungjungmori": {
        "name": "중중모리",
        "family": "민속악",
        "bak": 4, "sobak": 3, "measures": 1, "eumbo": 2,
        "tempo": (55, 90, 72),
        "description": "3소박 4박의 흥겨운 장단. 춤추듯 넘실대는 대목에 씁니다.",
        # 덩 궁 딱 궁 | 딱 딱 궁 궁 | 딱 궁 웅 궁  (북 구음을 장구로 옮김: 궁→쿵, 딱→덕)
        "strokes": [
            (1, 0, "덩", True), (1, 1, "쿵", False), (1, 2, "덕", False),
            (2, 0, "쿵", False), (2, 1, "덕", False), (2, 2, "덕", False),
            (3, 0, "쿵", False), (3, 1, "쿵", False), (3, 2, "덕", True),
            (4, 0, "쿵", False), (4, 1, "쿵", False), (4, 2, "쿵", False),
        ],
    },
    "jajinmori": {
        "name": "자진모리",
        "family": "민속악",
        "bak": 4, "sobak": 3, "measures": 1, "eumbo": 2,
        "tempo": (90, 140, 112),
        "description": "빠른 3소박 4박 장단. 사건이 몰아치거나 신명나는 대목에 씁니다.",
        "strokes": [
            (1, 0, "덩", True), (1, 2, "덕", False), (2, 0, "쿵", False), (2, 2, "덕", False),
            (3, 0, "쿵", False), (3, 2, "덕", True), (4, 0, "쿵", False), (4, 1, "덕", False),
        ],
    },
    "semachi": {
        "name": "세마치",
        "family": "민속악",
        "bak": 3, "sobak": 3, "measures": 1, "eumbo": 1,
        "tempo": (60, 100, 76),
        "description": "3소박 3박 장단. 「아리랑」처럼 한 음보를 한 장단에 얹어 부릅니다.",
        # 덩 ○ ○ | 덩 ○ 덕 | 쿵 덕 ○
        "strokes": [(1, 0, "덩", True), (2, 0, "덩", False), (2, 2, "덕", False), (3, 0, "쿵", False), (3, 1, "덕", True)],
    },
    "gutgeori": {
        "name": "굿거리",
        "family": "민속악",
        "bak": 4, "sobak": 3, "measures": 1, "eumbo": 2,
        "tempo": (50, 84, 66),
        "description": "3소박 4박의 넉넉하고 흥겨운 장단. 민요·창작국악에 두루 씁니다.",
        # 덩 ○ 기덕 | 쿵 ○ 더러러러 | 쿵 ○ 기덕 | 쿵 ○ 더러러러
        "strokes": [
            (1, 0, "덩", True), (1, 2, "기덕", False), (2, 0, "쿵", False), (2, 2, "더러러", False),
            (3, 0, "쿵", False), (3, 2, "기덕", False), (4, 0, "쿵", False), (4, 2, "더러러", False),
        ],
    },
    "eotmori": {
        "name": "엇모리",
        "family": "민속악",
        "bak": 4, "sobak": 3, "bak_units": [3, 2, 2, 3], "measures": 1, "eumbo": 1,
        "tempo": (70, 110, 90),
        "description": "3+2+2+3 소박이 엇갈리는 10/8 장단. 신비롭거나 특별한 인물이 등장하는 대목에 씁니다.",
        "strokes": [(1, 0, "덩", True), (2, 0, "쿵", False), (3, 0, "덕", False), (4, 0, "덕", True), (4, 1, "쿵", False)],
    },
}


def jangdan_units(jd: Dict[str, Any]) -> List[int]:
    """소박 count of each 박 in one cycle."""
    if jd.get("bak_units"):
        return list(jd["bak_units"])
    return [jd["sobak"]] * jd["bak"]


def jangdan_total_units(jd: Dict[str, Any]) -> int:
    return sum(jangdan_units(jd))


def jangdan_unit_beats(jd: Dict[str, Any]) -> float:
    """Length of one 소박 in editor beats (quarter notes)."""
    return jd["measures"] * 4.0 / jangdan_total_units(jd)


def jangdan_bak_starts(jd: Dict[str, Any]) -> List[int]:
    """Unit index where each 박 starts."""
    starts, acc = [], 0
    for u in jangdan_units(jd):
        starts.append(acc)
        acc += u
    return starts


def editor_bpm(jd: Dict[str, Any], bak_per_minute: float) -> float:
    """
    Converts a 박-per-minute tempo into the editor's quarter-note BPM.
    One cycle = measures*4 editor beats = bak 박 -> 1 박 = measures*4/bak beats.
    """
    beats_per_bak = jd["measures"] * 4.0 / jd["bak"]
    return round(bak_per_minute * beats_per_bak, 2)


# ---------------------------------------------------------------------------
# 토리 / 선법 (modes)
#   up / down: scale tones used ascending / descending (solfege names)
#   final:     종지음,  secondary: 중간 마침에 쓰는 버팀음
#   ornaments: 시김새 rules
#       {"on": tone, "type": "yoseong"}               떠는 소리 (요성)
#       {"on": tone, "type": "toeseong", "to": tone}  꺾는/흘러내리는 소리 (퇴성): on -> to
#       {"on": tone, "type": "grace_above", "from": tone}  앞꾸밈음
#   plagal: 변격 — melody also uses the range below the final
# ---------------------------------------------------------------------------
TORI: Dict[str, Dict[str, Any]] = {
    "pyeongjo": {
        "name": "정악 평조",
        "region": "정악 (가곡·가사·시조)",
        "up": ["sol", "la", "do", "re", "mi"],
        "down": ["sol", "la", "do", "re", "mi"],
        "final": "sol", "secondary": "do", "plagal": False,
        "ornaments": [
            {"on": "*", "type": "yoseong", "strength": 0.5, "min_sec": 1.5},
            {"on": "do", "type": "toeseong", "to": "la", "phrase_end_only": True},
        ],
        "character": "맑고 담담하며 품위 있는 정가의 선법",
    },
    "gyemyeonjo": {
        "name": "정악 계면조",
        "region": "정악 (가곡·가사·시조)",
        "up": ["la", "do", "re", "mi", "sol"],
        "down": ["la", "do", "re", "mi", "sol"],
        "final": "la", "secondary": "mi", "plagal": False,
        "ornaments": [
            {"on": "la", "type": "yoseong", "strength": 0.7, "min_sec": 1.0},
            {"on": "re", "type": "toeseong", "to": "do"},
        ],
        "character": "애상적이고 깊은 정가의 선법 (라 선법, 단순화)",
    },
    "gyeong": {
        "name": "경토리",
        "region": "경기 (창부타령·노랫가락·양산도)",
        "up": ["sol", "la", "do", "re", "mi"],
        "down": ["sol", "la", "do", "re", "mi"],
        "final": "sol", "secondary": "do", "plagal": False,
        "ornaments": [
            {"on": "do", "type": "yoseong", "strength": 0.35, "min_sec": 0.55},
        ],
        "character": "밝고 경쾌하며 솔-도 4도 관계가 중심인 경기 민요 선법",
    },
    "menari": {
        "name": "메나리토리",
        "region": "동부 (강원·경상: 한오백년·정선아리랑)",
        "up": ["mi", "la", "do", "re", "mi"],
        "down": ["mi", "re", "do", "la", "sol", "mi"],
        "final": "la", "secondary": "mi", "plagal": True,
        "ornaments": [
            {"on": "do", "type": "grace_above", "from": "re", "min_sec": 0.5},
            {"on": "do", "type": "toeseong", "to": "la", "descending_only": True},
            {"on": "la", "type": "yoseong", "strength": 0.35, "min_sec": 0.9},
        ],
        "character": "소박하고 애잔한 동부 민요 선법 (레가 도의 앞꾸밈음처럼 쓰임)",
    },
    "yukjabaegi": {
        "name": "육자배기토리",
        "region": "남도 (전라: 육자배기·흥타령·진도아리랑)",
        "up": ["mi", "la", "do", "re", "mi"],
        "down": ["mi", "re", "do", "si", "la", "mi"],
        "final": "la", "secondary": "mi", "plagal": True,
        "ornaments": [
            {"on": "mi", "type": "yoseong", "strength": 1.0, "min_sec": 0.5},
            {"on": "do", "type": "toeseong", "to": "si", "descending_only": True},
        ],
        "character": "미를 굵게 떨고 도→시로 꺾어 내리는 극적인 남도 계면 선법",
    },
    "susimga": {
        "name": "수심가토리",
        "region": "서도 (평안·황해: 수심가·엮음수심가)",
        "up": ["re", "mi", "la", "do"],
        "down": ["re", "mi", "la", "do"],
        "final": "re", "secondary": "la", "plagal": False,
        "ornaments": [
            {"on": "la", "type": "yoseong", "strength": 0.9, "min_sec": 0.5},
        ],
        "character": "종지음 레의 5도 위 라를 떠는, 애수 어린 서도 민요 선법 (솔 생략)",
    },
}

# Solfege names that the composer never selects directly: they only sound as
# the target of a 퇴성 (e.g. 육자배기토리의 시).
ORNAMENT_ONLY_TONES = {"yukjabaegi": {"si"}}

# ---------------------------------------------------------------------------
# Poetic forms and their default jangdan per arrangement variant
# ---------------------------------------------------------------------------
FORMS = {
    "sijo": {"name": "시조", "description": "초장·중장·종장 3장, 장마다 4음보 (3·4조/4·4조)"},
    "saseol_sijo": {"name": "사설시조", "description": "중장(또는 초·중장)이 길게 늘어난 시조"},
    "gasa": {"name": "가사 (歌辭)", "description": "4음보 한 줄이 길게 이어지는 연속체"},
    "goryeo_gayo": {"name": "고려가요", "description": "분절체(연), 3음보 중심, 연마다 여음·후렴"},
    "minyo": {"name": "민요", "description": "메기는 소리와 받는 소리(후렴)가 번갈아 나오는 노래"},
    "free_verse": {"name": "근대시·자유시", "description": "정형 율격이 없는 시 (연 단위로 나눔)"},
}

FORM_JANGDAN = {
    "sijo":        {"A": "gagok16", "B": "jungmori", "C": "gutgeori"},
    "saseol_sijo": {"A": "gagok16", "B": "jungjungmori", "C": "jajinmori"},
    "gasa":        {"A": "dodeuri", "B": "jungjungmori", "C": "gutgeori"},
    "goryeo_gayo": {"A": "dodeuri", "B": "semachi", "C": "gutgeori"},
    "minyo":       {"A": "jungmori", "B": "semachi", "C": "gutgeori"},
    "free_verse":  {"A": "jinyang", "B": "jungmori", "C": "gutgeori"},
}

# Mood -> tori per variant (A uses the court modes, B/C the folk tori)
MOOD_TORI = {
    "emotional": {"A": "gyemyeonjo", "B": "yukjabaegi", "C": "menari"},
    "bright":    {"A": "pyeongjo",   "B": "gyeong",     "C": "gyeong"},
    "dreamy":    {"A": "gyemyeonjo", "B": "menari",     "C": "menari"},
    "grand":     {"A": "pyeongjo",   "B": "gyeong",     "C": "gyeong"},
    "tense":     {"A": "gyemyeonjo", "B": "susimga",    "C": "yukjabaegi"},
}

# ---------------------------------------------------------------------------
# Arrangement variants
# ---------------------------------------------------------------------------
VARIANTS = {
    "A": {
        "id": "jeongga",
        "name": "정가풍 (正歌)",
        "direction": "느린 장단 위에 소리를 길게 끌며 요성으로 떠는 정가 어법. 대금이 소리를 받아 잇는 연음 반주.",
        "recommended_use": "시조·가사 원형 감상, 낭송회, 교육 자료",
        "instruments": {"lead": "voice", "chords": "gayageum", "bass": "daegeum", "drums": "janggu"},
        "track_names": {"lead": "창 (소리)", "chords": "가야금", "bass": "대금", "drums": "장구"},
    },
    "B": {
        "id": "minyo",
        "name": "민요풍 (民謠)",
        "direction": "장구 장단에 음보 단위로 붙는 가락과 토리별 시김새. 가야금이 박을 짚고 해금이 가락을 따라감.",
        "recommended_use": "따라 부르기, 수업·공연, 지역 축제",
        "instruments": {"lead": "voice", "chords": "gayageum", "bass": "haegeum", "drums": "janggu"},
        "track_names": {"lead": "창 (소리)", "chords": "가야금", "bass": "해금", "drums": "장구"},
    },
    "C": {
        "id": "changjak",
        "name": "창작국악 (퓨전)",
        "direction": "가야금 아르페지오와 드론 패드, 장구·북 그루브로 현대적으로 재해석.",
        "recommended_use": "유튜브·숏폼, 영상 배경음악, 현대 무대",
        "instruments": {"lead": "voice", "chords": "gayageum", "bass": "drone_pad", "drums": "janggu"},
        "track_names": {"lead": "창 (소리)", "chords": "가야금 (아르페지오)", "bass": "드론 패드", "drums": "장구·북"},
    },
}

# Instrument -> General MIDI program (0-based) for MIDI export
GM_PROGRAMS = {
    "voice": 53,      # Voice Oohs
    "gayageum": 107,  # Koto (closest GM zither)
    "daegeum": 77,    # Shakuhachi (closest GM bamboo flute)
    "haegeum": 110,   # Fiddle
    "drone_pad": 89,  # Pad 2 (warm)
}

ORNAMENT_LABELS = {
    "yoseong": "요성 (떠는 소리)",
    "toeseong": "퇴성 (꺾는 소리)",
    "chuseong": "추성 (밀어 올리는 소리)",
    "grace_above": "앞꾸밈음",
}


def options_payload() -> Dict[str, Any]:
    """Serializable option lists for the UI."""
    return {
        "jangdan": [
            {"id": k, "name": v["name"], "family": v["family"], "description": v["description"],
             "tempo": {"min": v["tempo"][0], "max": v["tempo"][1], "default": v["tempo"][2]}}
            for k, v in JANGDAN.items()
        ],
        "tori": [
            {"id": k, "name": v["name"], "region": v["region"], "character": v["character"],
             "final": SOLFEGE_KO[v["final"]],
             "tones_up": [SOLFEGE_KO[t] for t in v["up"]],
             "tones_down": [SOLFEGE_KO[t] for t in v["down"]]}
            for k, v in TORI.items()
        ],
        "forms": [{"id": k, **v} for k, v in FORMS.items()],
        "variants": {k: {kk: vv for kk, vv in v.items() if kk != "instruments"} for k, v in VARIANTS.items()},
        "form_jangdan": FORM_JANGDAN,
        "mood_tori": MOOD_TORI,
    }
