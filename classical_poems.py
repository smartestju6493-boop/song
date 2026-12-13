"""
LyricFlow AI - Classical Korean poetry presets (고전 시가 프리셋)

All works are centuries old (public domain). Texts are given in modern Korean
orthography (현대어 표기) so they can be syllabified and sung; the app's
modernisation follows common textbook renderings, and original spellings
(옛한글) are noted in `original_note` where relevant.
"""

from typing import Any, Dict, List

CLASSICAL_POEMS: List[Dict[str, Any]] = [
    {
        "id": "sijo_cheongsanri",
        "category": "시조",
        "poem_title": "청산리 벽계수야",
        "poet": "황진이",
        "year": "16세기",
        "poet_death_year": None,
        "anthology": "『청구영언』 등 가집 수록",
        "background": "송도의 기생 황진이가 '벽계수'라는 이름의 왕족을 시냇물에 빗대어, 흘러가면 다시 오기 어려우니 쉬어 가라고 노래한 평시조.",
        "form": "sijo",
        "recommended_mood": "dreamy",
        "lyrics": "청산리 벽계수야 수이 감을 자랑 마라\n일도창해하면 다시 오기 어려우니\n명월이 만공산하니 쉬어 간들 어떠리",
    },
    {
        "id": "sijo_dongjitdal",
        "category": "시조",
        "poem_title": "동짓달 기나긴 밤을",
        "poet": "황진이",
        "year": "16세기",
        "poet_death_year": None,
        "anthology": "『청구영언』 등 가집 수록",
        "background": "님을 기다리는 긴 겨울밤의 한 허리를 베어 두었다가 님 오신 밤에 펴겠다는, 시간을 다루는 상상력이 빼어난 평시조.",
        "form": "sijo",
        "recommended_mood": "emotional",
        "lyrics": "동짓달 기나긴 밤을 한 허리를 베어 내어\n춘풍 이불 아래 서리서리 넣었다가\n어론 님 오신 날 밤이거든 굽이굽이 펴리라",
    },
    {
        "id": "sijo_dansimga",
        "category": "시조",
        "poem_title": "단심가 (이 몸이 죽고 죽어)",
        "poet": "정몽주",
        "year": "고려 말",
        "poet_death_year": 1392,
        "anthology": "『청구영언』 등 가집 수록",
        "background": "이방원의 「하여가」에 답하여 고려에 대한 변치 않는 충절을 밝힌 시조.",
        "form": "sijo",
        "recommended_mood": "grand",
        "lyrics": "이 몸이 죽고 죽어 일백 번 고쳐 죽어\n백골이 진토되어 넋이라도 있고 없고\n임 향한 일편단심이야 가실 줄이 있으랴",
    },
    {
        "id": "sijo_hoegoga",
        "category": "시조",
        "poem_title": "회고가 (오백 년 도읍지를)",
        "poet": "길재",
        "year": "조선 초",
        "poet_death_year": 1419,
        "anthology": "『청구영언』 등 가집 수록",
        "background": "고려의 옛 도읍 개성을 돌아보며 변함없는 산천과 사라진 인걸을 대비해 무상감을 노래한 시조.",
        "form": "sijo",
        "recommended_mood": "emotional",
        "lyrics": "오백 년 도읍지를 필마로 돌아드니\n산천은 의구하되 인걸은 간 데 없다\n어즈버 태평연월이 꿈이런가 하노라",
    },
    {
        "id": "sijo_seongsammun",
        "category": "시조",
        "poem_title": "이 몸이 죽어 가서",
        "poet": "성삼문",
        "year": "조선 초",
        "poet_death_year": 1456,
        "anthology": "『청구영언』 등 가집 수록",
        "background": "사육신 성삼문이 죽어서도 낙락장송이 되어 홀로 푸르겠다는 절개를 노래한 시조.",
        "form": "sijo",
        "recommended_mood": "grand",
        "lyrics": "이 몸이 죽어 가서 무엇이 될꼬 하니\n봉래산 제일봉에 낙락장송 되었다가\n백설이 만건곤할 제 독야청청하리라",
    },
    {
        "id": "goryeo_cheongsan",
        "category": "고려가요",
        "poem_title": "청산별곡 (1·2연)",
        "poet": "작자 미상",
        "year": "고려",
        "poet_death_year": None,
        "anthology": "『악장가사』 수록",
        "background": "삶의 고뇌를 피해 청산과 바다로 가고 싶은 마음을 노래한 고려가요. 연마다 '얄리얄리 얄라셩 얄라리 얄라' 여음이 붙는다.",
        "form": "goryeo_gayo",
        "recommended_mood": "emotional",
        "tori": {"B": "menari"},
        "original_note": "원문: 살어리 살어리랏다 쳥산애 살어리랏다 / 멀위랑 ᄃᆞ래랑 먹고 …",
        "lyrics": "살어리 살어리랏다 청산에 살어리랏다\n머루랑 다래랑 먹고 청산에 살어리랏다\n얄리얄리 얄랑셩 얄라리 얄라\n\n우러라 우러라 새여 자고 니러 우러라 새여\n널라와 시름 한 나도 자고 니러 우니로라\n얄리얄리 얄라셩 얄라리 얄라",
    },
    {
        "id": "goryeo_gasiri",
        "category": "고려가요",
        "poem_title": "가시리",
        "poet": "작자 미상",
        "year": "고려",
        "poet_death_year": None,
        "anthology": "『악장가사』 수록",
        "background": "떠나는 님을 붙잡고 싶지만 서운하면 아니 올까 보내 드리며 곧 돌아오기를 비는 이별의 노래. 연마다 '위 증즐가 대평성대' 후렴이 붙는다.",
        "form": "goryeo_gayo",
        "recommended_mood": "emotional",
        "original_note": "원문: 가시리 가시리잇고 나ᄂᆞᆫ / ᄇᆞ리고 가시리잇고 나ᄂᆞᆫ / 위 증즐가 대평성ᄃᆡ(大平盛代)",
        "lyrics": "가시리 가시리잇고 나는\n버리고 가시리잇고 나는\n위 증즐가 대평성대(大平盛代)\n\n날러는 어찌 살라 하고\n버리고 가시리잇고 나는\n위 증즐가 대평성대(大平盛代)\n\n잡사와 두어리마나는\n선하면 아니 올세라\n위 증즐가 대평성대(大平盛代)\n\n서러운 님 보내옵나니 나는\n가시는 듯 돌아오소서 나는\n위 증즐가 대평성대(大平盛代)",
    },
    {
        "id": "gasa_gwandong",
        "category": "가사",
        "poem_title": "관동별곡 (첫머리)",
        "poet": "정철",
        "year": "1580",
        "poet_death_year": 1593,
        "anthology": "『송강가사』 수록",
        "background": "강원도 관찰사로 부임하며 관동 팔경을 유람한 여정과 감흥을 4음보 연속체로 노래한 가사의 대표작.",
        "form": "gasa",
        "recommended_mood": "grand",
        "lyrics": "강호에 병이 깊어 죽림에 누웠더니\n관동 팔백 리에 방면을 맡기시니\n어와 성은이야 갈수록 망극하다\n연추문 들이달아 경회 남문 바라보며\n하직하고 물러나니 옥절이 앞에 섰다",
    },
    {
        "id": "minyo_arirang",
        "category": "민요",
        "poem_title": "아리랑 (경기 본조)",
        "poet": "전래 민요",
        "year": "전래",
        "poet_death_year": None,
        "anthology": "경기 민요",
        "background": "받는 소리(후렴)와 메기는 소리가 번갈아 나오는 대표적인 경기 민요. 세마치 장단, 경토리.",
        "form": "minyo",
        "recommended_mood": "bright",
        "jangdan": {"B": "semachi"},
        "tori": {"B": "gyeong", "C": "gyeong"},
        "lyrics": "[받는소리]\n아리랑 아리랑 아라리요\n아리랑 고개로 넘어간다\n\n[메기는소리 1]\n나를 버리고 가시는 님은\n십 리도 못 가서 발병 난다\n\n[받는소리]\n아리랑 아리랑 아라리요\n아리랑 고개로 넘어간다\n\n[메기는소리 2]\n청천 하늘엔 잔별도 많고\n우리네 가슴엔 수심도 많다\n\n[받는소리]\n아리랑 아리랑 아라리요\n아리랑 고개로 넘어간다",
    },
    {
        "id": "minyo_jindo",
        "category": "민요",
        "poem_title": "진도아리랑",
        "poet": "전래 민요",
        "year": "전래",
        "poet_death_year": None,
        "anthology": "남도 민요",
        "background": "미를 떨고 도에서 시로 꺾어 내리는 육자배기토리의 대표 민요. 세마치 장단.",
        "form": "minyo",
        "recommended_mood": "emotional",
        "jangdan": {"B": "semachi"},
        "tori": {"B": "yukjabaegi", "C": "yukjabaegi"},
        "lyrics": "[받는소리]\n아리아리랑 스리스리랑 아라리가 났네\n아리랑 응응응 아라리가 났네\n\n[메기는소리 1]\n문경 새재는 웬 고갠가\n구부야 구부구부가 눈물이 난다\n\n[받는소리]\n아리아리랑 스리스리랑 아라리가 났네\n아리랑 응응응 아라리가 났네",
    },
]


# ---------------------------------------------------------------------------
# 현대 노래로 재탄생: 후렴(훅)·현대어 풀이·브리지
#   theme:        시의 정서 (poem_mood.THEMES 키)
#   hook:         반복되는 후렴. 원문의 핵심 구절 + 현대어 풀이를 섞음
#   modern_verse: 2절에 부르는 현대어 풀이 (원문의 뜻을 요즘 말로)
#   bridge:       브리지에서 되뇌는 원문 구절
# 현대어 풀이·후렴은 LyricFlow AI가 새로 쓴 가사입니다.
# ---------------------------------------------------------------------------
REBIRTH: Dict[str, Dict[str, Any]] = {
    "sijo_cheongsanri": {
        "theme": ["nature", "love"],
        "hook": ["쉬어 간들 어떠리", "달빛 가득한 이 밤에", "서둘러 가지 마 한번 가면 못 오니까", "쉬어 간들 어떠리"],
        "modern_verse": ["푸른 산 맑은 물아 빨리 간다 자랑 마", "넓은 바다 닿고 나면 다시 오긴 어려워"],
        "bridge": ["명월이 만공산하니", "밝은 달이 산을 가득 채운 밤"],
    },
    "sijo_dongjitdal": {
        "theme": ["longing", "love"],
        "hook": ["굽이굽이 펴리라", "그대 오는 그 밤에", "길고 긴 이 밤을 접어 두었다가", "굽이굽이 펴리라"],
        "modern_verse": ["동짓달 기나긴 밤 한가운데를 잘라", "봄바람 이불 속에 둘둘 말아 둘게"],
        "bridge": ["서리서리 넣었다가", "그대 오면 꺼내 줄게"],
    },
    "sijo_dansimga": {
        "theme": ["loyalty"],
        "hook": ["백 번을 죽어도 난 변하지 않아", "임 향한 일편단심이야", "가실 줄이 있으랴", "끝까지 지킬 이 마음"],
        "modern_verse": ["이 몸이 죽고 또 죽어 백 번을 다시 죽어", "뼈가 흙먼지 되어도 넋마저 사라져도"],
        "bridge": ["백골이 진토되어", "넋이라도 있고 없고"],
    },
    "sijo_hoegoga": {
        "theme": ["transience", "sorrow"],
        "hook": ["꿈이런가 하노라", "그 시절 그 사람들", "산과 강은 그대로인데", "다 어디로 갔을까"],
        "modern_verse": ["오백 년 옛 도읍을 말 한 필로 돌아와", "산과 강은 그대로인데 사람들은 간 곳 없네"],
        "bridge": ["어즈버 태평연월이", "꿈이런가 하노라"],
    },
    "sijo_seongsammun": {
        "theme": ["loyalty", "nature"],
        "hook": ["독야청청하리라", "흰 눈이 온 세상 덮어도", "나 홀로 푸르게 서 있으리", "독야청청하리라"],
        "modern_verse": ["이 몸이 죽어 가서 무엇이 될까 하니", "가장 높은 봉우리에 큰 소나무 되어서"],
        "bridge": ["백설이 만건곤할 제", "나는 푸르리라"],
    },
    "goryeo_cheongsan": {
        "theme": ["sorrow", "nature"],
        "hook": ["얄리얄리 얄랑셩 얄라리 얄라", "다 두고 떠나고 싶어", "청산에 살어리랏다", "얄리얄리 얄랑셩 얄라리 얄라"],
        "modern_verse": ["살고 싶어 살고 싶어 푸른 산에 살고 싶어", "울어라 울어라 새야 나보다 시름 많은 새야"],
        "bridge": ["널라와 시름 한 나도", "자고 니러 우니로라"],
    },
    "goryeo_gasiri": {
        "theme": ["longing", "sorrow"],
        "hook": ["가시는 듯 돌아오소서", "날 두고 가지 마요", "보내 드릴게 꼭 돌아와요", "가시는 듯 돌아오소서"],
        "modern_verse": ["가시나요 가시나요 날 버리고 가시나요", "붙잡고 싶지만 서운해 안 올까 봐"],
        "bridge": ["위 증즐가 대평성대", "위 증즐가 대평성대"],
    },
    "gasa_gwandong": {
        "theme": ["nature", "joy"],
        "hook": ["관동 팔백 리", "바람 따라 떠나 볼까", "어와 성은이야", "갈수록 망극하다"],
        "modern_verse": ["자연이 너무 좋아 대숲에 누워 살았는데", "관동 팔백 리를 맡으라는 부름 받고"],
        "bridge": ["연추문 들이달아", "경회 남문 바라보며"],
    },
    "minyo_arirang": {
        "theme": ["longing", "joy"],
        "hook": ["아리랑 아리랑 아라리요", "아리랑 고개로 넘어간다", "그 고개 넘어 다시 만나", "아리랑 고개로 넘어간다"],
        "modern_verse": ["날 버리고 떠난 그대 십 리도 못 가 돌아오리", "하늘엔 별이 가득하고 내 맘엔 걱정이 가득해"],
        "bridge": ["청천 하늘엔 잔별도 많고", "우리네 가슴엔 수심도 많다"],
    },
    "minyo_jindo": {
        "theme": ["sorrow", "joy"],
        "hook": ["아리아리랑 스리스리랑 아라리가 났네", "울다 웃다 또 넘어가는", "아리랑 응응응 아라리가 났네", "이 고개를 넘어가네"],
        "modern_verse": ["문경새재는 웬 고개길래", "굽이굽이마다 눈물이 나"],
        "bridge": ["구부야 구부구부가", "눈물이 난다"],
    },
}


def preset_summaries() -> List[Dict[str, Any]]:
    """Light list for the UI dropdown, with rights metadata for the checklist."""
    out = []
    for p in CLASSICAL_POEMS:
        item = dict(p)
        item.setdefault("usage_scope", "full")
        item.setdefault("permission_status", "verified_pd")
        item.setdefault("is_published_edition", False)
        item.setdefault("youtube_visibility", "public")
        item.setdefault("source_info", f"{p['anthology']} / 현대어 표기는 LyricFlow AI가 교과서 통용 표기에 맞춰 옮김")
        if p["id"] in REBIRTH:
            item["rebirth"] = REBIRTH[p["id"]]
        out.append(item)
    return out


def get_preset(preset_id: str) -> Dict[str, Any]:
    for p in preset_summaries():
        if p["id"] == preset_id:
            return p
    return {}
