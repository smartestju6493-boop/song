"""
LyricFlow AI - Poem mood analysis (시의 정서 분석)

Reads the emotional themes of a (classical) Korean poem from keywords and
turns them into
  - a tonal center for the song (major-ish 밝은 / minor-ish 애상)
  - an energy level
  - a fit score and a short reason for each modern genre version.
Rule based: keyword hits in the sung text, plus optional preset themes.
"""

from typing import Any, Dict, List, Optional

from fusion_genres import USER_GENRE_PRIOR

THEMES: Dict[str, Dict[str, Any]] = {
    "longing": {
        "name": "그리움·이별",
        "keywords": ["님", "그대", "가시", "보내", "그리", "기다리", "오신", "돌아오", "이별", "떠나", "버리고", "가시는", "오소서"],
        "mode": "minor", "energy": 0.35,
    },
    "sorrow": {
        "name": "슬픔·시름",
        "keywords": ["눈물", "울", "시름", "서러", "수심", "슬프", "아프", "한숨", "우니로라"],
        "mode": "minor", "energy": 0.3,
    },
    "loyalty": {
        "name": "절개·의지",
        "keywords": ["일편단심", "단심", "죽어", "죽고", "백골", "독야청청", "변치", "지키", "낙락장송", "절개", "고쳐"],
        "mode": "minor", "energy": 0.75,
    },
    "transience": {
        "name": "무상·회고",
        "keywords": ["옛", "오백 년", "의구", "간 데 없", "꿈", "세월", "흘러", "인걸", "태평연월", "도읍"],
        "mode": "minor", "energy": 0.35,
    },
    "nature": {
        "name": "자연·풍류",
        "keywords": ["청산", "산", "물", "강호", "달", "명월", "바람", "꽃", "구름", "벽계수", "죽림", "새", "하늘", "별", "봉래산"],
        "mode": "major", "energy": 0.5,
    },
    "love": {
        "name": "사랑·설렘",
        "keywords": ["사랑", "쉬어", "굽이굽이", "이불", "오신 날", "어론 님", "춘풍"],
        "mode": "major", "energy": 0.5,
    },
    "joy": {
        "name": "흥·신명",
        "keywords": ["얼씨구", "좋다", "춤", "흥", "성은", "망극", "얄리", "아리랑", "아라리", "스리스리", "에헤야"],
        "mode": "major", "energy": 0.85,
    },
}

GENRE_WEIGHTS: Dict[str, Dict[str, float]] = {
    "ballad_ost":     {"longing": 1.0, "sorrow": 0.9, "transience": 0.8, "love": 0.6, "loyalty": 0.5, "nature": 0.3, "joy": 0.1},
    "indie_acoustic": {"nature": 1.0, "love": 0.8, "transience": 0.6, "longing": 0.6, "sorrow": 0.4, "joy": 0.4, "loyalty": 0.2},
    "kpop_fusion":    {"joy": 1.0, "loyalty": 0.9, "love": 0.5, "longing": 0.4, "sorrow": 0.4, "nature": 0.3, "transience": 0.2},
    "hiphop_lofi":    {"transience": 0.9, "loyalty": 0.7, "sorrow": 0.6, "nature": 0.5, "longing": 0.5, "love": 0.4, "joy": 0.4},
}

GENRE_REASON = {
    "ballad_ost": "{theme} — 피아노와 대금이 감정선을 길게 끌어올리는 OST 발라드",
    "indie_acoustic": "{theme} — 기타와 가야금이 주고받는 담백한 어쿠스틱",
    "kpop_fusion": "{theme} — 장구 그루브와 해금 훅이 터지는 퓨전 댄스",
    "hiphop_lofi": "{theme} — 원문은 랩처럼 읊고 훅은 노래하는 로파이",
}

FORM_BONUS = {
    "kpop_fusion": {"minyo": 0.15, "goryeo_gayo": 0.15},
    "hiphop_lofi": {"gasa": 0.2, "saseol_sijo": 0.2},
    "ballad_ost": {"sijo": 0.05},
}


def analyze_mood(text: str, form: Optional[str] = None, preset_themes: Optional[List[str]] = None) -> Dict[str, Any]:
    raw: Dict[str, float] = {}
    for key, th in THEMES.items():
        raw[key] = float(sum(text.count(k) for k in th["keywords"]))
    for key in preset_themes or []:
        if key in raw:
            raw[key] += 3.0
    total = sum(raw.values())
    if total <= 0:
        raw = {k: (1.0 if k in ("longing", "nature") else 0.3) for k in THEMES}
        total = sum(raw.values())
    shares = {k: v / total for k, v in raw.items()}
    ranked = sorted(shares.items(), key=lambda kv: kv[1], reverse=True)

    major = sum(shares[k] for k, t in THEMES.items() if t["mode"] == "major")
    minor = 1.0 - major
    mode = "major" if major > minor * 0.9 else "minor"
    energy = sum(shares[k] * THEMES[k]["energy"] for k in THEMES)

    top_theme = THEMES[ranked[0][0]]["name"]
    genres = []
    for g, w in GENRE_WEIGHTS.items():
        dot = sum(shares[k] * w[k] for k in THEMES)
        dot += FORM_BONUS.get(g, {}).get(form or "", 0.0)
        fit = round(min(99, 45 + 55 * dot + USER_GENRE_PRIOR.get(g, 0)))
        genres.append({"genre": g, "fit": fit, "reason": GENRE_REASON[g].format(theme=top_theme)})
    genres.sort(key=lambda x: x["fit"], reverse=True)

    return {
        "themes": [{"id": k, "name": THEMES[k]["name"], "share": round(v, 3)} for k, v in ranked if v > 0.02],
        "primary_theme": ranked[0][0],
        "mode": mode,
        "energy": round(energy, 2),
        "genres": genres,
    }
